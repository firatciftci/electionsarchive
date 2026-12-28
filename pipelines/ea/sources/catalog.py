import json
from pathlib import Path

import psycopg

from ea.changeset import Changeset
from ea.store import connect

SOURCE = "catalog"
VERSION = "2"
FILE = Path(__file__).with_suffix(".json")
FIELDS = {
    "id",
    "category",
    "name",
    "url",
    "countries",
    "supplies",
    "license",
    "about",
    "quote",
    "publishers",
    "is_group",
    "match",
    "kinds",
    "rank",
    "feeds",
}


def array(values: list[str]) -> str:
    return "{" + ",".join('"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"' for value in values) + "}"


def entries(spec: dict) -> list[dict]:
    found = spec["entries"]
    ids: set[str] = set()
    owners: dict[str, str] = {}
    ranks: set[int] = set()
    for entry in found:
        id = entry["id"]
        if unknown := sorted(entry.keys() - FIELDS):
            raise ValueError(f"catalog {id}: unknown fields {', '.join(unknown)}")
        if id in ids:
            raise ValueError(f"catalog {id}: listed twice")
        ids.add(id)
        for publisher in entry.get("publishers", []):
            if publisher in owners:
                raise ValueError(f"catalog {id}: publisher {publisher!r} is already listed under {owners[publisher]}")
            owners[publisher] = id
        rank = entry.get("rank")
        if (rank is None) != (entry.get("match") is None and not entry.get("kinds")):
            raise ValueError(f"catalog {id}: a ranked group, and only a ranked group, gives a match or kinds")
        if rank is not None:
            if rank in ranks:
                raise ValueError(f"catalog {id}: rank {rank} is taken")
            ranks.add(rank)
    return found


def emit(spec: dict | None = None) -> str:
    found = entries(spec or json.loads(FILE.read_text()))
    with connect() as conn:
        for entry in found:
            if (pattern := entry.get("match")) is not None:
                try:
                    with conn.transaction():
                        conn.execute("select '' ~ %s", [pattern])
                except psycopg.errors.InvalidRegularExpression as error:
                    raise ValueError(f"catalog {entry['id']}: {error}") from error
        cs = Changeset(
            conn,
            pipeline=SOURCE,
            version=VERSION,
            summary="Source catalog: the publishers /sources and releases list, with their category, what they supply, "
            "their terms, and the publisher names and ranked groups that place each source under one entry",
            polity=None,
            kind="edit",
        )
        for ordinal, entry in enumerate(found):
            quote = entry.get("quote") or {}
            cs.add(
                "source_catalog",
                id=entry["id"],
                category=entry["category"],
                ordinal=ordinal,
                name=entry["name"],
                url=entry.get("url"),
                countries=array(entry["countries"]),
                supplies=array(entry["supplies"]),
                license=entry.get("license"),
                about=entry.get("about"),
                quote_text=quote.get("text"),
                quote_url=quote.get("url"),
                quote_lang=quote.get("lang"),
                is_group=entry.get("is_group", False),
                publishers=array(entry.get("publishers", [])),
                rank=entry.get("rank"),
                match=entry.get("match"),
                kinds=array(entry.get("kinds") or []),
                feeds=entry.get("feeds", []),
            )
        cs.manifest["scope"] = {"polity": None, "sweeps": ["source_catalog"]}
        return str(cs.write())
