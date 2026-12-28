import csv
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from pathlib import Path
from uuid import UUID

import polars as pl

from ea.changeset import Changeset
from ea.store import Connection, connect

SOURCE = "ca.match"
VERSION = "8"
NEAR = 12 * 366
YOUNGEST = 18
OLDEST = 90
COMMON = 0.5
BEARERS = 3
SAME = Path(__file__).with_name("match_same.tsv")
APART = Path(__file__).with_name("match_apart.tsv")
SHORT = {"st": "saint", "ste": "sainte", "mc": "mac"}
PROVINCES = {
    "CA-NL": "10",
    "CA-PE": "11",
    "CA-NS": "12",
    "CA-NB": "13",
    "CA-QC": "24",
    "CA-ON": "35",
    "CA-MB": "46",
    "CA-SK": "47",
    "CA-AB": "48",
    "CA-BC": "59",
    "CA-YT": "60",
    "CA-NT": "61",
    "CA-NU": "62",
}
FAMILIES = (
    ("marxist-leninist", r"(communist party of canada )?marxist leninist|marxiste leniniste"),
    (
        "conservative",
        r"liberal conservative|liberal conservateur|(progressive |progressiste )?(conservat[a-z]*|\btory\b)",
    ),
    ("communist", r"communis[a-z]*|labou?r progressive"),
    (
        "new democrat",
        r"new democrat[a-z]*|nouveau parti democratique|\bndp\b|\bnpd\b|co operative commonwealth|\bccf\b",
    ),
    ("social credit", r"social credit|credit social|creditiste"),
    ("green", r"\bgreen\b|\bverts?\b"),
    ("sovereigntist", r"bloc quebecois|parti quebecois"),
    ("reform", r"reform party|canadian alliance|wildrose"),
    ("libertarian", r"libertari[a-z]*"),
    ("liberal", r"\bliberal\b"),
    ("progressive", r"\bprogressive\b|united farmers"),
)
CANDIDACIES = """
with recursive ca(id, depth) as (
  select id, 0 from polity where iso_code = 'CA'
  union
  select pp.polity_id, ca.depth + 1 from polity_parent pp join ca on pp.parent_id = ca.id where ca.depth < 6
)
select cy.person_id::text, e.date_from, p.iso_code,
       case when b.kind in ('lower_house', 'unicameral') then bp.iso_code end,
       k.district_area_id::text, coalesce(o.party_id, cy.member_of_party_id)::text
from election e
join polity p on p.id = e.polity_id
join contest k on k.election_id = e.id
join contest_option o on o.contest_id = k.id
join candidacy cy on cy.option_id = o.id
left join body b on b.id = k.body_id
left join polity bp on bp.id = b.polity_id
where e.polity_id in (select distinct id from ca) and e.date_from is not null
"""
AREAS = r"""
with recursive up(id, at, depth) as (
  select id, id, 0 from area where id = any(%s::uuid[])
  union
  select up.id, ap.parent_id, up.depth + 1 from up join area_parent ap on ap.area_id = up.at where up.depth < 6
)
select distinct up.id::text, c.code from up
join area p on p.id = up.at and p.scheme_code = 'ca.province'
join area_code c on c.area_id = p.id
"""


@dataclass
class Person:
    name: str
    initials: frozenset[str] = frozenset()
    days: set[date] = field(default_factory=set)
    items: set[str] = field(default_factory=set)
    birth: date | None = None
    death: date | None = None
    candidacies: int = 0
    tenures: int = 0


def fold(text: str) -> tuple[str, frozenset[str]]:
    """A name as its words of two letters or more, folded to a to z, with its one-letter initials apart."""
    folded = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    folded = re.sub(r"\([^)]*\)|\"[^\"]*\"|“[^”]*”", " ", folded)
    parts = [SHORT.get(part, part) for part in re.split(r"[^a-z]+", folded) if part]
    return " ".join(part for part in parts if len(part) > 1), frozenset(part for part in parts[1:] if len(part) == 1)


def family(names: list[str]) -> list[str]:
    """The party families that a party's names place it in, such as liberal for the Ontario Liberal Party and the
    Parti libéral du Québec, or new democrat for the CCF and every NDP."""
    folded = " ".join(
        re.split(
            r"[^a-z]+",
            "".join(c for c in unicodedata.normalize("NFKD", " ".join(names).lower()) if not unicodedata.combining(c)),
        )
    )
    found = []
    for kind, pattern in FAMILIES:
        if re.search(pattern, folded):
            found.append(kind)
            folded = re.sub(pattern, " ", folded)
    return found


def _rows(conn: Connection) -> pl.DataFrame:
    rows = pl.DataFrame(
        conn.execute(CANDIDACIES).fetchall(),
        schema={
            "person": pl.String,
            "day": pl.Date,
            "iso": pl.String,
            "legislature": pl.String,
            "area": pl.String,
            "party": pl.String,
        },
        orient="row",
    )
    areas = rows["area"].drop_nulls().unique().to_list()
    provinces = pl.DataFrame(
        conn.execute(AREAS, [areas]).fetchall(), schema={"area": pl.String, "province": pl.String}, orient="row"
    ).unique("area")
    ridings = pl.DataFrame(
        conn.execute(
            "select entity_id::text, text from name where entity_id = any(%s::uuid[]) and is_preferred", [areas]
        ).fetchall(),
        schema={"area": pl.String, "riding": pl.String},
        orient="row",
    )
    words = (
        ridings.with_columns(word=pl.col("riding").map_elements(lambda text: fold(text)[0], return_dtype=pl.String))
        .select("area", word=pl.col("word").str.split(" "))
        .explode("word")
        .filter(pl.col("word").str.len_chars() > 2)
        .unique()
    )
    return (
        rows.join(provinces, on="area", how="left")
        .with_columns(province=pl.coalesce("province", pl.col("iso").replace_strict(PROVINCES, default=None)))
        .join(
            words.group_by("area").agg(pl.col("word").alias("words")),
            on="area",
            how="left",
        )
        .with_columns(pl.col("words").fill_null([]))
    )


def _people(conn: Connection, ids: list[str]) -> dict[str, Person]:
    conn.execute("create temp table ca_match_people (id uuid primary key) on commit drop")
    with conn.cursor() as cursor, cursor.copy("copy ca_match_people (id) from stdin") as copy:
        for person in ids:
            copy.write_row((person,))
    people: dict[str, Person] = {}
    for person, text, birth, death in conn.execute(
        """select p.id::text, n.text, x.birth_date, x.death_date from ca_match_people p
           join person x on x.id = p.id
           left join lateral (select text from name where entity_id = p.id and is_preferred
                              order by lang <> 'en', lang <> 'fr' limit 1) n on true"""
    ).fetchall():
        name, initials = fold(text or "")
        people[person] = Person(name, initials, birth=birth, death=death)
    for person, value in conn.execute(
        """select x.entity_id::text, x.value from ca_match_people p
           join external_id x on x.entity_id = p.id and x.scheme = 'wikidata'"""
    ).fetchall():
        people[person].items.add(value)
    for person, count in conn.execute(
        "select t.person_id::text, count(*) from ca_match_people p join tenure t on t.person_id = p.id group by 1"
    ).fetchall():
        people[person].tenures = count
    for person, count in conn.execute(
        "select c.person_id::text, count(*) from ca_match_people p join candidacy c on c.person_id = p.id group by 1"
    ).fetchall():
        people[person].candidacies = count
    return people


def generic(rows: pl.DataFrame) -> pl.DataFrame:
    """The riding words of each legislature that three or more of its ridings carried on one election day."""
    return (
        rows.filter(pl.col("legislature").is_not_null())
        .select("legislature", "day", "area", "words")
        .unique(["legislature", "day", "area"])
        .explode("words")
        .drop_nulls("words")
        .group_by("legislature", "day", "words")
        .agg(pl.col("area").n_unique().alias("ridings"))
        .filter(pl.col("ridings") > 2)
        .select("legislature", word="words")
        .unique()
    )


def edges(rows: pl.DataFrame) -> pl.DataFrame:
    """Pairs of records that share a name and a legislature and stood in one province at most NEAR days apart.

    riding: the same riding, or ridings whose names share a word that fewer than three ridings carried at one
    election, under any party. party: the same party, in any riding.
    """
    seated = rows.filter(pl.col("legislature").is_not_null() & pl.col("province").is_not_null())
    near = (pl.col("day_b") - pl.col("day")).dt.total_days().abs().is_between(1, NEAR) & (
        pl.col("person") < pl.col("person_b")
    )
    columns = ("person", "person_b", "name", "day", "day_b", "party")
    named = seated.select("person", "name", "day", "legislature", "province", "area", "party")
    worded = (
        seated.select("person", "name", "day", "legislature", "party", word="words")
        .explode("word")
        .drop_nulls("word")
        .join(generic(rows), on=["legislature", "word"], how="anti")
    )
    party = pl.col("party").is_not_null() & (pl.col("party") == pl.col("party_b"))
    return pl.concat(
        [
            pl.concat(
                [
                    named.join(named, on=["name", "legislature", "area"], suffix="_b")
                    .filter(near)
                    .select(*columns, place=pl.col("area")),
                    worded.join(worded, on=["name", "legislature", "word"], suffix="_b")
                    .filter(near)
                    .select(*columns, place=pl.col("word")),
                ]
            )
            .unique(["person", "person_b"])
            .with_columns(rule=pl.lit("riding")),
            named.join(named, on=["name", "legislature", "province"], suffix="_b")
            .filter(near & party)
            .unique(["person", "person_b"])
            .select(*columns, place=pl.col("province"), rule=pl.lit("party")),
        ]
    )


def apart(one: str, two: str, people: dict[str, Person], different: set[frozenset[str]]) -> str | None:
    first, second = people[one], people[two]
    if frozenset((one, two)) in different:
        return "listed as different people"
    if first.days & second.days:
        return "stood on the same day"
    if first.items and second.items and not first.items & second.items:
        return "different Wikidata items"
    if first.initials and second.initials and first.initials != second.initials:
        return "initials differ"
    if first.birth is not None and second.birth is not None and first.birth.year != second.birth.year:
        return "birth years differ"
    for born, other in ((first, second), (second, first)):
        if born.birth is not None and any(
            not YOUNGEST <= (day - born.birth).days / 365.25 <= OLDEST for day in other.days
        ):
            return "implausible age"
        if born.death is not None and any((day - born.death).days > 365 for day in other.days):
            return "stood after death"
    return None


def commonness(people: dict[str, Person], places: dict[str, set[str]]) -> Callable[[str, str | None], float]:
    """The number of bearers a name would have in a province, or in Canada (None), if given names and surnames
    combined at random."""
    given: Counter[tuple[str, str | None]] = Counter()
    surnames: Counter[tuple[str, str | None]] = Counter()
    total: Counter[str | None] = Counter()
    for person, info in people.items():
        for place in {*places.get(person, ()), None}:
            given[info.name.split(" ", 1)[0], place] += 1
            surnames[info.name.rsplit(" ", 1)[1], place] += 1
            total[place] += 1
    return lambda name, place: (
        given[name.split(" ", 1)[0], place] * surnames[name.rsplit(" ", 1)[1], place] / max(total[place], 1)
    )


def plan(
    rows: pl.DataFrame, people: dict[str, Person], different: set[frozenset[str]]
) -> tuple[dict[str, list[str]], list[tuple[str, str, str, str, str, str, date, date]], Counter[str]]:
    """Group the persons who are one candidate, with the edges that join them and the reasons groups were refused.

    Every rule joins only names of under COMMON expected bearers in the province. The riding and party rules join
    first, and a group merges only when no two of its persons are told apart. A Wikidata person with a birth date
    then absorbs the other bearers of its name, when they number one to BEARERS in all of Canada after the first step,
    each stood only for the House of Commons or a provincial legislature, in a province where the Wikidata person
    stood, at an age from YOUNGEST to OLDEST, under parties of a family that one of the Wikidata person's parties
    belongs to, and never on the same day as another.
    """
    provinces: dict[str, set[str]] = defaultdict(set)
    for person, province in rows.select("person", "province").drop_nulls().unique().iter_rows():
        provinces[person].add(province)
    expected = commonness(people, provinces)
    rare = [expected(name, province) < COMMON for name, province in rows.select("name", "province").iter_rows()]
    found = edges(rows.filter(pl.Series(rare)))
    parent: dict[str, str] = {}

    def root(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for one, two in found.select("person", "person_b").iter_rows():
        parent[root(one)] = root(two)
    joined: dict[str, list[str]] = defaultdict(list)
    for node in list(parent):
        joined[root(node)].append(node)
    refused = Counter[str]()
    head_of = {person: person for person in people}
    for members in joined.values():
        reason = next(filter(None, (apart(a, b, people, different) for a, b in combinations(members, 2))), None)
        if reason is not None:
            refused[f"group: {reason}"] += 1
            continue
        for member in members:
            head_of[member] = min(members)
    groups: dict[str, list[str]] = defaultdict(list)
    for person, head in head_of.items():
        groups[head].append(person)
    labels = dict(rows.select("party", "label").drop_nulls().unique("party").iter_rows())
    linked = [
        (one, two, rule, name, place, labels.get(party, ""), day, other)
        for one, two, name, day, other, party, place, rule in found.iter_rows()
        if head_of[one] == head_of[two]
    ]

    families: dict[str, set[str]] = defaultdict(set)
    local: set[str] = set()
    for person, legislature, kinds in rows.select("person", "legislature", "families").iter_rows():
        if legislature is None:
            local.add(person)
        else:
            families[person].update(kinds)
    by_name: dict[str, list[str]] = defaultdict(list)
    for head, members in groups.items():
        by_name[people[head].name].append(head)
    for name, heads in by_name.items():
        if not 2 <= len(heads) <= BEARERS + 1:
            continue
        holders = [head for head in heads if any(people[member].items for member in groups[head])]
        if len(holders) != 1:
            continue
        anchor = holders[0]
        items = set().union(*(people[member].items for member in groups[anchor]))
        births = {born for member in groups[anchor] if (born := people[member].birth) is not None}
        if len(items) != 1 or len(births) != 1:
            continue
        born = next(iter(births))
        held = set().union(*(provinces[member] for member in groups[anchor]))
        stood = set().union(*(people[member].days for member in groups[anchor]))
        kin = set().union(*(families[member] for member in groups[anchor]))
        joining = []
        for head in heads:
            if head == anchor:
                continue
            days = set().union(*(people[member].days for member in groups[head]))
            places = set().union(*(provinces[member] for member in groups[head]))
            shared = kin.intersection(*(families[member] for member in groups[head]))
            if any(member in local for member in groups[head]):
                refused["anchor: stood in a local election"] += 1
            elif any(not YOUNGEST <= (day - born).days / 365.25 <= OLDEST for day in days):
                refused["anchor: implausible age"] += 1
            elif not shared:
                refused["anchor: no party family in common"] += 1
            elif not places & held:
                refused["anchor: stood only in other provinces"] += 1
            elif max(expected(name, place) for place in places & held) >= COMMON:
                refused["anchor: name too common for its province"] += 1
            else:
                joining.append((head, places & held, shared, min(days)))
        everyone = [member for head in [anchor, *(head for head, *_ in joining)] for member in groups[head]]
        reason = next(filter(None, (apart(a, b, people, different) for a, b in combinations(everyone, 2))), None)
        if reason is not None:
            refused[f"anchor: {reason}"] += 1
            continue
        for head, places, shared, first in joining:
            nearest = min(stood, key=lambda day: abs((day - first).days))
            linked.append(
                (
                    anchor,
                    head,
                    "anchor",
                    name,
                    ", ".join(sorted(places)),
                    f"{next(iter(items))}, born {born}, {' and '.join(sorted(shared))}",
                    nearest,
                    first,
                )
            )
            groups[anchor].extend(groups.pop(head))
    return {head: members for head, members in groups.items() if len(members) > 1}, linked, refused


def emit() -> Path:
    with connect() as conn:
        conn.execute("set statement_timeout = '30min'")
        rows = _rows(conn)
        people = _people(conn, rows["person"].unique().to_list())
        rows = rows.with_columns(name=pl.col("person").replace_strict({k: v.name for k, v in people.items()}))
        for person, day in rows.select("person", "day").unique().iter_rows():
            people[person].days.add(day)
        named = {person: info for person, info in people.items() if " " in info.name}
        rows = rows.filter(pl.col("person").is_in(list(named)))
        parties = [
            (party, label, family(names))
            for party, label, names in conn.execute(
                """select p.id::text, coalesce(
                     (select text from name where entity_id = p.id and kind = 'abbreviation' and lang = 'en' limit 1),
                     (select text from name where entity_id = p.id and is_preferred order by lang <> 'en' limit 1)),
                     array(select text from name where entity_id = p.id)
                   from party p where p.id = any(%s::uuid[])""",
                [rows["party"].drop_nulls().unique().to_list()],
            ).fetchall()
        ]
        rows = rows.join(
            pl.DataFrame(
                parties,
                schema={"party": pl.String, "label": pl.String, "families": pl.List(pl.String)},
                orient="row",
            ),
            on="party",
            how="left",
        ).with_columns(pl.col("families").fill_null([]))
        with APART.open(newline="", encoding="utf-8") as handle:
            different = {frozenset((entry["one"], entry["two"])) for entry in csv.DictReader(handle, delimiter="\t")}
        groups, linked, refused = plan(rows, named, different)
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary=(
                "Canadian candidates who share a name borne by fewer than half a person expected in their province "
                "joined when they stood for the House of Commons or one provincial legislature in the same or a "
                "namesake riding, or for the same party in one province, at most 12 years apart; the other bearers "
                "of a Wikidata person's name joined to that person when no more than three remain, they stood only "
                "for legislatures in its provinces, for a party of a family it stood for, and at a plausible age for "
                "its birth date; plus pairs joined by hand"
            ),
            polity="CA",
            kind="match",
        )
        rules: dict[str, list[str]] = defaultdict(list)
        for one, two, rule, name, place, detail, day, other in linked:
            text = f"{rule}: {place}{f', {detail}' if detail else ''}, {day} and {other}"
            rules[one].append(text)
            rules[two].append(text)
        merges: list[tuple[str, str, str, str, str]] = []
        tally = Counter[str]()
        for members in groups.values():
            survivor = max(
                members,
                key=lambda person: (
                    bool(named[person].items),
                    named[person].tenures,
                    named[person].candidacies,
                    -UUID(person).int,
                ),
            )
            for person in members:
                if person != survivor:
                    cs.merge(UUID(person), UUID(survivor))
                    kinds = " and ".join(sorted({text.split(":")[0] for text in rules[person]})) or "chained"
                    tally[kinds] += 1
                    merges.append((person, survivor, kinds, named[person].name, "; ".join(rules[person])))
        with SAME.open(newline="", encoding="utf-8") as handle:
            for entry in csv.DictReader(handle, delimiter="\t"):
                duplicate, survivor = UUID(entry["duplicate"]), UUID(entry["survivor"])
                if cs.survivors.get(duplicate, duplicate) == cs.survivors.get(survivor, survivor):
                    print(f"{entry['name']}: already one person")
                    continue
                cs.merge(duplicate, survivor)
                tally["by hand"] += 1
                merges.append(
                    (
                        str(duplicate),
                        str(cs.survivors.get(survivor, survivor)),
                        "by hand",
                        entry["name"],
                        entry["evidence"],
                    )
                )
        print(f"{len(merges)} merges by rule {dict(tally.most_common())}; refused {dict(refused.most_common())}")
        folder = cs.write()
        pl.DataFrame(merges, schema=["duplicate", "survivor", "rule", "name", "evidence"], orient="row").write_csv(
            folder / "merges.tsv.gz", separator="\t", compression="gzip", check_extension=False
        )
        return folder
