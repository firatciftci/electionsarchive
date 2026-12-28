import csv
import io
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import NamedTuple
from uuid import UUID

import polars as pl

from ea import raw
from ea.changeset import Changeset, slug
from ea.sources.crosswalk import CANON
from ea.sources.identity import SUFFIXES, words
from ea.sources.us import fec
from ea.store import Connection, connect

SOURCE = "us.match"
VERSION = "6"
TITLE = "Candidate Master Files, 1982–2000"
NOMINEES = {
    "P20000642": "william-j-clinton",
    "P80000912": "albert-gore-jr",
    "H6TN04036": "albert-gore-jr",
    "S4TN00039": "albert-gore-jr",
    "S2MN00019": "walter-f-mondale",
    "H6NY38029": "jack-kemp",
    "S0IN00012": "james-danforth-quayle",
    "S6TX00016": "lloyd-bentsen",
    "H8NY09034": "geraldine-a-ferraro",
    "S2NY00119": "geraldine-a-ferraro",
    "S4KS00010": "robert-dole",
    "H8WY00015": "richard-b-cheney",
}
MERGES = {
    ("us.fec.person", "michael-ss-dukakis"): ("us.person", "michael-s-dukakis"),
    ("us.fec.person", "tr-larouche-lyndon-h"): ("us.fec.person", "VA:lyndon-h-larouche-jr"),
    ("us.fec.person", "isabelle-masters"): ("us.fec.person", "isabell-masters"),
    **{
        ("fec.candidate", fec_id): ("fec.candidate", "P60016342")
        for fec_id in [
            "S6FL00509",
            "S8CA00598",
            "S8DE00178",
            "S8HI00228",
            "S8MN00719",
            "S8RI00151",
            "S8VT00166",
            "S8WA00384",
            "S8WY00205",
        ]
    },
    ("fec.candidate", "H0CA21104"): ("fec.candidate", "H8FL24067"),
    ("fec.candidate", "H0TX27087"): ("fec.candidate", "H8FL24067"),
    ("fec.candidate", "H0CA13051"): ("fec.candidate", "S4CA00332"),
    **{
        ("fec.candidate", later): ("fec.candidate", earlier)
        for later, earlier in [
            ("H4MO03221", "H8MO09146"),
            ("H4CA47085", "H8CA45148"),
            ("H2VA07170", "H2VA01108"),
            ("H4CA01140", "H2CA01268"),
            ("S4MN00502", "H2MN05190"),
            ("H4MT02098", "S8MT00218"),
            ("H4UT03260", "S8UT00242"),
            ("S4OH00218", "H0OH11122"),
            ("H4KS01083", "S2KS00139"),
            ("H4OK02196", "S2OK00285"),
            ("S2IN00166", "P00010660"),
            ("H2CA53038", "H8CA50163"),
            ("S4VT00165", "P60021508"),
            ("H4AK00164", "H8OR03078"),
            ("H6HI02392", "H8OR03078"),
        ]
    },
    ("us.fec.person", "robby-wells"): ("fec.candidate", "P20004065"),
    ("us.fec.person", "CA:bill-quraishi"): ("fec.candidate", "H6CA11011"),
    ("fec.candidate", "S4CA00290"): ("fec.candidate", "H6CA11011"),
}
NEAR = 12 * 366
YOUNGEST = 21
OLDEST = 90
OTHERS = 3
LIMITS = {"seat": 3.0, "body": 1.0, "town": 0.5, "state": 0.05}
TIERS = tuple(LIMITS)
IDENTITIES = (
    "wikidata",
    "bioguide",
    "fec.candidate",
    "openstates.person",
    "us.klarner.person",
    "us.alged.person",
    "us.elstats_local.person",
)
SAME = Path(__file__).with_name("match_same.tsv")
APART = Path(__file__).with_name("match_apart.tsv")
CANDIDACIES = """copy (
with recursive us(id, state, depth) as (
  select id, null::uuid, 0 from polity where iso_code = 'US'
  union
  select pp.polity_id, coalesce(us.state, pp.polity_id), us.depth + 1
  from polity_parent pp join us on pp.parent_id = us.id where us.depth < 6
), place as (select distinct on (id) id, state from us order by id, depth)
select cy.person_id, e.date_from, s.iso_code, e.polity_id, coalesce(k.office_id, k.body_id),
       coalesce(k.district_area_id::text, case when k.kind = 'office' then '' end), k.id,
       coalesce(o.party_id, cy.member_of_party_id),
       (k.kind in ('elector_slate', 'delegate_allocation')
        or k.body_id is null and f.polity_id = (select id from polity where iso_code = 'US'))::int,
       (e.polity_id <> pl.state)::int
from place pl
join election e on e.polity_id = pl.id
left join polity s on s.id = pl.state
join contest k on k.election_id = e.id
left join office f on f.id = k.office_id
join contest_option o on o.contest_id = k.id
join candidacy cy on cy.option_id = o.id
where e.date_from is not null
) to stdout with (format csv)"""
COLUMNS = {
    "person": pl.String,
    "day": pl.Date,
    "state": pl.String,
    "polity": pl.String,
    "line": pl.String,
    "area": pl.String,
    "contest": pl.String,
    "party": pl.String,
    "national": pl.Int8,
    "local": pl.Int8,
}

LABELS = """select e.id::text, coalesce(
  (select text from name where entity_id = e.id and kind = 'abbreviation' limit 1),
  (select text from name where entity_id = e.id and is_preferred order by lang <> 'en' limit 1))
from unnest(%s::uuid[]) e(id)"""


class Race(NamedTuple):
    day: date
    state: str
    polity: str
    line: str
    seat: str
    contest: str
    party: str | None
    local: bool

    @property
    def seated(self) -> bool:
        return not self.seat.endswith("|")


@dataclass
class Person:
    name: str
    key: str | None = None
    suffix: str = ""
    initials: str = ""
    birth: date | None = None
    death: date | None = None
    ids: dict[str, set[str]] = field(default_factory=dict)
    candidacies: int = 0
    tenures: int = 0
    days: set[date] = field(default_factory=set)
    races: dict[date, set[tuple[str, str]]] = field(default_factory=dict)
    stood: list[Race] = field(default_factory=list)
    states: set[str] = field(default_factory=set)


def fold(text: str) -> tuple[str, str, str] | None:
    found = words(text)
    if found is None:
        return None
    parts = found[0].split()
    base = [parts[0], *(part for part in parts[1:] if part not in SUFFIXES)]
    if len(base) < 2 or len(base[0]) < 2:
        return None
    suffix = " ".join(part for part in parts[1:] if part in SUFFIXES)
    return " ".join([CANON.get(base[0], base[0]), *base[1:]]), suffix, "".join(sorted(found[1]))


def _rows(conn: Connection) -> pl.DataFrame:
    buffer = io.BytesIO()
    with conn.cursor() as cursor, cursor.copy(CANDIDACIES) as copy:
        for chunk in copy:
            buffer.write(chunk)
    return pl.read_csv(buffer.getvalue(), has_header=False, new_columns=list(COLUMNS), schema_overrides=COLUMNS)


def _people(conn: Connection, ids: list[str]) -> dict[str, Person]:
    conn.execute("create temp table us_match_people (id uuid primary key) on commit drop")
    with conn.cursor() as cursor, cursor.copy("copy us_match_people (id) from stdin") as copy:
        for person in ids:
            copy.write_row((person,))
    people: dict[str, Person] = {}
    for person, text, birth, death in conn.execute(
        """select p.id::text, n.text, x.birth_date, x.death_date from us_match_people p
           join person x on x.id = p.id
           left join lateral (select text from name where entity_id = p.id and is_preferred
                              order by lang <> 'en' limit 1) n on true"""
    ).fetchall():
        people[person] = Person(text or "", birth=birth, death=death)
    for person, scheme, value in conn.execute(
        """select x.entity_id::text, x.scheme, x.value from us_match_people p
           join external_id x on x.entity_id = p.id and x.scheme = any(%s)""",
        [list(IDENTITIES)],
    ).fetchall():
        people[person].ids.setdefault(scheme, set()).add(value)
    for person, count in conn.execute(
        "select t.person_id::text, count(*) from us_match_people p join tenure t on t.person_id = p.id group by 1"
    ).fetchall():
        people[person].tenures = count
    for person, count in conn.execute(
        "select c.person_id::text, count(*) from us_match_people p join candidacy c on c.person_id = p.id group by 1"
    ).fetchall():
        people[person].candidacies = count
    return people


def gather(rows: pl.DataFrame, people: dict[str, Person]) -> None:
    for person in people.values():
        folded = fold(person.name)
        if folded is not None:
            person.key, person.suffix, person.initials = folded
    for person, day, state, polity, line, area, contest, party, national, local in rows.select(
        "person", "day", "state", "polity", "line", "area", "contest", "party", "national", "local"
    ).iter_rows():
        info = people[person]
        seat = f"{line}|{'' if area is None else area or 'office'}"
        info.days.add(day)
        info.races.setdefault(day, set()).add((seat, contest))
        if state is not None and not national:
            info.stood.append(Race(day, state, polity, line, seat, contest, party, bool(local)))
            info.states.add(state)


def commonness(people: dict[str, Person]) -> dict[tuple[str, str], float]:
    given: Counter[tuple[str, str]] = Counter()
    surnames: Counter[tuple[str, str]] = Counter()
    sizes: Counter[str] = Counter()
    for person in people.values():
        if person.key is None:
            continue
        first, *_, last = person.key.split()
        for state in person.states:
            given[state, first] += 1
            surnames[state, last] += 1
            sizes[state] += 1
    expected: dict[tuple[str, str], float] = {}
    for person in people.values():
        if person.key is None:
            continue
        first, *_, last = person.key.split()
        for state in person.states:
            expected[person.key, state] = given[state, first] * surnames[state, last] / sizes[state]
    return expected


def apart(first: Person, second: Person, *, daily: bool = True) -> str | None:
    for day in first.days & second.days if daily else ():
        for seat, contest in first.races[day]:
            for other, race in second.races[day]:
                if contest == race:
                    return "stood in the same race"
                if seat != other:
                    return "stood for different seats on the same day"
    for scheme in IDENTITIES:
        if first.ids.get(scheme) and second.ids.get(scheme) and not first.ids[scheme] & second.ids[scheme]:
            return f"different {scheme} IDs"
    if len({first.initials, second.initials} - {""}) > 1:
        return "middle initials differ"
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


def compatible(tier: str, one: Race, two: Race) -> bool:
    if tier == "seat":
        return one.seated and one.seat == two.seat
    if one.party is None or two.party is None:
        if tier == "state":
            return False
    elif one.party != two.party:
        return False
    if tier == "body":
        return one.state == two.state and one.line == two.line
    if tier == "town":
        return one.local and one.polity == two.polity
    return one.state == two.state and not one.local and not two.local


def linking(tier: str, held: Person, info: Person) -> list[tuple[Race, Race]]:
    return [
        (mine, theirs)
        for mine in held.stood
        for theirs in info.stood
        if mine.day != theirs.day
        and (tier == "seat" and held.birth is not None or abs((mine.day - theirs.day).days) <= NEAR)
        and compatible(tier, mine, theirs)
    ]


def plan(
    people: dict[str, Person], different: set[frozenset[str]]
) -> tuple[dict[str, list[str]], list[tuple[str, str, str, str, Race, Race, str]], Counter[str]]:
    expected = commonness(people)
    bearers: dict[tuple[str, str], list[str]] = defaultdict(list)
    suffixes: dict[tuple[str, str], set[str]] = defaultdict(set)
    for person, info in people.items():
        if info.key is None:
            continue
        bearers[info.key, info.suffix].append(person)
        for state in info.states:
            suffixes[info.key, state].add(info.suffix)
    refused = Counter[str]()
    groups: dict[str, list[str]] = {}
    linked: list[tuple[str, str, str, str, Race, Race, str]] = []
    for (key, suffix), persons in bearers.items():
        holders = [person for person in persons if people[person].ids.get("wikidata")]
        if len(persons) < 2 or not holders:
            continue
        for anchor in holders:
            held = people[anchor]
            if not held.states:
                continue
            rivals = [person for person in holders if person != anchor and people[person].states & held.states]
            others = [
                person
                for person in persons
                if person not in holders and people[person].states and people[person].states & held.states
            ]
            if not others:
                continue
            if rivals:
                refused["anchor: another Wikidata person of that name in its states"] += len(others)
                continue
            if len(others) > OTHERS:
                refused["anchor: too many bearers in its states"] += len(others)
                continue
            if any(len(suffixes[key, state]) > 1 for state in held.states):
                refused["anchor: a namesake differs only by a suffix"] += len(others)
                continue
            joining: list[tuple[str, str, Race, Race]] = []
            for person in others:
                info = people[person]
                if not info.states <= held.states:
                    refused["anchor: stood outside its states"] += 1
                    continue
                if frozenset((anchor, person)) in different:
                    refused["anchor: listed as different people"] += 1
                    continue
                found = next(
                    (
                        (tier, min(pairs, key=lambda pair: abs((pair[0].day - pair[1].day).days)))
                        for tier in TIERS
                        if (pairs := linking(tier, held, info))
                    ),
                    None,
                )
                if found is None:
                    refused["anchor: no race near one of its own"] += 1
                    continue
                tier, (mine, theirs) = found
                if max(expected[key, state] for state in info.states) >= LIMITS[tier]:
                    refused[f"{tier}: name too common"] += 1
                elif tier == "state" and held.birth is None:
                    refused[f"{tier}: no birth date to check ages against"] += 1
                else:
                    joining.append((person, tier, mine, theirs))
            if not joining:
                continue
            everyone = [anchor, *(person for person, *_ in joining)]
            reason = next(
                filter(None, (apart(people[a], people[b]) for a, b in combinations(everyone, 2))),
                None,
            )
            if reason is not None:
                refused[f"group: {reason}"] += len(joining)
                continue
            groups[anchor] = everyone
            born = f", born {held.birth}" if held.birth is not None else ""
            item = ", ".join(sorted(held.ids["wikidata"]))
            for person, tier, mine, theirs in joining:
                linked.append((anchor, person, tier, key, mine, theirs, f"{item}{born}"))
    return groups, linked, refused


def _fec(conn: Connection, cs: Changeset) -> list[tuple[str, str, str, str, str]]:
    rows = pl.concat(
        [pl.read_parquet(fec.PARSED / "books.parquet"), pl.read_parquet(fec.PARSED / "books_primaries.parquet")],
        how="diagonal_relaxed",
    ).filter((pl.col("chamber") != "president") & ~pl.col("name").is_in(["Scattered", fec.NOTA, fec.VACANCY]))
    earlier = {(year, state, fixed): mangled for (year, state, mangled), fixed in fec.RENAMED.items()}
    keyed: dict[tuple[str, str], UUID] = {
        (scheme, value): entity
        for scheme, value, entity in conn.execute(
            """select scheme, value, entity_id from external_id
               where scheme in ('fec.candidate', 'us.fec.person', 'us.person')"""
        ).fetchall()
    }
    spoken: dict[UUID, set[str]] = {}
    surnames: dict[UUID, set[str]] = {}
    for holder, text in conn.execute(
        """select x.entity_id, n.text from external_id x join name n on n.entity_id = x.entity_id
           where x.scheme = 'fec.candidate'"""
    ).fetchall():
        words = [word for word in slug(text).split("-") if word not in fec.SUFFIXES]
        spoken.setdefault(holder, set()).update(word for word in words if len(word) > 2)
        surnames.setdefault(holder, set()).update(words[-1:])
    candidacies: dict[UUID, int] = dict(
        conn.execute("select person_id, count(*) from candidacy group by person_id").fetchall()
    )
    source = cs.source(fec.PUBLISHER, TITLE)
    cs.add(
        "source",
        id=source,
        kind="official_body",
        publisher=fec.PUBLISHER,
        title=TITLE,
        url="https://www.fec.gov/data/browse-data/?tab=bulk-data",
        license="Public domain",
    )
    for url in fec.MASTERS.values():
        cs.artifact(raw.cached(fec.SOURCE, url), source)

    parent: dict[str, str] = {}

    def root(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def join(one: str, other: str) -> None:
        parent[root(one)] = root(other)

    mismatched: list[tuple[int, str, str, str]] = []
    for year, state, name, fec_id in rows.select("year", "state", "name", "fec_id").unique().iter_rows():
        person = keyed.get(("us.fec.person", f"{state}:{slug(name)}"))
        if person is None and (year, state, name) in earlier:
            person = keyed.get(("us.fec.person", f"{state}:{slug(earlier[(year, state, name)])}"))
        if person is None or fec_id is None:
            continue
        holder = keyed.get(("fec.candidate", fec_id))
        if holder is not None and holder != person and not spoken.get(holder, set()) & set(slug(name).split("-")):
            mismatched.append((year, state, name, fec_id))
        join(f"p:{person}", f"f:{fec_id}")
    moved = {fec_id for _, _, _, fec_id in mismatched}
    for (scheme, value), entity in keyed.items():
        if scheme == "fec.candidate" and value not in moved:
            join(f"f:{value}", f"p:{entity}")
    for merged, target in MERGES.items():
        if merged in keyed and target in keyed:
            join(f"p:{keyed[merged]}", f"p:{keyed[target]}")
    for fec_id, handle in [
        *NOMINEES.items(),
        *((key, handle) for key, handle in fec.LINKS.items() if re.fullmatch(r"[HSP]\w{8}", key)),
    ]:
        if ("us.person", handle) in keyed:
            join(f"f:{fec_id}", f"p:{keyed[('us.person', handle)]}")

    members: dict[str, list[str]] = {}
    for node in list(parent):
        members.setdefault(root(node), []).append(node)
    nominees = {entity for (scheme, _), entity in keyed.items() if scheme == "us.person"}
    holders = {entity for (scheme, _), entity in keyed.items() if scheme == "fec.candidate"}
    targets = {keyed[target] for target in MERGES.values() if target in keyed}
    keys: dict[UUID, list[str]] = defaultdict(list)
    for (scheme, value), entity in sorted(keyed.items()):
        keys[entity].append(f"{scheme} {value}")
    listed = {keyed[pair] for merged, target in MERGES.items() for pair in (merged, target) if pair in keyed}
    joined: list[tuple[UUID, UUID, str]] = []
    attached, conflicts = 0, []
    for nodes in members.values():
        people = sorted({UUID(node[2:]) for node in nodes if node.startswith("p:")}, key=str)
        leading = (
            [person for person in people if person in nominees]
            or [person for person in people if person in holders]
            or [person for person in people if person in targets]
        )
        if not people:
            continue
        if len(leading) > 1 and (
            any(person in nominees for person in leading)
            or not set.intersection(*(surnames.get(person, set()) for person in leading))
        ):
            conflicts.append(sorted(nodes))
            continue
        survivor = max(leading or people, key=lambda person: candidacies.get(person, 0))
        ids = ", ".join(sorted(node[2:] for node in nodes if node.startswith("f:")))
        for person in people:
            if person != survivor and person not in cs.survivors:
                cs.merge(person, survivor)
                hand = "; listed by hand" if person in listed and survivor in listed else ""
                evidence = f"FEC IDs {ids}; {', '.join(keys[person])} into {', '.join(keys[survivor])}"
                joined.append((person, survivor, f"fec: {evidence}{hand}"))
        for node in sorted(nodes):
            if node.startswith("f:") and (("fec.candidate", node[2:]) not in keyed or node[2:] in moved):
                cs.add("external_id", entity_id=survivor, scheme="fec.candidate", value=node[2:])
                attached += 1
    stages = conn.execute(
        """select k.id, k.polity_id, k.kind::text, k.date_from, k.date_to, k.status::text,
             coalesce(
               (select p.election_id from contest c join contest p on p.id = c.previous_round_id
                where c.election_id = k.id and p.election_id <> k.id limit 1),
               (select g.id from election g
                where g.polity_id = k.polity_id and g.kind = 'general' and g.parent_id is null
                  and g.date_from between k.date_from - 75 and k.date_from - 1
                order by g.date_from desc limit 1))
           from election k join external_id x on x.entity_id = k.id and x.scheme = 'us.nara.election'
           where k.kind = 'indirect'"""
    ).fetchall()
    linked = 0
    for election, polity, kind, start, end, status, umbrella in stages:
        if umbrella is not None:
            cs.add(
                "election",
                id=election,
                polity_id=polity,
                parent_id=umbrella,
                kind=kind,
                date_from=start,
                date_to=end,
                status=status,
            )
            linked += 1
    print(f"{linked} of {len(stages)} Electoral College votes and contingent elections placed under their cycle")
    print(f"{len(joined)} merges, {attached} FEC IDs attached, {len(conflicts)} groups with several FEC people skipped")
    for conflict in conflicts[:40]:
        print(conflict)
    print(f"{len(mismatched)} FEC IDs moved from a differently named person to the book's:")
    for line in mismatched:
        print(line)
    named = dict(conn.execute(LABELS, [[str(person) for person, _, _ in joined]]).fetchall())
    return [
        (str(person), str(survivor), "fec", named.get(str(person)) or "", evidence)
        for person, survivor, evidence in joined
    ]


def emit() -> Path:
    books = (fec.PARSED / "books.parquet").exists()
    with connect() as conn:
        conn.execute("set statement_timeout = '30min'")
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary=(
                "People matched by FEC candidate ID across the FEC's books, its filings, and the Electoral College, "
                "and each Electoral College vote placed under the general election that chose its electors; "
                if books
                else ""
            )
            + (
                "the other bearers of a Wikidata person's full name, suffix, and middle initials joined to that person "
                "when they stood only in its states, no more than three remain there, they stood at a plausible age "
                "for its birth date, and they stood for one of its seats, for one of its offices or bodies, in one of "
                "its towns, or for its party statewide, each with a cap on how common the name is; plus pairs joined "
                "by hand"
            ),
            polity="US",
            kind="match",
        )
        merges = _fec(conn, cs) if books else []
        if not books:
            print(f"{fec.PARSED / 'books.parquet'} is missing, so the FEC stage is skipped")
        rows = _rows(conn)
        people = _people(conn, rows["person"].unique().to_list())
        gather(rows, people)
        with APART.open(newline="", encoding="utf-8") as handle:
            different = {frozenset((entry["one"], entry["two"])) for entry in csv.DictReader(handle, delimiter="\t")}
        groups, linked, refused = plan(people, different)
        found = {
            value
            for *_, mine, _, _ in linked
            for value in (*mine.seat.split("|"), mine.party, mine.polity)
            if value is not None and len(value) == 36
        }
        label = dict(conn.execute(LABELS, [list(found)]).fetchall())
        rules: dict[str, tuple[str, str]] = {}
        for _, person, tier, _, mine, theirs, note in linked:
            line, area = mine.seat.split("|")
            place = label.get(mine.polity, "") if tier == "town" else label.get(line, line)
            if tier == "seat" and area != "office":
                place = f"{place}, {label.get(area, area)}"
            if tier == "state":
                place = mine.state
            party = f", {label.get(mine.party, mine.party)}" if mine.party and tier != "seat" else ""
            rules[person] = (tier, f"{tier}: {place}{party}, {mine.day} and {theirs.day}; {note}")
        tally = Counter[str]()
        for members in groups.values():
            survivor = max(
                members,
                key=lambda person: (
                    bool(people[person].ids.get("wikidata")),
                    people[person].tenures,
                    people[person].candidacies,
                    -UUID(person).int,
                ),
            )
            into = str(cs.survivors.get(UUID(survivor), UUID(survivor)))
            for person in members:
                if person == into or UUID(person) in cs.survivors:
                    continue
                cs.merge(UUID(person), UUID(into))
                tier, evidence = rules.get(person, ("chained", ""))
                tally[tier] += 1
                merges.append((person, into, tier, people[person].name, evidence))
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
        print(
            f"{sum(tally.values())} name merges by rule {dict(tally.most_common())}; refused {dict(refused.most_common())}"
        )
        folder = cs.write()
        pl.DataFrame(merges, schema=["duplicate", "survivor", "rule", "name", "evidence"], orient="row").write_csv(
            folder / "merges.tsv.gz", separator="\t", compression="gzip", check_extension=False
        )
        return folder
