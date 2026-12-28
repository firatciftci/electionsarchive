from collections import defaultdict
from pathlib import Path
from uuid import UUID

from psycopg import sql

from ea import checks
from ea.changeset import Changeset, Snapshot
from ea.package import TABLES
from ea.store import connect

SOURCE = "bare_entities"
VERSION = "1"
MOST = 250_000


def emit() -> list[Path]:
    with connect() as conn:
        conn.execute("set statement_timeout = 0")
        kinds = [
            str(kind)
            for (kind,) in conn.execute("select unnest(enum_range(null::entity_type))::text")
            if TABLES.get(str(kind), (None,))[0] == ("id",)
        ]
        holders = checks.holders(conn, ["entity"])
        found: dict[str, list[tuple[UUID, str]]] = defaultdict(list)
        for kind in kinds:
            rows = conn.execute(
                sql.SQL(
                    """select e.id, c.pipeline, coalesce('package ' || (c.scope->>'package'), c.pipeline)
                       from entity e join changeset c on c.id = e.changeset_id
                       where e.type = %s::entity_type and e.retired_by is null
                         and not exists (select from {} t where t.id = e.id)
                         and not exists (select from entity_merge m where m.entity_id = e.id or m.into_id = e.id)
                         and not exists (select from entity_retirement r where r.entity_id = e.id){}"""
                ).format(
                    sql.Identifier(kind),
                    sql.SQL("").join(
                        sql.SQL(" and not exists (select from {} h where h.{} = e.id)").format(
                            sql.Identifier(relation), sql.Identifier(column)
                        )
                        for relation, column in holders
                    ),
                ),
                [kind],
            ).fetchall()
            for id, pipeline, origin in rows:
                found[pipeline].append((id, f"{checks.DROPPED}{origin}"))
            print(f"{kind}: {len(rows):,} bare entities", flush=True)
        snapshot = Snapshot(conn)
        folders: list[Path] = []
        for pipeline, entities in sorted(found.items()):
            for start in range(0, len(entities), MOST):
                part = entities[start : start + MOST]
                cs = Changeset(
                    conn,
                    pipeline=SOURCE,
                    version=VERSION,
                    summary=(
                        f"Retire {len(part):,} entities that {pipeline} minted and no longer declares: each lost its "
                        "subtype row and every reference when a re-emit dropped it, and only the entity row was left"
                    ),
                    polity=None,
                    kind="correction",
                    snapshot=snapshot,
                )
                for id, reason in part:
                    cs.add("entity_retirement", entity_id=id, reason=reason)
                folders.append(cs.write())
                print(f"{pipeline}: {len(part):,} entities in {folders[-1]}", flush=True)
        return folders
