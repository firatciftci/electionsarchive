"""The 2026 Victorian state election from the Victorian Electoral Commission (VEC), while its count is in progress.

The commission's 2026 results pages stay provisional until each district and region is declared, and its files of
first preferences by voting centre come later still. Until then this module builds the election, its 88 Legislative
Assembly contests and 8 Legislative Council contests, and their candidates, with no result sets, outcomes, or seats.
Each district page lists its candidates in ballot order with the party printed on the ballot paper. The region pages
name each Council group but not its candidates, so those come from the commission's list of nominated candidates (a
PDF), which prints each group's candidates in a column in ballot order, then the ungrouped candidates.
"""

import re
import subprocess
from datetime import date
from functools import cache
from html import unescape
from pathlib import Path
from typing import NamedTuple

from ea import changeset, raw
from ea.package import Package

from .vec import (
    ASSEMBLY,
    ASSEMBLY_SYSTEM,
    AUSTRALIA,
    COUNCIL,
    COUNCIL_SYSTEM,
    ROOT,
    SOURCE,
    VEC,
    area,
    key,
    party,
    party_key,
    person_name,
)

DAY = date(2026, 11, 28)
VINTAGE = "2021"
BASE = f"{ROOT}/results/2026-results"
DISTRICTS = f"{BASE}/district-election-page"
REGIONS = f"{BASE}/region-election-page"
DOWNLOADS = f"{BASE}/election-downloads-page"
PATH = f"au/vic/{DAY}-general"
REGION_NAMES = [
    "Eastern Victoria Region",
    "North-Eastern Metropolitan Region",
    "Northern Metropolitan Region",
    "Northern Victoria Region",
    "South-Eastern Metropolitan Region",
    "Southern Metropolitan Region",
    "Western Metropolitan Region",
    "Western Victoria Region",
]


class Candidate(NamedTuple):
    name: str
    party: str


class Region(NamedTuple):
    name: str
    groups: list[tuple[str, str]]
    candidates: list[tuple[str, Candidate]]


def _text(cell: str) -> str:
    return unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cell))).strip()


def _read(url: str) -> str:
    return raw.cached(SOURCE, url).path.read_text(encoding="utf-8")


def district_urls() -> list[str]:
    found = sorted(set(re.findall(r"/results-by-district/([A-Za-z-]+)-District-results\"", _read(DISTRICTS))))
    return [f"{DISTRICTS}/results-by-district/{slug}-District-results" for slug in found]


def region_urls() -> list[str]:
    found = sorted(set(re.findall(r"/region-summary-page/([A-Za-z-]+)-Region-results\"", _read(REGIONS))))
    return [f"{REGIONS}/region-summary-page/{slug}-Region-results" for slug in found]


def candidates_url() -> str:
    link = re.search(r'<a href="(/-/media/[0-9a-f]+\.pdf)">candidate information PDF</a>', _read(DOWNLOADS))
    if not link:
        raise ValueError("2026: the election downloads page links no list of nominated candidates")
    return f"{ROOT}{link.group(1)}"


def files() -> list[str]:
    return [DISTRICTS, REGIONS, DOWNLOADS, candidates_url(), *district_urls(), *region_urls()]


def fetch() -> None:
    for url in (DISTRICTS, REGIONS, DOWNLOADS):
        raw.fetch(SOURCE, url, suffix=".html")
    raw.fetch(SOURCE, candidates_url(), suffix=".pdf")
    raw.fetch_many(SOURCE, [*district_urls(), *region_urls()], suffix=".html")


def _main(url: str) -> tuple[str, list[list[str]]]:
    html = _read(url)
    body = html[html.index("<main") :]
    title = re.search(r"<h1>\s*([^<]+?) results\s*<", body, flags=re.IGNORECASE)
    tables = re.findall(r"<table.*?</table>", body, flags=re.DOTALL)
    if not title or not tables:
        raise ValueError(f"2026 {url}: the results page has an unexpected layout")
    rows = [
        [_text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.DOTALL)]
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tables[0], flags=re.DOTALL)
    ]
    return _text(title.group(1)), [r for r in rows if r]


def district(url: str) -> tuple[str, list[Candidate]]:
    title, rows = _main(url)
    if not title.lower().endswith(" district"):
        raise ValueError(f"2026 {url}: {title!r} is not a district")
    listed = [Candidate(r[0], r[1]) for r in rows if len(r) == 4 and re.fullmatch(r"[\d,]+", r[2])]
    if len(listed) < 2:
        raise ValueError(f"2026 {title}: the page lists {len(listed)} candidates")
    return title[: -len(" district")], listed


def _words(pdf: Path) -> list[list[tuple[float, float, str]]]:
    xhtml = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    return [
        [
            (float(x), float(y), unescape(text))
            for x, y, text in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)"[^>]*>([^<]*)</word>', page)
        ]
        for page in re.findall(r"<page [^>]*>(.*?)</page>", xhtml, flags=re.DOTALL)
    ]


def _lines(words: list[tuple[float, float, str]]) -> list[tuple[float, str]]:
    rows: dict[float, list[tuple[float, str]]] = {}
    for x, y, text in words:
        rows.setdefault(round(y, 1), []).append((x, text))
    return [(y, " ".join(t for _, t in sorted(rows[y]))) for y in sorted(rows)]


WRAPPED = {"PATHANJALIMA-NOHARAR,": "PATHANJALIMANOHARAR,", "VEERAPPA-GOUNDER,": "VEERAPPAGOUNDER,"}
LETTER = re.compile(r"[A-Z]{1,2}|Ungrouped")


def _columns(page: list[tuple[float, float, str]]) -> list[tuple[str, list[tuple[float, str]]]]:
    """The candidate columns of one Council page of the list, left to right, each with its lines top to bottom. The
    last row of group letters heads the candidates; the row above it heads the groups' names."""
    rows: dict[float, list[tuple[float, str]]] = {}
    for x, y, text in page:
        rows.setdefault(round(y, 1), []).append((x, text))
    heads = [y for y, words in rows.items() if all(LETTER.fullmatch(t) for _, t in words)]
    if not heads:
        return []
    top = max(heads)
    columns = sorted(rows[top])
    out = []
    for i, (x, label) in enumerate(columns):
        right = columns[i + 1][0] if i + 1 < len(columns) else 10_000.0
        inside = [(wx, wy, t) for wx, wy, t in page if wy > top + 5 and x - 2 <= wx < right - 2 and t.strip()]
        out.append((label, _lines(inside)))
    return out


def _upper(text: str) -> bool:
    """A line of a candidate's name: the list prints surnames, and single names, in capitals."""
    letters = [c for c in text if c.isalpha()]
    return len(letters) > 1 and sum(c.isupper() for c in letters) >= 0.6 * len(letters)


def _fold(lines: list[str]) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\s*[-–—]\s*", " - ", " ".join(lines))).strip().lower()


def council_lists(labels: frozenset[str]) -> dict[str, list[tuple[str, Candidate]]]:
    """Each region's Council candidates in ballot order, each with its group letter (empty when ungrouped) and the
    party printed under the name, read from the list of nominated candidates; `labels` are the party names the
    results pages print, which tell a party line from the candidate's locality."""
    out: dict[str, list[tuple[str, Candidate]]] = {}
    folded = {_fold([label]): label for label in labels}
    region = ""
    for page in _words(raw.cached(SOURCE, candidates_url()).path):
        lines = _lines(page)
        if not lines or not lines[0][1].startswith("Legislative Council candidates"):
            continue
        named = next((t for _, t in lines[:4] if t.endswith(" Region")), None)
        if named:
            region = named.removeprefix("Legislative Council candidates").strip()
        for label, column in _columns(page):
            blocks: list[tuple[list[str], list[str]]] = []
            for _, text in column:
                if _upper(text) and blocks and blocks[-1][0][-1].endswith("-") and not blocks[-1][1]:
                    joined = blocks[-1][0][-1] + text
                    blocks[-1][0][-1] = WRAPPED.get(joined, joined)
                elif _upper(text):
                    blocks.append(([text], []))
                elif blocks:
                    blocks[-1][1].append(text)
            for parts, rest in blocks:
                name = " ".join(parts)
                if name.endswith(","):
                    name, rest = f"{name.removesuffix(',')}, {rest[0] if rest else ''}", rest[1:]
                printed = next(
                    (folded[_fold(rest[:k])] for k in range(len(rest), 0, -1) if _fold(rest[:k]) in folded), ""
                )
                group = "" if label == "Ungrouped" else label
                out.setdefault(region, []).append((group, Candidate(name, printed)))
    return out


def region_name(url: str) -> str:
    """The region a page reports, by its address: one page's heading names the wrong region."""
    slug = re.sub(r"[^a-z]", "", url.rsplit("/", 1)[1].lower().removesuffix("-results"))
    return next(n for n in REGION_NAMES if re.sub(r"[^a-z]", "", n.lower()) == slug)


@cache
def regions() -> list[Region]:
    lists = council_lists(labels())
    out = []
    for url in region_urls():
        rows = _main(url)[1]
        title = region_name(url)
        groups = [(r[0], r[1]) for r in rows if len(r) == 7 and re.fullmatch(r"[A-Z]{1,2}", r[0])]
        listed = lists.get(title)
        if not groups or not listed:
            raise ValueError(f"2026 {title}: no groups or no candidates")
        if [g for g, _ in groups] != list(dict.fromkeys(g for g, _ in listed if g)):
            raise ValueError(f"2026 {title}: the page's groups and the list's columns differ")
        named = {g for g, label in groups if not label.startswith("Group ")}
        unlabeled = [c.name for g, c in listed if g in named and not c.party]
        if unlabeled:
            raise ValueError(f"2026 {title}: candidates of party groups with no party line: {unlabeled}")
        out.append(Region(title, groups, listed))
    return out


@cache
def districts() -> list[tuple[str, list[Candidate]]]:
    return [district(url) for url in district_urls()]


@cache
def labels() -> frozenset[str]:
    found = {c.party for _, listed in districts() for c in listed if c.party}
    for url in region_urls():
        found |= {
            r[1]
            for r in _main(url)[1]
            if len(r) == 7 and re.fullmatch(r"[A-Z]{1,2}", r[0]) and not r[1].startswith("Group ")
        }
    return frozenset(found | {part.strip() for label in found if " / " in label for part in label.split(" / ")})


def parties() -> dict[str, str]:
    names: dict[str, str] = {}
    for _, listed in districts():
        for c in listed:
            if c.party:
                names.setdefault(party_key(c.party), c.party)
    for region in regions():
        for _, c in region.candidates:
            if c.party:
                names.setdefault(party_key(c.party), c.party)
    return names


def election() -> Package:
    p = Package(
        f"{SOURCE}/{DAY}",
        SOURCE,
        "The 2026 Victorian state election, Legislative Assembly and Legislative Council contests and candidates in "
        "ballot order, from the Victorian Electoral Commission, while the count is in progress",
        depends=[f"{SOURCE}/geo", f"{SOURCE}/registry"],
    )
    p.external |= {AUSTRALIA}
    for url in files():
        p.artifact(raw.cached(SOURCE, url), VEC)
    election_id = key("election", DAY)
    p.add(
        "election",
        id=election_id,
        polity_id=AUSTRALIA,
        kind="general",
        date_from=DAY,
        date_to=DAY,
        date_precision="day",
        status="held",
    )
    p.name(election_id, "2026 Victorian state election", "en", "official")
    p.add("slug", path=PATH, entity_id=election_id, is_current=True)

    def option(
        contest: str, ids: tuple[object, ...], position: int, candidate: Candidate, party_id: str | None
    ) -> None:
        id = key("option", DAY, *ids, candidate.name)
        p.add(
            "contest_option",
            id=id,
            contest_id=contest,
            kind="candidate",
            party_id=party_id,
            ballot_position=position,
            ballot_label=candidate.name,
        )
        person = key("person", DAY, *ids, candidate.name)
        p.add("person", id=person)
        p.name(person, person_name(candidate.name), "en", "official")
        p.add(
            "candidacy",
            id=key("candidacy", DAY, *ids, candidate.name),
            person_id=person,
            option_id=id,
            role="head",
            ballot_name=candidate.name,
            member_of_party_id=party_id,
            is_independent=party_id is None,
        )

    seats = districts()
    if len(seats) != 88:
        raise ValueError(f"2026: {len(seats)} districts, not 88")
    for name, listed in seats:
        contest = key("contest", DAY, "assembly", name)
        p.add(
            "contest",
            id=contest,
            election_id=election_id,
            kind="body_seats",
            body_id=ASSEMBLY,
            district_area_id=area("au-vic.district", f"{VINTAGE}:{name}"),
            magnitude=1,
            round_number=1,
            electoral_system_id=ASSEMBLY_SYSTEM,
            default_result_kind="counted",
        )
        p.name(contest, name, "en", "official")
        p.add("slug", path=f"{PATH}/assembly-{changeset.slug(name)}", entity_id=contest, is_current=True)
        for position, candidate in enumerate(listed, 1):
            option(contest, (name,), position, candidate, party(candidate.party) if candidate.party else None)
    zones = regions()
    if len(zones) != 8:
        raise ValueError(f"2026: {len(zones)} regions, not 8")
    for region in zones:
        contest = key("contest", DAY, "council", region.name)
        p.add(
            "contest",
            id=contest,
            election_id=election_id,
            kind="body_seats",
            body_id=COUNCIL,
            district_area_id=area("au-vic.region", f"{VINTAGE}:{region.name}"),
            magnitude=5,
            round_number=1,
            electoral_system_id=COUNCIL_SYSTEM,
            default_result_kind="counted",
        )
        p.name(contest, region.name, "en", "official")
        p.add("slug", path=f"{PATH}/council-{changeset.slug(region.name)}", entity_id=contest, is_current=True)
        for position, (_, candidate) in enumerate(region.candidates, 1):
            pid = party(candidate.party) if candidate.party else None
            option(contest, ("council", region.name), position, candidate, pid)
    return p
