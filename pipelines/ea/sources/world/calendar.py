"""Upcoming elections from the world calendar (`pipelines/ea/calendar/world.tsv`), created before polling day.

A row whose `prepoll` is `world.calendar` becomes one package holding the election alone, with its status, date, name,
and slug, cited to the official page that states the date. Its contests, candidacies, and results come later from the
row's `owner` pipeline, which adopts the election by merging it into its own.
"""

import csv
from datetime import date
from functools import cache
from pathlib import Path
from typing import NamedTuple
from uuid import uuid5

from ea import package, raw
from ea.package import Package

SOURCE = "world.calendar"
CALENDAR = Path(__file__).resolve().parents[2] / "calendar" / "world.tsv"


class Row(NamedTuple):
    day: date
    polity: str
    kind: str
    status: str
    name: str
    slug: str
    elects: str
    body: str
    date_url: str
    owner: str
    prepoll: str
    note: str


def key(kind: str, *parts: object) -> str:
    return str(uuid5(package.NAMESPACE, "\x1f".join([SOURCE, kind, *(str(part) for part in parts)])))


def polity(iso: str) -> str:
    return str(uuid5(package.NAMESPACE, f"polity\x1f{iso}"))


@cache
def rows() -> list[Row]:
    with CALENDAR.open(newline="") as file:
        return [
            Row(
                date.fromisoformat(line["date"]),
                line["polity"],
                line["kind"],
                line["status"],
                line["name"],
                line["slug"],
                line["elects"],
                line["body"],
                line["date_url"],
                line["owner"],
                line["prepoll"],
                line["note"],
            )
            for line in csv.DictReader(file, delimiter="\t")
        ]


def mine() -> list[Row]:
    return [row for row in rows() if row.prepoll == SOURCE]


def name(row: Row) -> str:
    return f"{SOURCE}/{row.slug.replace('/', '-')}"


def fetch() -> None:
    for row in mine():
        raw.fetch(SOURCE, row.date_url, suffix=".html")


def election(row: Row) -> Package:
    p = Package(name(row), SOURCE, f"{row.name}, created before polling day from the world calendar")
    country = polity(row.polity)
    p.external |= {country}
    source = key("source", row.slug)
    p.add(
        "source",
        id=source,
        kind="official_body",
        publisher=row.body,
        title=f"{row.name}: date of the election",
        url=row.date_url,
    )
    p.artifact(raw.cached(SOURCE, row.date_url), source)
    election_id = key("election", row.slug)
    p.add(
        "election",
        id=election_id,
        polity_id=country,
        kind=row.kind,
        date_from=row.day,
        date_to=row.day,
        date_precision="day",
        status=row.status,
    )
    p.name(election_id, row.name, "en", "official")
    p.add("slug", path=row.slug, entity_id=election_id, is_current=True)
    p.add(
        "citation", id=key("citation", row.slug), entity_id=election_id, source_id=source, locator={"url": row.date_url}
    )
    body = f"{row.elects}. {row.note}" if row.note else f"{row.elects}."
    if row.owner:
        body += f" Results come from `{row.owner}`, which adopts this election by merge."
    p.add("note", id=key("note", row.slug), entity_id=election_id, kind="methodology", body_md=body, lang="en")
    return p


def packages() -> list[str]:
    return [name(row) for row in mine()]


def parse() -> None:
    for row in mine():
        election(row).write()


def emit() -> None:
    package.run("load", packages())
