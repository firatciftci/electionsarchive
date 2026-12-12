import csv
import hashlib
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

import duckdb

from ea.tools.dataverse import (
    BUNDLES,
    EDITION,
    EDITION_COUNTS,
    SHARED,
    catalog_fields,
    contest_evidence,
    pack,
    review_materials,
    source_evidence,
    verified,
    volumes,
)


class DataverseTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.files: list[dict] = []
        self.bundles = {b: {"license": spec[0]} for b, spec in BUNDLES.items()}
        for b in self.bundles:
            for n in range(2):
                name = f"{b}_results_{n}.parquet"
                content = name.encode()
                (self.root / name).write_bytes(content)
                self.files.append(
                    {
                        "file": name,
                        "table": "results",
                        "bundle": b,
                        "part": str(n),
                        "rows": 1,
                        "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest(),
                    }
                )
        for name in SHARED:
            (self.root / name).touch()
        self.manifest()

    def manifest(self, **fields: object) -> None:
        (self.root / "manifest.json").write_text(
            json.dumps(
                {
                    "format": 1,
                    "version": "2026.12-rc.1",
                    "files": self.files,
                    "bundles": self.bundles,
                    **fields,
                }
            )
        )
        (self.root / "SHA256SUMS").write_text(
            "".join(
                f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n"
                for path in self.root.iterdir()
                if path.name != "SHA256SUMS"
            )
        )

    def test_volumes_are_stable_and_bounded(self) -> None:
        split = volumes(self.files, limit=12500)
        self.assertEqual(split, volumes(self.files[::-1], limit=12500))
        self.assertEqual(len(split), len(self.files))
        with self.assertRaisesRegex(ValueError, "too large"):
            volumes(self.files, limit=10240)

    def test_preserves_bytes_and_keeps_licenses_separate(self) -> None:
        _, files = verified(self.root)
        dest = self.root / "review"
        for bundle in self.bundles:
            (dest / bundle).mkdir(parents=True)
        pack(self.root, dest, files)
        with (dest / "cc-by/files.csv").open() as index:
            rows = list(csv.DictReader(index))
        self.assertCountEqual([r["file"] for r in rows], [f["file"] for f in files])
        for row in rows:
            bundle = row["file"].split("_")[0]
            with tarfile.open(dest / bundle / row["volume"]) as archive:
                member = archive.extractfile(row["file"])
                assert member is not None
                self.assertEqual(member.read(), row["file"].encode())
                self.assertEqual(row["license"], BUNDLES[bundle][0])

    def test_mislabeled_and_corrupt_files_fail(self) -> None:
        self.files[0]["bundle"] = "odbl"
        self.manifest()
        with self.assertRaisesRegex(ValueError, "Unexpected entry"):
            verified(self.root)
        self.files[0]["bundle"] = "cc-by"
        self.manifest()
        (self.root / self.files[0]["file"]).write_bytes(b"wrong")
        with self.assertRaisesRegex(ValueError, "Checksum or size"):
            verified(self.root)

    def test_rejects_duplicate_entries(self) -> None:
        self.files.append(self.files[0])
        self.manifest()
        with self.assertRaisesRegex(ValueError, "Unexpected entry"):
            verified(self.root)

    def test_final_deposit_requires_its_own_passing_check(self) -> None:
        self.manifest(review_only=True)
        with self.assertRaisesRegex(ValueError, "private review"):
            verified(self.root)
        self.manifest(version=EDITION, kind="release")
        report = self.root / "check.json"
        check = {"version": EDITION, "ok": True, "sums": "old"}
        report.write_text(json.dumps(check))
        with self.assertRaisesRegex(ValueError, "passing release check"):
            verified(self.root)
        check["sums"] = hashlib.sha256((self.root / "SHA256SUMS").read_bytes()).hexdigest()
        report.write_text(json.dumps(check))
        verified(self.root)

    def test_guide_requires_matching_counts_and_sources(self) -> None:
        manifest = {"version": EDITION}
        totals = self.root / "totals.csv"
        totals.write_text("bundle,jurisdictions\ncc-by,1\n")
        with self.assertRaisesRegex(ValueError, "coverage"):
            review_materials(self.root, manifest)
        with totals.open("w") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                ["bundle", "jurisdictions", "elections", "contests", "questions", "observations", "first", "last"]
            )
            writer.writerows([k, *v] for k, v in EDITION_COUNTS.items())
        (self.root / "source-usage.csv").write_text("missing_source\ntrue\n")
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            review_materials(self.root, manifest)

    def test_catalog_matches_the_proof(self) -> None:
        catalog_fields(self.root, {"version": EDITION})
        collection = json.loads((self.root / "collection-fields.json").read_text())
        self.assertIn(f"{EDITION_COUNTS[''][2]:,}", collection["description"])
        for bundle, (license_name, _, _) in BUNDLES.items():
            record = json.loads((self.root / f"{bundle}-fields.json").read_text())
            self.assertEqual(record["license"], license_name)
            self.assertTrue(record["title"].startswith(collection["name"]))
            self.assertEqual(record["author"][0]["authorIdentifier"], "0009-0004-8927-1751")
            self.assertNotIn("\\", json.dumps(record, ensure_ascii=False).replace("\\n", ""))
            self.assertEqual(
                "https://results.elections.on.ca/en/data-explorer" in record["dataSources"], bundle == "cc-by"
            )
            keywords = {entry["keywordValue"] for entry in record["keyword"]}
            self.assertEqual("Costa Rica" in keywords, bundle == "cc-by-sa")
            self.assertEqual("France" in keywords, bundle == "odbl")

    def test_sample_matches_first_default_and_keeps_unopposed_contests(self) -> None:
        items = [
            {
                "contest": "ct_" + "0" * 25 + str(i),
                "polity": "xy",
                "date": "2020-01-01",
                "page": "example",
                "source_url": "source",
            }
            for i in (1, 2)
        ]
        with duckdb.connect() as db:
            db.execute("""
                create table election as select 1 id, date '2020-01-01' as date_from;
                create table source as select 1 id, 'source' as url, 'CC BY 4.0' as license;
                create table contest as select '00000000-0000-0000-0000-00000000000'||i as id, 1 election_id
                    from range(1,3) t(i);
                create table result_set as
                    select k as id, k, id as contest_id, election_id, 1 as source_id, 'active' as status,
                           true as is_default, if(k=2,'preliminary','official') as stage,
                           if(k=3,'tacit','counted') as kind
                    from contest cross join range(1,4) t(k) where ends_with(id,'2')=(k=3);
                create table results(result_set_k int, measure int, count_round int, value int);
                insert into results values (1,1,1,9), (1,1,2,8), (1,4,0,9), (2,1,1,100);
                create table outcome as select 3 as result_set_id;
                """)
            contest_evidence(db, self.root, items)
        with (self.root / "contest-evidence.csv").open() as stream:
            counted, tacit = csv.DictReader(stream)
        self.assertEqual(counted["active_defaults"], "2")
        self.assertEqual(counted["first_vote_sum"], "9")
        self.assertEqual(counted["first_valid_round"], "0")
        self.assertEqual(tacit["observations"], "0")
        self.assertEqual(tacit["first_vote_sum"], "")
        self.assertEqual(tacit["outcomes"], "1")

    def test_missing_source_is_distinct_from_missing_license(self) -> None:
        with duckdb.connect() as db:
            db.execute("""
                create table source as select 1 id, 'official_body' as kind, 'publisher' as publisher,
                    'title' as title, 'url' as url, null::varchar as license, null::varchar as license_url,
                    null::varchar as attribution;
                create table result_set as select 1 as k, 2 as id, 3 as contest_id, 4 as changeset_id,
                    1 as source_id, 'cc-by' as bundle;
                create table changeset as select 4 as id, 'test' as pipeline;
                create table observed as select 1 source_id, 'cc-by' as bundle, 5 observations;
                create table geometry(source_id int, bundle varchar);
                create table citation as select 1 source_id, 'cc-by' as bundle from range(3);
                create table value_locator(result_set_k int, source_id int, bundle varchar);
                insert into value_locator values (1,2,'cc-by'), (1,2,'cc-by'), (1,null,'cc-by');
                """)
            source_evidence(db, self.root)
        with (self.root / "source-usage.csv").open() as stream:
            usage = {r["source_id"]: r for r in csv.DictReader(stream)}
        self.assertEqual(usage["1"]["missing_license"], "true")
        self.assertEqual(usage["1"]["observations"], "5")
        self.assertEqual(usage["1"]["citations"], "3")
        self.assertEqual(usage["2"]["missing_license"], "false")
        self.assertEqual(usage["2"]["missing_source"], "true")
        with (self.root / "unresolved-sources.csv").open() as stream:
            (unresolved,) = csv.DictReader(stream)
        self.assertEqual(unresolved["affected_values"], "2")
