import csv
import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from itertools import combinations, pairwise
from pathlib import Path
from urllib.parse import urlencode
from uuid import UUID

import httpx
import polars as pl

from ea import raw
from ea.changeset import Changeset
from ea.sources.crosswalk import CANON
from ea.store import Connection, connect

SOURCE = "gb.match"
VERSION = "1"
NEAR = 12 * 366
BEARERS = 4
YOUNGEST = 18
OLDEST = 90
SAME = Path(__file__).with_name("match_same.tsv")
APART = Path(__file__).with_name("match_apart.tsv")
IDENTITIES = ("wikidata", "mnis", "ep.mep", "gb.dc_local.person")
LOCAL = ("municipality", "submunicipal", "county", "special_district")
TITLES = {
    *("alderman", "baron", "baroness", "capt", "captain", "cllr", "col", "colonel", "councillor", "dame", "dr"),
    *("earl", "father", "gen", "general", "hon", "lady", "lieut", "lord", "lt", "major", "miss", "mr", "mrs", "ms"),
    *("mx", "prof", "professor", "rev", "revd", "reverend", "rt", "sir", "the", "viscount"),
}
HONORS = {
    *("am", "bart", "bt", "cb", "cbe", "dbe", "dl", "dso", "esq", "frs", "gcb", "jp", "kbe", "kc", "kcb", "kg", "kt"),
    *("mbe", "mc", "mep", "mla", "mp", "ms", "msp", "obe", "om", "pc", "phd", "qc"),
}
GENERATIONS = {"jr": "junior", "jnr": "junior", "junior": "junior", "sr": "senior", "snr": "senior", "senior": "senior"}
PARTICLES = {"mc", "mac", "de", "di", "da", "du", "le", "la", "van", "von", "st", "ap"}
GENDERS = {"m": "male", "f": "female"}
STOP = {"the", "and", "of", "ward", "division", "constituency", "uk", "parliament", "parliamentary", "electoral"}
GENERIC = {"north", "south", "east", "west", "central", "city", "county", "borough", "burghs", "upper", "lower", "st"}
ELECTION = {
    *("election", "elections", "general", "by", "local", "council", "councils", "metropolitan", "district", "unitary"),
    *("authority", "royal", "parish", "town", "united", "kingdom", "great", "britain", "european", "assembly"),
    *("scottish", "welsh", "senedd", "london", "mayor", "mayoral", "northern", "ireland", "england", "wales"),
    *("scotland", "combined", "police", "crime", "commissioner"),
}
UUIDS = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
DC = "Democracy Club"
DC_ID = "gb.dc_local.person"
DC_TITLE = "Candidate pages, with the records Democracy Club merged"
DC_PERSON = "https://candidates.democracyclub.org.uk/person/{}/"
DC_PAGE = re.compile(r"https://candidates\.democracyclub\.org\.uk/person/(\d+)/")
CANONICAL = re.compile(r'<link rel="canonical" href="https://whocanivotefor\.co\.uk/person/(\d+)/')
TITLE = "Candidacies in UK elections (P3602), with the electoral district (P768) and party (P1268)"
PERIODS = (
    (1000, 1900),
    (1900, 1945),
    (1945, 1980),
    (1980, 2000),
    (2000, 2010),
    (2010, 2016),
    (2016, 2018),
    (2018, 2020),
    (2020, 2023),
    (2023, 2100),
)


def stated_url(start: int, end: int) -> str:
    return "https://query.wikidata.org/sparql?" + urlencode(
        {
            "query": f"""SELECT ?item ?name ?day ?label ?contest ?side WHERE {{ VALUES ?country {{ wd:Q145 wd:Q174193 }}
?item p:P3602 ?held . ?held ps:P3602 ?election . ?election wdt:P17 ?country ; wdt:P585 ?day .
FILTER(YEAR(?day) >= {start} && YEAR(?day) < {end})
OPTIONAL {{ ?item rdfs:label ?name FILTER(LANG(?name) = "en") }}
OPTIONAL {{ ?election rdfs:label ?contest FILTER(LANG(?contest) = "en") }}
OPTIONAL {{ ?held pq:P1268|pq:P102 ?party . ?party rdfs:label ?side FILTER(LANG(?side) = "en") }}
OPTIONAL {{ ?held pq:P768 ?district . ?district rdfs:label ?label FILTER(LANG(?label) = "en") }} }}""",
            "format": "json",
        }
    )


GB = """with recursive gb(id, depth) as (
  select id, 0 from polity where iso_code = 'GB'
  union
  select pp.polity_id, gb.depth + 1 from polity_parent pp join gb on pp.parent_id = gb.id where gb.depth < 6
)"""
CANDIDACIES = (
    GB
    + """
select cy.person_id::text, e.date_from, k.id::text, k.district_area_id::text,
       coalesce(k.body_id, k.office_id)::text, coalesce(o.party_id, cy.member_of_party_id)::text,
       lower(pn.text), c.pipeline, p.kind::text = any(%s),
       exists (select from outcome t where t.option_id = o.id)
       or exists (select from result_set r join result_value v on v.result_set_k = r.k and v.option_k = o.k
                  where r.contest_id = k.id)
from election e
join polity p on p.id = e.polity_id
join contest k on k.election_id = e.id
join contest_option o on o.contest_id = k.id
join candidacy cy on cy.option_id = o.id
join changeset c on c.id = cy.changeset_id
left join lateral (select text from name where entity_id = coalesce(o.party_id, cy.member_of_party_id)
                   and is_preferred order by lang <> 'en' limit 1) pn on true
where e.polity_id in (select distinct id from gb) and e.date_from is not null
"""
)
AREAS = """
with recursive a(id) as (select unnest(%s::uuid[])),
up(id, at, depth) as (
  select id, id, 0 from a
  union all
  select up.id, ap.parent_id, up.depth + 1 from up join area_parent ap on ap.area_id = up.at where up.depth < 5
)
select a.id::text, (select text from name where entity_id = a.id and is_preferred order by lang <> 'en' limit 1),
       coalesce(array_agg(distinct up.at::text) filter (where l.scheme_code = 'gb.lad'), '{}')
from a left join up on up.id = a.id left join area l on l.id = up.at
group by a.id
"""
OVERLAP = """
with seats as (
  select g.area_id as seat, g.geom, coalesce(g.label_point, st_pointonsurface(g.geom)) as point
  from area_geometry g join area a on a.id = g.area_id and a.scheme_code in ('gb.pcon', 'gb.spc', 'gb.senc', 'gb.lac')
), councils as (
  select g.area_id as council, g.geom, coalesce(g.label_point, st_pointonsurface(g.geom)) as point
  from area_geometry g join area a on a.id = g.area_id and a.scheme_code = 'gb.lad'
), wards as (
  select ap.parent_id as council, coalesce(g.label_point, st_pointonsurface(g.geom)) as point
  from area_geometry g join area a on a.id = g.area_id and a.scheme_code = 'gb.ward'
  join area_parent ap on ap.area_id = a.id join area l on l.id = ap.parent_id and l.scheme_code = 'gb.lad'
)
select s.seat::text, w.council::text from seats s join wards w on st_contains(s.geom, w.point)
union select s.seat::text, c.council::text from seats s join councils c on st_contains(c.geom, s.point)
union select s.seat::text, c.council::text from seats s join councils c on st_contains(s.geom, c.point)
"""


@dataclass
class Person:
    name: str
    key: str
    initials: str
    days: set[date] = field(default_factory=set)
    held: set[tuple[date, str | None]] = field(default_factory=set)
    ids: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    birth: date | None = None
    death: date | None = None
    gender: str | None = None
    busy: bool = False
    candidacies: int = 0
    tenures: int = 0


@dataclass
class Statement:
    item: str
    name: str | None
    day: date
    place: str | None
    contest: str | None
    side: str | None


type Edge = tuple[str, str, str, str, str, str, date, date]


def fold(text: str) -> tuple[str, str] | None:
    """The matching key of a name (canonical given name, surname, and any generation) and its middle initials."""
    surname, comma, given = text.partition(",")
    if comma and surname.strip() and given.strip():
        text = f"{given} {surname}"
    shout = text.isupper()
    parts = [part for part in re.split(r"[\s.,]+", re.sub(r"\([^)]*\)|\"[^\"]*\"|“[^”]*”", " ", text)) if part]
    split: list[str] = []
    for index, part in enumerate(parts):
        if not shout and index < len(parts) - 1 and 2 <= len(part) <= 3 and part.isalpha() and part.isupper():
            split.extend(part)
        else:
            split.append(part)
    tokens: list[str] = []
    glue = False
    for part in split:
        plain = "".join(c for c in unicodedata.normalize("NFKD", part.lower()) if not unicodedata.combining(c))
        plain = re.sub(r"[^a-z]", "", plain)
        if not plain:
            continue
        if glue:
            tokens[-1] += plain
        else:
            tokens.append(plain)
        glue = len(tokens) > 1 and not glue and (plain in PARTICLES or plain in ("o", "d") and part[-1] in "'’")
    while tokens and tokens[0] in TITLES:
        tokens.pop(0)
    generation = ""
    while tokens and (tokens[-1] in HONORS or tokens[-1] in GENERATIONS):
        generation = GENERATIONS.get(tokens.pop(), generation)
    if len(tokens) < 2:
        return None
    first = CANON.get(tokens[0], tokens[0])
    return f"{first} {tokens[-1]}{f' {generation}' if generation else ''}", "".join(t[0] for t in tokens[1:-1])


def place(text: str | None) -> frozenset[str]:
    text = re.sub(r"\([^)]*\)", " ", text or "").replace("&", " and ")
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return frozenset(word for word in re.split(r"[^a-z0-9]+", text) if word and word not in STOP)


def allied(one: str | None, two: str | None) -> bool:
    """Whether two party names can name one party, as "Liberal Democrats" and "Welsh Liberal Democrats" do."""
    first, second = place(one) - {"party"}, place(two) - {"party"}
    return not first or not second or first <= second or second <= first


def kin(one: str, two: str) -> bool:
    """Whether two keys can name one person: the same surname, and given names that agree or where one is an initial."""
    first, rest = one.split(" ", 1)
    other, others = two.split(" ", 1)
    return rest == others and (first == other or (len(first) == 1 or len(other) == 1) and first[0] == other[0])


def shadows(rows: pl.DataFrame) -> set[str]:
    """Persons whose every candidacy repeats another person's line of the same name and party in the same contest.

    The line kept is one with a vote or an outcome: gb.leap's 2003 re-emit, for example, left each earlier line beside
    the one that carries the votes.
    """
    doubled = (
        rows.group_by("contest", "key", "party", "person")
        .agg(pl.col("live").any())
        .with_columns(rank=pl.when(pl.col("live")).then(pl.lit("0")).otherwise(pl.lit("1")) + pl.col("person"))
        .with_columns(shadow=pl.col("rank") != pl.col("rank").min().over("contest", "key", "party"))
        .drop("live", "rank")
    )
    by_person = rows.join(doubled, on=["contest", "key", "party", "person"], nulls_equal=True)
    return set(by_person.group_by("person").agg(pl.col("shadow").all()).filter(pl.col("shadow"))["person"].to_list())


def edges(rows: pl.DataFrame) -> pl.DataFrame:
    """Pairs of records that share a key and one of the deterministic rules, at most NEAR days apart.

    seat: candidates for the same ward, division, or constituency of one body, for the same party. council:
    candidates for one council, with a spelled given name that at most BEARERS persons bore there, when consecutive
    bearers stood for the same party at their nearest races.
    """
    seated = rows.filter(pl.col("area").is_not_null() & pl.col("body").is_not_null() & pl.col("party").is_not_null())
    seats = (
        seated.join(seated, on=["key", "area", "body", "side"], suffix="_b")
        .filter(
            (pl.col("person") < pl.col("person_b"))
            & (pl.col("day_b") - pl.col("day")).dt.total_days().abs().is_between(1, NEAR)
        )
        .with_columns(gap=(pl.col("day_b") - pl.col("day")).dt.total_days().abs())
        .sort("gap")
        .unique(["person", "person_b"], keep="first")
        .select("person", "person_b", "key", "day", "day_b", "party", rule=pl.lit("seat"), place=pl.col("area"))
    )
    local = rows.filter(
        pl.col("local") & pl.col("body").is_not_null() & (pl.col("key").str.split(" ").list.first().str.len_chars() > 1)
    )
    stood = local.group_by("body", "key", "person").agg(pl.col("day"), pl.col("side"), pl.col("party"))
    groups = (
        stood.group_by("body", "key")
        .agg(pl.col("person"), pl.col("day"), pl.col("side"), pl.col("party"))
        .filter(pl.col("person").list.len().is_between(2, BEARERS))
    )
    found = []
    for body, key, persons, days, sides, parties in groups.iter_rows():
        races = {
            person: list(zip(day, side, party, strict=True))
            for person, day, side, party in zip(persons, days, sides, parties, strict=True)
        }
        ordered = sorted(persons, key=lambda person: min(race[0] for race in races[person]))
        for one, two in pairwise(ordered):
            mine, theirs = min(
                ((a, b) for a in races[one] for b in races[two]),
                key=lambda pair: (abs((pair[0][0] - pair[1][0]).days), pair[0][1] != pair[1][1]),
            )
            if 1 <= abs((theirs[0] - mine[0]).days) <= NEAR and mine[1] is not None and mine[1] == theirs[1]:
                found.append((one, two, key, mine[0], theirs[0], mine[2], "council", body))
    councils = pl.DataFrame(
        found,
        schema={
            "person": pl.String,
            "person_b": pl.String,
            "key": pl.String,
            "day": pl.Date,
            "day_b": pl.Date,
            "party": pl.String,
            "rule": pl.String,
            "place": pl.String,
        },
        orient="row",
    )
    return pl.concat([seats, councils])


def stated(rows: pl.DataFrame, people: dict[str, Person], statements: list[Statement]) -> list[Edge]:
    """Pairs that a Wikidata item's candidacies (P3602) join: the item's holder and the record of each candidacy it
    states, or two records of the candidacies of an item that no record holds.

    A candidacy finds its record when exactly one person of a kindred key stood that day (or that year, where the
    date gives only a year) in the district Wikidata states, by its exact name or else by a distinctive word of it.
    Where Wikidata states no district, the election's name must share a distinctive word with the name of the ward,
    division, or constituency, or of a council it lies in or overlaps.
    """
    holders: dict[str, set[str]] = defaultdict(set)
    for person, info in people.items():
        for item in info.ids.get("wikidata", ()):
            holders[item].add(person)
    pool: dict[date | int, list[tuple[str, frozenset[str], frozenset[str], str | None]]] = defaultdict(list)
    for person, day, name, names, side in (
        rows.select("person", "day", "area_name", "council_names", "side").unique().iter_rows()
    ):
        around = place(name).union(*(place(other) for other in names or ()))
        pool[day].append((person, place(name), around, side))
        pool[day.year].append((person, place(name), around, side))
    found: dict[str, list[tuple[str, Statement]]] = defaultdict(list)
    claims: dict[str, set[str]] = defaultdict(set)
    for statement in statements:
        owners = holders.get(statement.item, set())
        if len(owners) > 1:
            continue
        key = people[next(iter(owners))].key if owners else (fold(statement.name or "") or ("",))[0]
        if not key:
            continue
        stood = [
            (person, where, around)
            for person, where, around, side in pool[
                statement.day.year if (statement.day.month, statement.day.day) == (1, 1) else statement.day
            ]
            if kin(key, people[person].key) and allied(side, statement.side)
        ]
        if statement.place is not None:
            wanted = place(statement.place)
            words = wanted - GENERIC
            persons = {person for person, where, _ in stood if where == wanted} or {
                person for person, where, _ in stood if where & words
            }
        else:
            words = {word for word in place(statement.contest) - GENERIC - ELECTION if not word.isdigit()}
            persons = {person for person, _, around in stood if around & words}
        if len(persons) != 1:
            continue
        person = next(iter(persons))
        claims[person].add(statement.item)
        found[statement.item].append((person, statement))
    linked: list[Edge] = []
    for item, matches in found.items():
        heads = [next(iter(holders[item]))] if holders.get(item) else []
        for person, statement in matches:
            if len(claims[person]) > 1 or person in heads:
                continue
            if heads:
                linked.append(
                    (
                        heads[0],
                        person,
                        "wikidata",
                        people[person].key,
                        statement.place or "",
                        item,
                        statement.day,
                        statement.day,
                    )
                )
            heads.append(person)
        if not holders.get(item):
            for one, two in pairwise(heads):
                linked.append((one, two, "wikidata", people[one].key, "", item, statement.day, statement.day))
    return linked


def apart(one: str, two: str, people: dict[str, Person], different: set[frozenset[str]]) -> str | None:
    first, second = people[one], people[two]
    if frozenset((one, two)) in different:
        return "listed as different people"
    if first.busy or second.busy:
        return "a changeset of its pipeline is waiting"
    if first.held & second.held:
        return "stood for the same body on the same day"
    if (
        first.initials
        and second.initials
        and not (first.initials.startswith(second.initials) or second.initials.startswith(first.initials))
    ):
        return "middle initials differ"
    for scheme in first.ids.keys() & second.ids.keys():
        if not first.ids[scheme] & second.ids[scheme]:
            return f"different {scheme} identifiers"
    if first.gender is not None and second.gender is not None and first.gender != second.gender:
        return "genders differ"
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
    rows: pl.DataFrame, people: dict[str, Person], statements: list[Statement], different: set[frozenset[str]]
) -> tuple[dict[str, list[str]], list[Edge], Counter[str]]:
    """Group the persons who are one candidate, with the edges that join them and the reasons groups were refused.

    The seat, council, and Wikidata rules join first, and a group merges only when no two of its persons are told
    apart. A Wikidata person with a birth date then absorbs the other bearers of its key, when they number one to
    BEARERS - 1 in the United Kingdom after the first step, none holds a Wikidata item, each stood only at ages
    YOUNGEST to OLDEST, and each stood for the Wikidata person's party in a council where the Wikidata person stood,
    or whose territory overlaps a constituency where the Wikidata person stood, for that party.
    """
    found = edges(rows)
    linked: list[Edge] = [
        (one, two, rule, key, place, party or "", day, other)
        for one, two, key, day, other, party, rule, place in found.iter_rows()
    ]
    linked.extend(stated(rows, people, statements))
    parent: dict[str, str] = {}

    def root(node: str) -> str:
        parent.setdefault(node, node)
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    for one, two, *_ in linked:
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
    linked = [edge for edge in linked if head_of[edge[0]] == head_of[edge[1]]]

    sides: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for person, council, side in (
        rows.select("person", "council", "side").explode("council").drop_nulls().unique().iter_rows()
    ):
        sides[person].add((council, side))
    by_key: dict[str, list[str]] = defaultdict(list)
    for head in groups:
        by_key[people[head].key].append(head)
    for key, heads in by_key.items():
        if not 2 <= len(heads) <= BEARERS or len(key.split(" ")[0]) < 2:
            continue
        holders = [head for head in heads if any(people[member].ids.get("wikidata") for member in groups[head])]
        if len(holders) != 1:
            continue
        anchor = holders[0]
        items = set().union(*(people[member].ids.get("wikidata", set()) for member in groups[anchor]))
        births = {born for member in groups[anchor] if (born := people[member].birth) is not None}
        if len(items) != 1 or len(births) != 1:
            refused["anchor: no single item and birth date"] += 1
            continue
        born = next(iter(births))
        held = set().union(*(sides[member] for member in groups[anchor]))
        stood = set().union(*(people[member].days for member in groups[anchor]))
        joining = []
        for head in heads:
            if head == anchor:
                continue
            days = set().union(*(people[member].days for member in groups[head]))
            shared = set().union(*(sides[member] for member in groups[head])) & held
            if any(not YOUNGEST <= (day - born).days / 365.25 <= OLDEST for day in days):
                refused["anchor: implausible age"] += 1
            elif shared:
                joining.append((head, shared, min(days)))
            else:
                refused["anchor: no council and party in common"] += 1
        everyone = [member for head in [anchor, *(head for head, *_ in joining)] for member in groups[head]]
        reason = next(filter(None, (apart(a, b, people, different) for a, b in combinations(everyone, 2))), None)
        if reason is not None:
            refused[f"anchor: {reason}"] += 1
            continue
        for head, shared, first in joining:
            council, side = min(shared)
            nearest = min(stood, key=lambda day: abs((day - first).days))
            linked.append(
                (anchor, head, "anchor", key, council, f"{next(iter(items))}, {side}, born {born}", nearest, first)
            )
            groups[anchor].extend(groups.pop(head))
    return {head: members for head, members in groups.items() if len(members) > 1}, linked, refused


def prepare(rows: pl.DataFrame, people: dict[str, Person], busy: set[str]) -> pl.DataFrame:
    """Key each candidacy by its person's name, drop shadows, and mark persons whose pipeline has a changeset waiting."""
    rows = rows.filter(pl.col("person").is_in(list(people))).with_columns(
        key=pl.col("person").replace_strict({person: info.key for person, info in people.items()})
    )
    hidden = shadows(rows)
    rows = rows.filter(~pl.col("person").is_in(list(hidden)))
    for person in hidden:
        people.pop(person)
    for person in rows.filter(pl.col("pipeline").is_in(list(busy)))["person"].unique().to_list():
        people[person].busy = True
    for person, day, body in rows.select("person", "day", "body").unique().iter_rows():
        people[person].days.add(day)
        people[person].held.add((day, body))
    for person, count in rows.group_by("person").len().iter_rows():
        people[person].candidacies = count
    return rows


def _rows(conn: Connection) -> pl.DataFrame:
    rows = pl.DataFrame(
        conn.execute(CANDIDACIES, [list(LOCAL)]).fetchall(),
        schema={
            "person": pl.String,
            "day": pl.Date,
            "contest": pl.String,
            "area": pl.String,
            "body": pl.String,
            "party": pl.String,
            "side": pl.String,
            "pipeline": pl.String,
            "local": pl.Boolean,
            "live": pl.Boolean,
        },
        orient="row",
    )
    areas = pl.DataFrame(
        conn.execute(AREAS, [rows["area"].drop_nulls().unique().to_list()]).fetchall(),
        schema={"area": pl.String, "area_name": pl.String, "council": pl.List(pl.String)},
        orient="row",
    )
    overlap = (
        pl.DataFrame(conn.execute(OVERLAP).fetchall(), schema={"area": pl.String, "overlap": pl.String}, orient="row")
        .group_by("area")
        .agg(pl.col("overlap"))
    )
    areas = areas.join(overlap, on="area", how="left").select(
        "area", "area_name", council=pl.concat_list("council", pl.col("overlap").fill_null([])).list.unique()
    )
    councils = dict(
        conn.execute(
            """select distinct on (entity_id) entity_id::text, text from name
               where entity_id = any(%s::uuid[]) and is_preferred order by entity_id, lang <> 'en'""",
            [areas["council"].explode().drop_nulls().unique().to_list()],
        ).fetchall()
    )
    areas = areas.with_columns(
        council_names=pl.col("council").list.eval(pl.element().replace_strict(councils, default=None)).list.drop_nulls()
    )
    return rows.join(areas, on="area", how="left")


def _people(conn: Connection, ids: list[str]) -> dict[str, Person]:
    conn.execute("create temp table gb_match_people (id uuid primary key) on commit drop")
    with conn.cursor() as cursor, cursor.copy("copy gb_match_people (id) from stdin") as copy:
        for person in ids:
            copy.write_row((person,))
    people: dict[str, Person] = {}
    for person, text, birth, precision, death, gender in conn.execute(
        """select p.id::text, n.text, x.birth_date, x.birth_precision::text, x.death_date, x.gender
           from gb_match_people p join person x on x.id = p.id
           left join lateral (select text from name where entity_id = p.id and is_preferred
                              order by lang <> 'en' limit 1) n on true"""
    ).fetchall():
        if text is None or (folded := fold(text)) is None:
            continue
        people[person] = Person(
            text,
            *folded,
            birth=birth if precision is not None else None,
            death=death,
            gender=GENDERS.get(gender, gender),
        )
    for person, scheme, value in conn.execute(
        """select x.entity_id::text, x.scheme, x.value from gb_match_people p
           join external_id x on x.entity_id = p.id and x.scheme = any(%s)""",
        [list(IDENTITIES)],
    ).fetchall():
        if person in people:
            people[person].ids[scheme].add(value)
    for person, count in conn.execute(
        "select t.person_id::text, count(*) from gb_match_people p join tenure t on t.person_id = p.id group by 1"
    ).fetchall():
        if person in people:
            people[person].tenures = count
    return people


def statements(texts: list[str]) -> list[Statement]:
    found = []
    for text in texts:
        for binding in json.loads(text)["results"]["bindings"]:
            if (day := re.match(r"\d{4}-\d\d-\d\d", binding["day"]["value"])) is None:
                continue
            found.append(
                Statement(
                    binding["item"]["value"].rsplit("/", 1)[1],
                    binding.get("name", {}).get("value"),
                    date.fromisoformat(day.group()),
                    binding.get("label", {}).get("value"),
                    binding.get("contest", {}).get("value"),
                    binding.get("side", {}).get("value"),
                )
            )
    return found


def merged() -> dict[str, str]:
    """Map each Democracy Club person id whose page the cache holds to the id its page now carries."""
    found = {}
    for key in raw.keys(SOURCE):
        if (old := DC_PAGE.fullmatch(key)) is not None and (
            new := CANONICAL.search(raw.cached(SOURCE, key).path.read_text(encoding="utf-8"))
        ) is not None:
            found[old.group(1)] = new.group(1)
    return found


def several(groups: dict[str, list[str]], dc: dict[str, set[str]]) -> set[str]:
    """The Democracy Club ids of the groups that hold more than one."""
    found: set[str] = set()
    for members in groups.values():
        if len(values := {value for member in members for value in dc.get(member, ())}) > 1:
            found |= values
    return found


def _plan(
    conn: Connection, busy: set[str], redirects: dict[str, str] | None
) -> tuple[dict[str, Person], dict[str, set[str]], dict[str, list[str]], list[Edge], Counter[str]]:
    rows = _rows(conn)
    people = _people(conn, rows["person"].unique().to_list())
    rows = prepare(rows, people, busy)
    dc = {person: info.ids.pop(DC_ID) for person, info in people.items() if DC_ID in info.ids}
    if redirects is not None:
        for person, values in dc.items():
            people[person].ids[DC_ID] = {redirects.get(value, value) for value in values}
    with APART.open(newline="", encoding="utf-8") as handle:
        different = {frozenset((entry["one"], entry["two"])) for entry in csv.DictReader(handle, delimiter="\t")}
    texts = [raw.cached(SOURCE, stated_url(start, end)).path.read_text(encoding="utf-8") for start, end in PERIODS]
    return people, dc, *plan(rows, people, statements(texts), different)


def fetch() -> None:
    for start, end in PERIODS:
        for attempt in range(4):
            try:
                raw.fetch(
                    SOURCE, stated_url(start, end), suffix=".json", check=lambda path: json.loads(path.read_text())
                )
                break
            except httpx.HTTPStatusError:
                if attempt == 3:
                    raise
                time.sleep(30)
    with connect() as conn:
        conn.execute("set statement_timeout = '30min'")
        _, dc, groups, _, _ = _plan(conn, set(), None)
    held = raw.keys(SOURCE)
    wanted = sorted(several(groups, dc), key=int)
    print(f"{len(wanted)} Democracy Club person pages for groups that hold more than one Democracy Club id")
    for value in wanted:
        if DC_PERSON.format(value) in held:
            continue
        try:
            raw.fetch(SOURCE, DC_PERSON.format(value), suffix=".html")
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 404:
                raise
            print(f"{value}: not found")
        time.sleep(3)


def emit() -> Path:
    with connect() as conn:
        conn.execute("set statement_timeout = '30min'")
        busy = {
            pipeline
            for (pipeline,) in conn.execute(
                "select distinct pipeline from changeset where status in ('draft', 'pending_review')"
            ).fetchall()
        }
        redirects = merged()
        people, dc, groups, linked, refused = _plan(conn, busy, redirects)
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary=(
                "UK candidates who share a name joined when they stood for the same ward, division, or constituency "
                "for the same party at most 12 years apart; or for one council where at most four people bore the "
                "name, for the same party at their nearest races at most 12 years apart; or when Wikidata states the "
                "candidacies of one person; and the other bearers of a Wikidata person's name joined to that person "
                "when no more than three remain in the United Kingdom, they stood at a plausible age for its birth "
                "date, and they stood for its party in a council where it stood or that overlaps its constituency; "
                "plus pairs joined by hand"
            ),
            polity="GB",
            kind="match",
        )
        source = cs.source("Wikidata", TITLE)
        cs.add(
            "source",
            id=source,
            kind="wikidata",
            publisher="Wikidata",
            title=TITLE,
            url="https://www.wikidata.org/wiki/Property:P3602",
            license="CC0 1.0",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        )
        for start, end in PERIODS:
            cs.artifact(raw.cached(SOURCE, stated_url(start, end)), source)
        joined = several(groups, dc)
        if joined:
            pages = cs.source(DC, DC_TITLE)
            cs.add(
                "source",
                id=pages,
                kind="compendium",
                publisher=DC,
                title=DC_TITLE,
                url="https://candidates.democracyclub.org.uk/",
                license="Creative Commons Attribution 4.0",
                license_url="https://creativecommons.org/licenses/by/4.0/",
                attribution="Contains data from Democracy Club (https://democracyclub.org.uk), licensed under CC BY 4.0.",
            )
            held = raw.keys(SOURCE)
            for value in sorted(joined, key=int):
                if DC_PERSON.format(value) in held:
                    cs.artifact(raw.cached(SOURCE, DC_PERSON.format(value)), pages)
        named = {part for *_, where, detail, _, _ in linked for part in (where, detail) if UUIDS.match(part)}
        labels = dict(
            conn.execute(
                """select distinct on (entity_id) entity_id::text, text from name
                   where entity_id = any(%s::uuid[]) and is_preferred order by entity_id, lang <> 'en'""",
                [list(named)],
            ).fetchall()
        )
        rules: dict[str, list[str]] = defaultdict(list)
        for one, two, rule, _, where, detail, day, other in linked:
            text = f"{rule}: {', '.join(filter(None, (labels.get(where, where), labels.get(detail, detail))))}, "
            text += f"{day} and {other}"
            rules[one].append(text)
            rules[two].append(text)
        for person, values in dc.items():
            for value in sorted(values):
                if redirects.get(value, value) != value:
                    rules[person].append(f"democracyclub: {value} merged into {redirects[value]}")
        merges: list[tuple[str, str, str, str, str]] = []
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
            for person in members:
                if person != survivor:
                    cs.merge(UUID(person), UUID(survivor))
                    kinds = " and ".join(sorted({text.split(":")[0] for text in rules[person]})) or "chained"
                    tally[kinds] += 1
                    merges.append((person, survivor, kinds, people[person].name, "; ".join(rules[person])))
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
        own = {
            entity
            for (entity,) in conn.execute(
                "select m.entity_id from entity_merge m join changeset c on c.id = m.changeset_id where c.pipeline = %s",
                [SOURCE],
            ).fetchall()
        }
        with APART.open(newline="", encoding="utf-8") as handle:
            for entry in csv.DictReader(handle, delimiter="\t"):
                pair = UUID(entry["one"]), UUID(entry["two"])
                for entity in pair:
                    if entity in own and len({cs.survivors.get(person, person) for person in pair}) == 1:
                        cs.unmerge(entity, entry["evidence"])
                        tally["undone"] += 1
                        merges.append((str(entity), "", "undone", entry["name"], entry["evidence"]))
        print(f"{len(merges)} merges by rule {dict(tally.most_common())}; refused {dict(refused.most_common())}")
        folder = cs.write()
        pl.DataFrame(merges, schema=["duplicate", "survivor", "rule", "name", "evidence"], orient="row").write_csv(
            folder / "merges.tsv.gz", separator="\t", compression="gzip", check_extension=False
        )
        return folder
