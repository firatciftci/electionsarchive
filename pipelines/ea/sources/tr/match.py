import csv
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from pathlib import Path
from uuid import UUID

import polars as pl

from ea.changeset import Changeset
from ea.store import Connection, connect

SOURCE = "tr.match"
VERSION = "5"
NEAR = 12 * 366
YOUNGEST = 21
OLDEST = 80
COMMON = 1.0
RARE = 0.01
UNKNOWN = {"bilinmiyor"}
SAME = Path(__file__).with_name("match_same.tsv")
APART = Path(__file__).with_name("match_apart.tsv")
NATIONAL = r":(parliament|senate|by-election):"
LOCAL = r"(-mayor$|:muhtar:)"
CANDIDACIES = """
with recursive tr(id, depth) as (
  select id, 0 from polity where iso_code = 'TR'
  union
  select pp.polity_id, tr.depth + 1 from polity_parent pp join tr on pp.parent_id = tr.id where tr.depth < 6
)
select cy.person_id::text, e.date_from, x.value, coalesce(o.party_id, cy.member_of_party_id)::text,
       k.district_area_id::text,
       exists (select from outcome w join result_set r on r.id = w.result_set_id and r.is_default
               where w.kind = 'elected'
                 and (w.candidacy_id = cy.id or w.candidacy_id is null and w.option_id = o.id and cy.role = 'head'))
from election e
join contest k on k.election_id = e.id
join contest_option o on o.contest_id = k.id
join candidacy cy on cy.option_id = o.id
join external_id x on x.entity_id = k.id and x.scheme = 'tr.contest'
where e.polity_id in (select distinct id from tr) and e.date_from is not null
"""
PROVINCES = r"""
with recursive up(id, at, depth) as (
  select id, id, 0 from area where id = any(%s::uuid[])
  union
  select up.id, ap.parent_id, up.depth + 1 from up join area_parent ap on ap.area_id = up.at where up.depth < 6
)
select distinct up.id::text, c.code from up
join area p on p.id = up.at and p.scheme_code = 'tr.il'
join area_code c on c.area_id = p.id
where c.code ~ '^\d\d$'
"""


@dataclass
class Person:
    name: str
    days: set[date] = field(default_factory=set)
    items: set[str] = field(default_factory=set)
    birth: date | None = None
    death: date | None = None
    candidacies: int = 0
    tenures: int = 0


def fold(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("ığüşöçâîûêô", "igusocaiueo"))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text).split())


def _rows(conn: Connection) -> pl.DataFrame:
    rows = pl.DataFrame(
        conn.execute(CANDIDACIES).fetchall(),
        schema={
            "person": pl.String,
            "day": pl.Date,
            "key": pl.String,
            "party": pl.String,
            "area": pl.String,
            "elected": pl.Boolean,
        },
        orient="row",
    )
    areas = pl.DataFrame(
        conn.execute(PROVINCES, [rows["area"].drop_nulls().unique().to_list()]).fetchall(),
        schema={"area": pl.String, "province": pl.String},
        orient="row",
    )
    coded = rows.select("area", "key", province=pl.col("key").str.extract(NATIONAL + r"(\d\d)", 2)).filter(
        pl.col("province").is_not_null()
    )
    places = pl.concat(
        [
            rows.select("area", "key").unique().join(areas, on="area"),
            coded.unique(),
        ],
        how="diagonal_relaxed",
    ).unique()
    return (
        rows.join(places.select("key", "area", "province"), on=["key", "area"], how="left", nulls_equal=True)
        .with_columns(
            seat=pl.col("key").str.replace(r"^\d{4}-\d\d-\d\d:", ""),
            national=pl.col("key").str.contains(NATIONAL),
            local=pl.col("key").str.contains(LOCAL),
        )
        .drop("area")
    )


def _people(conn: Connection, ids: list[str]) -> dict[str, Person]:
    conn.execute("create temp table tr_match_people (id uuid primary key) on commit drop")
    with conn.cursor() as cursor, cursor.copy("copy tr_match_people (id) from stdin") as copy:
        for person in ids:
            copy.write_row((person,))
    people: dict[str, Person] = {}
    for person, text, birth, death in conn.execute(
        """select p.id::text, n.text, x.birth_date, x.death_date from tr_match_people p
           join person x on x.id = p.id
           left join lateral (select text from name where entity_id = p.id and is_preferred
                              order by lang <> 'tr' limit 1) n on true"""
    ).fetchall():
        people[person] = Person(fold(text or ""), birth=birth, death=death)
    for person, value in conn.execute(
        """select x.entity_id::text, x.value from tr_match_people p
           join external_id x on x.entity_id = p.id and x.scheme = 'wikidata'"""
    ).fetchall():
        people[person].items.add(value)
    for person, count in conn.execute(
        "select t.person_id::text, count(*) from tr_match_people p join tenure t on t.person_id = p.id group by 1"
    ).fetchall():
        people[person].tenures = count
    for person, count in conn.execute(
        "select c.person_id::text, count(*) from tr_match_people p join candidacy c on c.person_id = p.id group by 1"
    ).fetchall():
        people[person].candidacies = count
    return people


def commonness(people: dict[str, Person]) -> dict[str, float]:
    """The number of bearers each full name would have if given names and surnames combined at random."""
    names = [person.name.rsplit(" ", 1) for person in people.values()]
    given = Counter(first for first, _ in names)
    surnames = Counter(last for _, last in names)
    return {f"{first} {last}": given[first] * surnames[last] / len(names) for first, last in names}


def edges(rows: pl.DataFrame) -> pl.DataFrame:
    """Pairs of records that share a full name and one of the deterministic rules, at most NEAR days apart.

    seat: candidates for the same mayoralty or muhtarlık. list: candidates on national legislature lists of one
    province for the same party. member: winners of national legislature seats in one province, under any party.
    """
    party = pl.col("party").is_not_null() & (pl.col("party") == pl.col("party_b"))
    national = pl.col("national") & pl.col("national_b")
    found = []
    for rule, on, keep in (
        ("seat", "seat", pl.col("local")),
        ("list", "province", national & party),
        ("member", "province", national & pl.col("elected") & pl.col("elected_b")),
    ):
        found.append(
            rows.join(rows, on=["name", on], suffix="_b")
            .filter(
                (pl.col("person") < pl.col("person_b"))
                & (pl.col("day_b") - pl.col("day")).dt.total_days().abs().is_between(1, NEAR)
                & keep
            )
            .unique(["person", "person_b"])
            .select("person", "person_b", "name", "day", "day_b", "party", rule=pl.lit(rule), place=pl.col(on))
        )
    return pl.concat(found)


def apart(one: str, two: str, people: dict[str, Person], different: set[frozenset[str]]) -> str | None:
    first, second = people[one], people[two]
    if frozenset((one, two)) in different:
        return "listed as different people"
    if first.days & second.days:
        return "stood on the same day"
    if first.items and second.items and not first.items & second.items:
        return "different Wikidata items"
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


def plan(
    rows: pl.DataFrame, people: dict[str, Person], different: set[frozenset[str]]
) -> tuple[dict[str, list[str]], list[tuple[str, str, str, str, str, str, date, date]], Counter[str]]:
    """Group the persons who are one politician, with the edges that join them and the reasons groups were refused.

    The deterministic rules join first, and a group merges only when no two of its persons are told apart. A
    Wikidata person with a birth date then absorbs the other bearers of its full name, when they number one to three
    in all of Turkey after the first step, each stood at an age from YOUNGEST to OLDEST, no two of them stood on the
    same day, and each stood in a province where the Wikidata person stood, with a name of under COMMON expected
    bearers, or elsewhere, with a name of under RARE expected bearers.
    """
    found = edges(rows)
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
        for one, two, name, day, other, party, rule, place in found.iter_rows()
        if head_of[one] == head_of[two]
    ]

    provinces: dict[str, set[str]] = defaultdict(set)
    for person, province in rows.select("person", "province").drop_nulls().unique().iter_rows():
        provinces[person].add(province)
    expected = commonness(people)
    by_name: dict[str, list[str]] = defaultdict(list)
    for head, members in groups.items():
        by_name[people[head].name].append(head)
    for name, heads in by_name.items():
        if not 2 <= len(heads) <= 4:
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
        joining = []
        for head in heads:
            if head == anchor:
                continue
            days = set().union(*(people[member].days for member in groups[head]))
            places = set().union(*(provinces[member] for member in groups[head]))
            if any(not YOUNGEST <= (day - born).days / 365.25 <= OLDEST for day in days):
                refused["anchor: implausible age"] += 1
            elif places & held and expected[name] < COMMON:
                joining.append((head, "anchor", places & held, min(days)))
            elif not places & held and places and expected[name] < RARE:
                joining.append((head, "anchor across provinces", places, min(days)))
            else:
                refused["anchor: name too common for its place"] += 1
        everyone = [member for head in [anchor, *(head for head, *_ in joining)] for member in groups[head]]
        reason = next(filter(None, (apart(a, b, people, different) for a, b in combinations(everyone, 2))), None)
        if reason is not None:
            refused[f"anchor: {reason}"] += 1
            continue
        for head, rule, places, first in joining:
            nearest = min(stood, key=lambda day: abs((day - first).days))
            linked.append(
                (
                    anchor,
                    head,
                    rule,
                    name,
                    ", ".join(sorted(places)),
                    f"{next(iter(items))}, born {born}",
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
        named = {person: info for person, info in people.items() if " " in info.name and info.name not in UNKNOWN}
        rows = rows.filter(pl.col("person").is_in(list(named)))
        labels = pl.DataFrame(
            conn.execute(
                """select p.id::text, coalesce(
                     (select text from name where entity_id = p.id and kind = 'abbreviation' limit 1),
                     (select text from name where entity_id = p.id and is_preferred order by lang <> 'tr' limit 1))
                   from party p where p.id = any(%s::uuid[])""",
                [rows["party"].drop_nulls().unique().to_list()],
            ).fetchall(),
            schema={"party": pl.String, "label": pl.String},
            orient="row",
        )
        rows = rows.join(labels, on="party", how="left")
        with APART.open(newline="", encoding="utf-8") as handle:
            different = {frozenset((entry["one"], entry["two"])) for entry in csv.DictReader(handle, delimiter="\t")}
        groups, linked, refused = plan(rows, named, different)
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary=(
                "Turkish candidates who share a full name joined when they stood for the same mayoralty or muhtarlık, "
                "for the same party in one province's national legislature lists, or won national legislature seats "
                "in one province, at most 12 years apart; and the other bearers of a Wikidata person's name joined to "
                "that person when no more than three remain in Turkey, they stood at a plausible age for its birth "
                "date, and they stood in its provinces or bear a very rare name; plus pairs joined by hand"
            ),
            polity="TR",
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
                    kinds = sorted({text.split(":")[0] for text in rules[person]})
                    tally[" and ".join(kinds) or "chained"] += 1
                    merges.append(
                        (
                            person,
                            survivor,
                            " and ".join(kinds) or "chained",
                            named[person].name,
                            "; ".join(rules[person]),
                        )
                    )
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
