"""Prepare a local Dataverse deposit. Run with uv run python -m ea.tools.dataverse INPUT OUTPUT.

INPUT contains the release Parquet files, shared files and SHA256SUMS. OUTPUT must be new. Documents require Tectonic (LaTeX).
Only the three bundle folders contain deposit files. Keep the review reports local.
"""

import argparse
import csv
import json
import re
import shutil
import subprocess
import tarfile
from collections import defaultdict
from pathlib import Path
from uuid import UUID

import duckdb

from ea.release import BUNDLES, INPUTS, SHARED, VERSION, _sha256, _walk

MATERIALS = INPUTS / "dataverse"
EDITION = "2026.12"
# Distinct jurisdictions, elections, contests, questions, observations and year range in the typeset edition.
EDITION_COUNTS = {
    "cc-by": (109, 532771, 2732762, 57477, 1536914443, 1787, 2026),
    "cc-by-sa": (11, 21765, 86297, 922, 2229781, 1824, 2026),
    "odbl": (1, 44, 12484, 0, 133037, 1958, 2012),
    "": (110, 548891, 2824671, 57525, 1539277261, 1787, 2026),
}
MAX_VOLUME = 2_000_000_000
GROUPS = {
    "returns": {"results"},
    "boundaries": {"geometry"},
    "places": {"area", "area_parent", "area_code", "area_figure", "area_event", "scheme", "boundary_set"},
    "reporting-units": {"reporting_unit", "reporting_unit_area"},
    "ballots": {"contest_option", "ballot_question", "ballot_question_text"},
    "candidates": {"candidacy", "candidacy_nomination"},
    "people": {"person", "person_party_membership"},
    "names": {"name"},
    "identifiers": {"entity", "external_id"},
    "counts": {"result_set", "outcome", "value_locator", "source", "changeset", "measure", "channel", "citation"},
}


def volumes(files: list[dict], limit: int = MAX_VOLUME) -> dict[str, list[dict]]:
    groups = defaultdict(list)
    for f in files:
        topic = next((key for key, tables in GROUPS.items() if f["table"] in tables), "elections")
        groups[f["bundle"], topic].append(f)
    result = {}
    for (bundle, topic), items in sorted(groups.items()):
        part, used = 1, 0
        for f in sorted(items, key=lambda x: (x["table"], x["file"])):
            # One USTAR header, padded contents, end markers and 10 KiB record padding.
            size = 512 + (f["bytes"] + 511) // 512 * 512
            if size + 11264 > limit:
                raise ValueError(f"File too large: {f['file']}")
            if used + size + 11264 > limit:
                part += 1
                used = 0
            result.setdefault(f"{bundle}_{topic}_{part:02}.tar", []).append(f)
            used += size
    return result


def verified(folder: Path) -> tuple[dict, list[dict]]:
    sums = {
        name: digest
        for digest, name in (row.split("  ", 1) for row in (folder / "SHA256SUMS").read_text().splitlines())
    }
    for name in SHARED:
        if sums.get(name) != _sha256(folder / name):
            raise ValueError(f"Checksum mismatch: {name}")
    manifest = json.loads((folder / "manifest.json").read_text())
    if not VERSION.fullmatch(manifest["version"]) or manifest["format"] != 1:
        raise ValueError("Unknown release version or format")
    if manifest.get("review_only"):
        raise ValueError("A private review export cannot be deposited")
    if manifest["version"] == EDITION:
        report = json.loads((folder / "check.json").read_text())
        if (
            manifest.get("kind") != "release"
            or report.get("version") != EDITION
            or report.get("ok") is not True
            or report.get("sums") != _sha256(folder / "SHA256SUMS")
        ):
            raise ValueError("No passing release check for this edition")
    files = [f for f in manifest["files"] if f["file"].endswith(".parquet")]
    seen = set()
    for f in files:
        name, bundle = f["file"], f["bundle"]
        if (
            not re.fullmatch(r"[\w.-]+", name)
            or name in seen
            or bundle not in BUNDLES
            or not name.startswith(bundle + "_")
            or manifest["bundles"][bundle]["license"] != BUNDLES[bundle][0]
        ):
            raise ValueError(f"Unexpected entry: {name}")
        path = folder / name
        if path.stat().st_size != f["bytes"] or sums.get(name) != f["sha256"] or _sha256(path) != f["sha256"]:
            raise ValueError(f"Checksum or size mismatch: {name}")
        seen.add(name)
    if seen != {n for n in sums if n.endswith(".parquet")} or {f["bundle"] for f in files} != set(BUNDLES):
        raise ValueError("Incomplete release")
    return manifest, files


def pack(folder: Path, output: Path, files: list[dict]) -> None:
    with (output / "cc-by" / "files.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["license", "volume", "file", "table", "part", "rows", "bytes", "sha256"])
        for volume, entries in volumes(files).items():
            bundle = entries[0]["bundle"]
            with tarfile.open(output / bundle / volume, "x", format=tarfile.USTAR_FORMAT) as archive:
                for entry in entries:
                    info = tarfile.TarInfo(entry["file"])
                    info.size = entry["bytes"]
                    with (folder / info.name).open("rb") as src:
                        archive.addfile(info, src)
                    writer.writerow(
                        [
                            BUNDLES[bundle][0],
                            volume,
                            info.name,
                            entry["table"],
                            entry["part"],
                            entry["rows"],
                            info.size,
                            entry["sha256"],
                        ]
                    )


def export(db: duckdb.DuckDBPyConnection, query: str, path: Path) -> None:
    db.execute(f"copy ({query}) to ? (format csv, header true)", [str(path)])


def indexes(db: duckdb.DuckDBPyConnection, output: Path, manifest: dict) -> None:
    main = output / "cc-by"
    countries = {c["code"]: c["name"] for c in manifest["summary"]["countries"]}
    polities = {i: (kind, iso) for i, kind, iso in db.execute("select id, kind, iso_code from polity").fetchall()}
    parents = dict(
        db.execute("select polity_id, parent_id from polity_parent order by valid_from nulls first").fetchall()
    )
    codes = [_walk(polities, parents, i)[0] or "world" for i in polities]
    db.execute(
        "create temp table places as select unnest(?) as polity_id, unnest(?) as code, unnest(?) as jurisdiction",
        [list(polities), codes, [countries.get(c, c) for c in codes]],
    )
    db.execute("""
        create temp table observed as
        with n as (select result_set_k, count(*) as observations, countif(measure=1) as vote_rows
                   from results group by result_set_k)
        select p.code, p.jurisdiction, year(e.date_from) as election_year, e.kind as election_type,
               e.status as election_status, r.stage, r.status as result_status, r.election_id, r.contest_id,
               r.source_id, n.observations, n.vote_rows, r.bundle
        from n join result_set r on r.k = n.result_set_k
        join election e on e.id = r.election_id join places p using (polity_id)
        """)
    expected = {c["code"]: c["results"] for c in manifest["summary"]["countries"] if c["results"]}
    actual = dict(db.execute("select code, sum(observations) from observed group by code").fetchall())
    if actual != expected or sum(actual.values()) != manifest["summary"]["totals"]["results"]:
        raise ValueError("Observed coverage disagrees with the release")
    export(
        db,
        """
        select jurisdiction, code, election_year, election_type, election_status, bundle, stage, result_status,
               count(distinct election_id) as elections, count(distinct contest_id) as contests,
               count(*) as result_sets, sum(observations) as observations, sum(vote_rows) as vote_rows
        from observed group by all order by all
        """,
        main / "coverage.csv",
    )
    export(
        db,
        """
        select code, jurisdiction, min(election_year) as first_year, max(election_year) as last_year,
               count(distinct election_id) as elections, count(distinct contest_id) as contests,
               sum(observations) as observations from observed group by all order by jurisdiction
        """,
        main / "jurisdictions.csv",
    )
    export(
        db,
        """
        select o.bundle, code, min(election_year) as first_year, max(election_year) as last_year,
               count(*) as result_sets, sum(observations) as observations, s.id as source_id, s.publisher,
               s.title, s.url, s.license, s.license_url, s.attribution
        from observed o join source s on s.id=o.source_id group by all order by o.bundle, code, publisher, source_id
        """,
        main / "sources.csv",
    )
    export(
        db,
        """
        select s.id, s.publisher, s.title, s.url, s.license, s.license_url, s.attribution,
               n.result_sets, n.observations from source s left join
               (select source_id, count(*) as result_sets, sum(observations) as observations
                from observed group by source_id) n on s.id=n.source_id
        order by s.license nulls first, n.observations desc nulls last, s.id
        """,
        output / "rights-review.csv",
    )
    export(
        db,
        """
        select o.bundle, count(distinct code) as jurisdictions, count(distinct election_id) as elections,
               count(distinct o.contest_id) as contests, count(distinct b.contest_id) as questions,
               sum(observations) as observations, min(election_year) as first_year, max(election_year) as last_year
        from observed o left join ballot_question b on o.contest_id=b.contest_id
        group by grouping sets ((o.bundle), ()) order by o.bundle nulls last
        """,
        output / "totals.csv",
    )
    for table in ("measure", "channel"):
        export(db, f"select id, code, description from {table} order by id", main / f"{table}s.csv")
    with (main / "reporting-units.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["jurisdiction", "code", "scheme", "unit", "first_year", "last_year", "result_sets", "observations"]
        )
        for c in sorted(manifest["summary"]["countries"], key=lambda c: c["name"]):
            for u in c["units"]:
                writer.writerow(
                    [
                        c["name"],
                        c["code"],
                        u["scheme"],
                        u["noun"],
                        u["first"],
                        u["last"],
                        u["result_sets"],
                        u["results"],
                    ]
                )


def example(db: duckdb.DuckDBPyConnection, main: Path) -> None:
    sql = MATERIALS / "ireland-2024.sql"
    db.execute("create temp table ireland as " + sql.read_text())
    totals = db.execute("""
        select question, count(*), count(distinct constituency_code), sum(registered), sum(ballots_cast),
               sum(invalid), sum(valid), sum(yes_votes), sum(no_votes),
               countif((valid = yes_votes + no_votes and ballots_cast = valid + invalid) is not true)
        from ireland group by question order by question
        """).fetchall()
    if totals != [
        ("Care", 39, 39, 3438566, 1525005, 17548, 1507457, 393053, 1114404, 0),
        ("Family", 39, 39, 3438566, 1525215, 16105, 1509110, 487564, 1021546, 0),
    ]:
        raise ValueError("Recheck the Irish referendum example against the original returns")
    export(db, "from ireland order by question, constituency_code", main / "ireland-2024.csv")
    shutil.copyfile(sql, main / sql.name)


def typeset(output: Path) -> None:
    main = output / "cc-by"
    source = output / "latex"
    source.mkdir(exist_ok=True)
    for name in ("style", "guide", "catalog", "codebook"):
        shutil.copyfile(MATERIALS / f"{name}.tex", source / f"{name}.tex")
    with (main / "jurisdictions.csv").open() as stream:
        observations = list(csv.DictReader(stream))
    rows = []
    for i, row in enumerate(observations):
        if i % 28 == 0:
            if i:
                rows.append(r"\stoptable\clearpage")
            rows.append(r"\starttable")
        place = row["jurisdiction"]
        if re.search(r"[\\{}$#%&_~^]", place):
            raise ValueError(f"Check LaTeX spelling for {place}")
        span = row["first_year"] + "–" + row["last_year"]
        numbers = [f"{int(row[k]):,}" for k in ("elections", "contests", "observations")]
        rows.append(" & ".join([place, span, *numbers]) + r" \\")
    (source / "jurisdictions.tex").write_text("\n".join([*rows, r"\stoptable", ""]))
    for name in ("catalog", "guide", "codebook"):
        subprocess.run(["tectonic", f"{name}.tex"], cwd=source, check=True)
        (source / f"{name}.pdf").replace((output if name == "catalog" else main) / f"{name}.pdf")


def review_materials(output: Path, manifest: dict) -> None:
    main = output / "cc-by"
    if manifest["version"] != EDITION:
        return
    with (output / "totals.csv").open() as stream:
        rows = list(csv.reader(stream))[1:]
    if len(rows) != len(EDITION_COUNTS) or {k: tuple(map(int, counts)) for k, *counts in rows} != EDITION_COUNTS:
        raise ValueError("Reconcile the edition's coverage with the guide and catalog")
    with (output / "source-usage.csv").open() as stream:
        if any(row["missing_source"].lower() != "false" for row in csv.DictReader(stream)):
            raise ValueError("Unresolved source references in the deposit")
    typeset(output)
    for bundle in BUNDLES:
        if bundle != "cc-by":
            for name in ("ATTRIBUTION.md", "files.csv", "coverage.csv", "codebook.pdf"):
                shutil.copyfile(main / name, output / bundle / name)
    catalog_fields(output, manifest)


def catalog_fields(output: Path, manifest: dict) -> None:
    """Export the same text as the LaTeX proof. Keep deposit settings separate from the files."""
    catalog = (MATERIALS / "catalog.tex").read_text()
    collection, *sections = catalog.split("\n% dataset ")
    summary = collection.split(r"\subsection*{Collection description}", 1)[1].strip()
    title = "Elections Archive"

    def paragraphs(text: str) -> str:
        if "\\" in text:
            raise ValueError("Catalog descriptions must be plain text")
        return "\n\n".join(" ".join(p.splitlines()) for p in text.strip().split("\n\n"))

    def write(name: str, fields: dict) -> None:
        (output / f"{name}-fields.json").write_text(json.dumps(fields, ensure_ascii=False, indent=2) + "\n")

    write("collection", {"name": title, "description": paragraphs(summary)})
    records = {}
    for section in sections:
        bundle, section = section.split("\n", 1)
        heading, body = section.strip().split("\n\n", 1)
        name = heading.removeprefix(r"\subsection*{\raggedright ").removesuffix("}")
        name = name.replace(r"\\", " ")
        abstract, details = body.split(r"\terms{", 1)
        license_name = details.split("}", 1)[0]
        if bundle in records or bundle not in BUNDLES or license_name != BUNDLES[bundle][0]:
            raise ValueError(f"Wrong or duplicate catalog license for {bundle}")
        keywords = details.split(r"\keywords{", 1)[1].split("}", 1)[0].split(", ")
        sources = re.findall(r"\\sourceurl\{([^}]+)\}", details)
        if not sources or not name.startswith(title):
            raise ValueError(f"Missing sources or title for {bundle}")
        record = {
            "title": name,
            "author": [
                {
                    "authorName": "Ciftci, Firat",
                    "authorIdentifierScheme": "ORCID",
                    "authorIdentifier": "0009-0004-8927-1751",
                }
            ],
            "datasetContact": [
                {"datasetContactName": "Ciftci, Firat", "datasetContactEmail": "hello@electionsarchive.com"}
            ],
            "subject": ["Social Sciences"],
            "series": [{"seriesName": title}],
            "dsDescription": [{"dsDescriptionValue": paragraphs(abstract)}],
            "keyword": [{"keywordValue": keyword} for keyword in keywords],
            "dataSources": sources,
            "alternativeURL": f"https://electionsarchive.com/downloads/{manifest['version']}",
            "license": license_name,
        }
        records[bundle] = record
    if records.keys() != BUNDLES.keys():
        raise ValueError("Missing catalog record")
    for bundle, record in records.items():
        write(bundle, record)


def contest_id(public_id: str) -> str:
    if not re.fullmatch(r"ct_[0-7][0-9a-hjkmnp-tv-z]{25}", public_id):
        raise ValueError(f"Invalid contest identifier: {public_id}")
    number = 0
    for char in public_id[3:]:
        number = number * 32 + "0123456789abcdefghjkmnpqrstvwxyz".index(char)
    return str(UUID(int=number))


def contest_evidence(db: duckdb.DuckDBPyConnection, output: Path, items: list[dict]) -> None:
    # Mirror release.SAMPLE_SQL, including its choice among multiple active stages.
    db.execute("""create temp table sample(
        seq integer, public_id varchar, contest_id varchar primary key, polity varchar, held date,
        page varchar, expected_url varchar)""")
    if items:
        db.executemany(
            "insert into sample values (?,?,?,?,?,?,?)",
            [
                (i, r["contest"], contest_id(r["contest"]), r["polity"], r["date"], r["page"], r["source_url"])
                for i, r in enumerate(items)
            ],
        )
    db.execute("""
        create temp table selected as
        select a.*, r.id as result_set_id, r.k, r.stage, r.kind, r.source_id, s.url, s.license,
               e.date_from, count(*) over (partition by a.seq) as active_defaults
        from sample a join result_set r using(contest_id)
        join contest c on c.id=a.contest_id and c.election_id=r.election_id
        join election e on e.id=c.election_id join source s on s.id=r.source_id
        where r.status='active' and r.is_default
        qualify row_number() over (partition by a.seq order by r.k)=1
        """)
    if db.execute("""
        select 1 from sample a left join selected b using(seq)
        where b.k is null or a.held is distinct from b.date_from
           or nullif(a.expected_url,'') is distinct from nullif(b.url,'') limit 1
        """).fetchone():
        raise ValueError("Review sample differs from the archived contest, date, or source")
    # The sums are evidence for inspection. Some systems allow several votes per ballot.
    export(
        db,
        """
        with counts as (
            select r.seq, v.measure, v.count_round, sum(v.value) as amount, count(*) as n
            from results v join selected r on r.k=v.result_set_k group by all
        ), figures as (
            select seq, sum(n) as observations, min(count_round) filter(measure=1) as first_vote_round,
                   first(amount order by count_round) filter(measure=1) as first_vote_sum,
                   min(count_round) filter(measure=4) as first_valid_round,
                   first(amount order by count_round) filter(measure=4) as first_valid_sum
            from counts group by seq
        ), decisions as (
            select r.seq, count(*) as outcomes from outcome o join selected r using(result_set_id) group by r.seq
        )
        select polity, held, public_id as contest, page, result_set_id, active_defaults, stage, kind,
               coalesce(observations,0) as observations, first_vote_round, first_vote_sum, first_valid_round,
               first_valid_sum, coalesce(outcomes,0) as outcomes, source_id, url, license
        from selected left join figures using(seq) left join decisions using(seq) order by seq
        """,
        output / "contest-evidence.csv",
    )


def source_evidence(db: duckdb.DuckDBPyConnection, output: Path) -> None:
    # Count all uses independently. Joining citations to observations would multiply both.
    db.execute("""
        create temp table source_usage as
        with uses as (
            select source_id, bundle, 'sets' as category, count(*) as n from result_set group by all
            union all select source_id, bundle, 'observations', sum(observations) from observed group by all
            union all select source_id, bundle, 'boundaries', count(*) from geometry group by all
            union all select source_id, bundle, 'citations', count(*) from citation group by all
            union all select source_id, bundle, 'locators', count(*) from value_locator group by all
        )
        select source_id, bundle, sum(if(category='sets',n,0)) as result_sets,
               sum(if(category='observations',n,0)) as observations,
               sum(if(category='boundaries',n,0)) as boundaries,
               sum(if(category='citations',n,0)) as citations,
               sum(if(category='locators',n,0)) as explicit_locator_sources
        from uses where source_id is not null group by all
        """)
    export(
        db,
        """
        select u.*, s.kind, s.publisher, s.title, s.url, s.license, s.license_url,
               s.id is null as missing_source,
               s.id is not null and nullif(trim(s.license),'') is null as missing_license,
               u.bundle='cc-by-sa' and coalesce(lower(s.license),'') not in
                   ('cc by-sa 4.0','creative commons attribution-sharealike 4.0') as check_share_alike,
               contains(lower(concat_ws(' ',s.license,s.publisher,s.attribution)), 'openstreetmap') as osm_credit
        from source_usage u left join source s on s.id=u.source_id
        order by missing_license desc, check_share_alike desc, observations desc, boundaries desc, source_id, bundle
        """,
        output / "source-usage.csv",
    )
    export(
        db,
        """
        select v.source_id, ch.pipeline, r.id as result_set_id, r.contest_id,
               r.source_id as default_source_id, count(*) as affected_values
        from value_locator v left join result_set r on r.k=v.result_set_k
        left join changeset ch on ch.id=r.changeset_id
        anti join source s on s.id=v.source_id
        where v.source_id is not null group by all order by ch.pipeline, v.source_id, r.id
        """,
        output / "unresolved-sources.csv",
    )


def review_lists(output: Path, manifest: dict) -> None:
    with (
        (output / "cc-by/sources.csv").open() as source,
        (output / "share-alike-review.csv").open("x", newline="") as stream,
    ):
        rows = csv.DictReader(source)
        writer = csv.DictWriter(stream, rows.fieldnames or [])
        writer.writeheader()
        stated = re.compile(r"^(?:CC BY-SA|Creative Commons Attribution-ShareAlike) 4\.0(?:$| \()", re.IGNORECASE)
        writer.writerows(row for row in rows if row["bundle"] == "cc-by-sa" and not stated.match(row["license"]))
    with (output / "contest-review.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(
            stream, ["polity", "date", "class", "contest", "page", "source", "source_url", "verdict", "note"]
        )
        writer.writeheader()
        writer.writerows(manifest["review"]["items"])
    with (
        (output / "rights-review.csv").open() as source,
        (output / "missing-licenses.csv").open("x", newline="") as stream,
    ):
        rows = csv.DictReader(source)
        writer = csv.DictWriter(stream, rows.fieldnames or [])
        writer.writeheader()
        writer.writerows(row for row in rows if not row["license"] and row["observations"])


def finish(output: Path, manifest: dict) -> None:
    review_lists(output, manifest)
    review_materials(output, manifest)
    with (MATERIALS / "descriptions.csv").open() as stream:
        descriptions = {row["File"]: row["Description"] for row in csv.DictReader(stream)}
    with (output / "file-descriptions.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["dataset", "file", "bytes", "description"])
        for bundle in BUNDLES:
            dest = output / bundle
            sums = dest / "SHA256SUMS"
            paths = sorted(p for p in dest.iterdir() if p != sums)
            sums.write_text("".join(f"{_sha256(path)}  {path.name}\n" for path in paths))
            for path in [*paths, sums]:
                key = path.name.split("_")[1] if path.suffix == ".tar" else path.name
                writer.writerow([bundle, path.name, path.stat().st_size, descriptions[key]])


def prepare(folder: Path, output: Path) -> None:
    manifest, files = verified(folder)
    output.mkdir(parents=True, exist_ok=False)
    for bundle in BUNDLES:
        (output / bundle).mkdir()
    main = output / "cc-by"
    for name in SHARED:
        shutil.copyfile(folder / name, main / name)
    with duckdb.connect(config={"threads": 6, "memory_limit": "5GB"}) as db:
        db.execute("set file_search_path = ?", [str(folder.resolve())])
        for table in (
            "polity",
            "polity_parent",
            "election",
            "source",
            "measure",
            "channel",
            "results",
            "result_set",
            "ballot_question",
            "contest",
            "outcome",
            "geometry",
            "citation",
            "value_locator",
            "changeset",
        ):
            paths = [str(folder.resolve() / f["file"]) for f in files if f["table"] == table]
            db.read_parquet(paths, union_by_name=True, filename=True).create_view("parts_" + table)
            db.execute(f"""create view {table} as select *, split_part(parse_filename(filename), '_', 1) as bundle
                           from parts_{table}""")
        indexes(db, output, manifest)
        source_evidence(db, output)
        contest_evidence(db, output, manifest["review"]["items"])
        example(db, main)
    pack(folder, output, files)
    finish(output, manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.input, args.output)
