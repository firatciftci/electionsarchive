import argparse
import atexit
import importlib
import os
import resource
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from uuid import UUID

from ea import (
    basemap,
    cache,
    census_calendar,
    checks,
    coverage,
    coverage_check,
    coverage_countries,
    coverage_tables,
    display,
    fixtures,
    layout,
    names,
    portals,
    rasters,
    raw,
    scan_rows,
    scans,
    search,
    statewide,
    tiles,
    touched,
)
from ea.apply import apply, publish, revert, rollup, scope
from ea.store import DATA, connect


def main() -> None:
    parser = argparse.ArgumentParser(prog="ea")
    commands = parser.add_subparsers(dest="command", required=True)
    for step in ("fetch", "parse", "emit"):
        stepping = commands.add_parser(step)
        stepping.add_argument("source", help="registry name, such as ca.elections")
        if step == "fetch":
            stepping.add_argument(
                "--refetch", action="store_true", help="download every file again instead of reusing the raw cache"
            )
    applying = commands.add_parser("apply")
    applying.add_argument("changeset", type=Path, help="changeset artifact directory")
    applying.add_argument(
        "--hold",
        action="store_true",
        help="leave a changeset that passes its checks in pending_review instead of publishing it",
    )
    publishing = commands.add_parser("publish")
    publishing.add_argument("changeset_id", help="a changeset in pending_review")
    reverting = commands.add_parser(
        "revert", help="reject an unpublished changeset or undo a published one no later changeset builds on"
    )
    reverting.add_argument("changeset_id")
    reverting.add_argument("reason")
    for command in (publishing, reverting):
        command.add_argument("--reviewer", type=lambda value: str(UUID(value)), help="user id of the person deciding")
    commands.add_parser("fixtures", help="export the engine's golden-test fixtures from the database")
    commands.add_parser(
        "touched", help="backfill changeset_entity, the records each published changeset touched, from the core tables"
    ).add_argument("table", nargs="?", help="one core table, or entity for creations; all of them by default")
    commands.add_parser("coarse", help="refresh the simplified copies of heavy area geometries used for overlaps")
    commands.add_parser("straddle", help="refresh which contest-map areas straddle their district's boundary")
    commands.add_parser("tiles", help="build one PMTiles archive per boundary set").add_argument(
        "scheme",
        nargs="?",
        help="scheme_code prefix, such as tr or tr.il, one set as scheme/vintage, or a loaded package key such as "
        "cz.volby/geo for the sets of the areas whose geometry it loaded; omit to build every set",
    )
    commands.add_parser(
        "rasters", help="build one area-ID raster PMTiles archive per boundary set of 1,000 or more areas"
    ).add_argument(
        "scheme",
        nargs="?",
        help="scheme_code prefix, or one set as scheme/vintage, such as us.precinct/2024; omit to build every set",
    )
    base = commands.add_parser("basemap", help="build polities' planar basemaps from the latest Protomaps build")
    base.add_argument("scheme", nargs="+", choices=sorted(basemap.COUNTRIES), help="polity schemes, such as us")
    base.add_argument(
        "--historical",
        metavar="DATE",
        help="build only the OpenHistoricalMap layers from the daily planet of DATE (YYMMDD, such as 261111)",
    )
    commands.add_parser("glyphs", help="build the basemap label glyphs the app serves")
    commands.add_parser("worldmap", help="build the home page's world map and Europe inset from Natural Earth")
    commands.add_parser(
        "hexes",
        help="build the hex tile maps the app serves",
    )
    commands.add_parser(
        "cartograms",
        help="build the US House, UK, French, and Turkish cartogram and tile layouts, then the other hex tile maps",
    )
    commands.add_parser("search", help="rebuild the search index from names and slugs")
    commands.add_parser(
        "names",
        help="latin: add Latin-script and sentence-case names to entities that have none, mark all-caps names that "
        "now have a sentence-case form as ballot forms, then apply and publish those changesets (run with "
        "--with pyicu==2.17); model: run the translation and romanization batches for the names the naming pass "
        "queued (on ea-fsn2 from ea-names-model.timer, through anthropic-batch); quote: estimate what model costs",
    ).add_argument("action", choices=("latin", "model", "quote"))
    releasing = commands.add_parser(
        "release",
        help="status: write each country's tier and blockers to data/ops/completeness.json; plan: write the tiers, "
        "target, changes, and review sample of a version to data/releases/<version>/plan.json and review.json "
        "without exporting; build: write the bundles (Parquet, CSV, and GeoParquet), manifest, and CHANGES.md; "
        "check: verify a build and write check.json; publish: put a checked build on the Storage Box and Dataverse, "
        "link it from a GitHub release, then record it",
    )
    releasing.add_argument("action", choices=("status", "plan", "build", "check", "publish"))
    releasing.add_argument(
        "version", nargs="?", help="YYYY.MM, YYYY.MM.N for a fix, or either with -rc.N for a candidate"
    )
    releasing.add_argument("--reason", help="what a fix release fixes, for its changelog")
    commands.add_parser("parties", help="rebuild the precomputed party pages the app serves")
    commands.add_parser("mosaics", help="rebuild the precomputed national map mosaics the app serves")
    recording = commands.add_parser(
        "records", help="rebuild the precomputed election records of the largest polities that changed"
    )
    recording.add_argument("polities", nargs="*", help="polity ids to rebuild whether or not they changed")
    recording.add_argument("--all", action="store_true", help="rebuild every record")
    commands.add_parser("covers", help="fill the precomputed contest covers and race tops that contest pages read")
    crowning = commands.add_parser(
        "crowns", help="refresh the precomputed winner rows of the children of elections with 40 or more children"
    )
    crowning.add_argument("target", nargs="?", help="rebuild every child of one election, or of a polity's elections")
    crowning.add_argument("--all", action="store_true", help="rebuild every child of every such election")
    packaging = commands.add_parser("package", help="check or bulk-load file-first Parquet packages")
    packaging.add_argument("action", choices=["check", "ready", "load", "export", "snapshot", "reference"])
    packaging.add_argument(
        "keys",
        nargs="+",
        help="package keys, such as cz.volby/ps-2021, or cz.volby/ps-2021@v1 to reload a stored version;"
        " for export, pipelines whose changeset-path rows become the package <pipeline>/all;"
        " for snapshot, the file to write; for reference, the folder to write the reference partitions into",
    )
    packaging.add_argument(
        "--snapshot",
        type=Path,
        help="for ready: check against this reference snapshot instead of the database",
    )
    rolling = commands.add_parser("rollup", help="recompute the area rollups of result sets")
    rolling.add_argument("sets", nargs="*", type=int, help="result_set k values")
    rolling.add_argument("--affected", action="store_true", help="add every set with no rollup at its district")
    rolling.add_argument(
        "--scope",
        type=int,
        metavar="SETS",
        help="list the areas with at least this many rolled-up sets in area_day_scope and rebuild their area_day_set rows",
    )
    rolling.add_argument(
        "--rebuild",
        action="store_true",
        help="with --scope, rebuild the area_day_set rows of every area in scope, not only the added ones",
    )
    commands.add_parser("merged", help="list rows anywhere in the database that still reference a merged entity")
    commands.add_parser(
        "capitals",
        help="count preferred person names with an all-caps word of 3+ letters by pipeline, rows to data/logs/capitals.tsv",
    )
    commands.add_parser(
        "coverage",
        help="measure a country's coverage against its goals and write us-coverage.md or "
        "coverage/{cc}-coverage.md to the reports folder (EA_REPORTS), refresh the coverage tables the app's coverage pages read from the states and countries that changed "
        "(rebuild: all of them), "
        "check them against the cited counts, the pages, their twins, and REST, or write world-gaps.md there",
    ).add_argument("polity", help="us, refresh, rebuild, check, world, or a polity with a published census")
    census = commands.add_parser(
        "census",
        help="write .agents/spec/coverage/{cc}-census.md (or world-census.md) from the census tables, keeping its "
        "Research section, "
        "or with 'mark' write the classes a --queued file names into coverage_polity, "
        "or with 'open' list the classes that are neither held nor dispositioned, ranked by estimated votes over effort",
    )
    census.add_argument(
        "targets",
        nargs="+",
        help="two-letter polity codes, open, mark, world (world-census.md from the world tier), or due (scheduled "
        "elections with their After: dates)",
    )
    census.add_argument("--json", action="store_true", help="with open, print JSON")
    census.add_argument("--queued", help="a file whose class:<cc>/<key> mentions mark classes as queued on the page")
    portal = commands.add_parser(
        "portals",
        help="find a state's county results portals and emit them with the rest of results_access as a us.results_access "
        "changeset (census), or emit results_access from a registry CSV (load)",
    )
    portal.add_argument("action", choices=("census", "load"))
    portal.add_argument("target", help="two-letter state code, such as TX, for census; the registry CSV path for load")
    portal.add_argument(
        "--only",
        help="comma-separated platforms (clarity, enhanced_voting, hosted_static) to probe; skips the crawl and keeps "
        "the state's other registry rows",
    )
    scanning = commands.add_parser(
        "scans", help="batch vision pipeline for scanned county tables (manifests in pipelines/scans)"
    )
    scanning.add_argument(
        "action",
        choices=("prepare", "run", "status", "emit", "layout", "statewide", "rows"),
        help="render crops and fill held totals, advance the batch reads once, list manifests, "
        "or emit the tables that passed",
    )
    scanning.add_argument("name", nargs="?", help="manifest name, such as tribune-oh-1876")
    translating = commands.add_parser(
        "i18n",
        help="translate new and changed keys of apps/web/messages/en.json into the locales in "
        "project.inlang/settings.json (or the ones given) on Claude Code (Opus 5.5, medium): glossary, translation, "
        "review, and checks; status shows each run's requests done, percent, and time left; quote prints the estimated cost of a full run; redo retranslates every string into "
        "data/i18n/redo/messages without touching the shipped files, and adopt copies the staged strings that "
        "nobody edited since into apps/web/messages",
    )
    translating.add_argument("action", nargs="?", choices=("run", "status", "quote", "redo", "adopt"), default="run")
    translating.add_argument("locales", nargs="*")
    translating.add_argument("--once", action="store_true", help="advance one step and exit instead of waiting")
    batching = commands.add_parser(
        "batch", help="Message Batches jobs, accounts, and approvals (set ANTHROPIC_API_KEY)"
    )
    batching.add_argument(
        "action",
        choices=("status", "poll", "approve", "account", "cancel", "billed", "check"),
        help="show caps, approvals, and open jobs; collect ended batches; approve dollars for a job prefix; set an "
        "account's remaining credit; cancel a job's open batches; pull billed cost per account; or check that each "
        "account still accepts batches. Every action writes data/ops/batch.json for the ops board",
    )
    batching.add_argument("target", nargs="?", help="job or prefix (us.scans/al-osr-1970) or account name")
    batching.add_argument("usd", nargs="?", type=float, help="dollars for approve or account")
    living = commands.add_parser("live", help="poll official election night feeds into the live schema")
    living.add_argument(
        "action",
        choices=("run", "sync", "status", "check", "backfill"),
        help="poll this poller's enabled feeds until stopped, load ea/live_feeds.toml into live.feed, list feeds, "
        "check that each feed, state, and page will work on the night (exits nonzero on any red row), or rebuild "
        "stored frames by ballot type from their raw files where the totals still match",
    )
    living.add_argument("--poller", default="fsn1", help="which feeds to poll, by their poller column")
    living.add_argument("--once", action="store_true", help="poll each due feed once and stop")
    living.add_argument(
        "--feed",
        help="with check: print one feed's frame totals and unresolved issues, not the readiness table; with "
        "backfill: rebuild only this feed",
    )
    living.add_argument(
        "--contest",
        help="with check --feed: contest path or path prefix to total (us/ar/junction-city/2026-11-03-general/...)",
    )
    caching = commands.add_parser("raw", help="check and maintain the raw cache")
    caching.add_argument(
        "action",
        choices=("verify", "license", "pin", "retire", "push", "pull"),
        help="verify files against the index, stamp licenses from the database, pin Wikipedia fetches to revisions, "
        "move unindexed files to data/retired, or sync the cache with the EA_REMOTE store",
    )
    caching.add_argument("source", nargs="?", help="limit verify, pin, push, or pull to one source, such as us.medsl")
    caching.add_argument("--quick", action="store_true", help="verify sizes only, without hashing")
    args = parser.parse_args()
    (DATA / "logs").mkdir(parents=True, exist_ok=True)
    atexit.register(
        lambda: (
            (DATA / "logs" / "ea-maxrss.tsv")
            .open("a")
            .write(
                f"{time.time():.0f}\t{args.command}\t{getattr(args, 'source', '') if args.command in ('parse', 'emit') else ''}\t"
                f"{max(resource.getrusage(who).ru_maxrss for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)) / 1048576:.3f}\n"
            )
        )
    )
    match args.command:
        case "apply":
            print(apply(args.changeset, publishing=not args.hold))
        case "census":
            if args.targets == ["due"]:
                print(census_calendar.show(args.json))
                return
            from ea import census

            print(census.run(args.targets, args.json, args.queued))
        case "portals":
            print(
                portals.load(Path(args.target))
                if args.action == "load"
                else portals.census(args.target.upper(), args.only.split(",") if args.only else None)
            )
        case "scans":
            print(
                scans.status()
                if args.action == "status"
                else layout.step(args.name)
                if args.action == "layout"
                else scan_rows.step(args.name)
                if args.action == "rows"
                else statewide.step(args.name)
                if args.action == "statewide"
                else statewide.emit(args.name)
                if args.action == "emit" and not (scans.MANIFESTS / f"{args.name.split(',')[0]}.json").exists()
                else getattr(scans, args.action)(args.name)
            )
        case "live":
            from ea import live

            if args.action == "check":
                from ea import live_check

                raise SystemExit(
                    live_check.board_view()
                    if args.feed == "boards"
                    else live_check.feed_view(args.feed, args.contest)
                    if args.feed
                    else live_check.run()
                )
            if args.action == "run":
                live.run(args.poller, args.once)
            elif args.action == "backfill":
                print(live.backfill(args.feed))
            else:
                print(getattr(live, args.action)())
        case "i18n":
            from ea import i18n

            match args.action:
                case "quote":
                    print(i18n.quote(args.locales))
                case "adopt":
                    print(i18n.adopt(args.locales))
                case "status":
                    print("\n".join(i18n.batch.progress(i18n.SOURCE)) or "no translation runs yet")
                case _:
                    print(i18n.run(args.locales, wait=not args.once, redo=args.action == "redo"))
        case "batch":
            from ea import batch

            needs = {"approve": 2, "account": 2, "cancel": 1}.get(args.action, 0)
            if (needs >= 1 and args.target is None) or (needs == 2 and args.usd is None):
                parser.error(f"batch {args.action} needs {'a target and dollars' if needs == 2 else 'a job'}")
            print(
                batch.approve(args.target, args.usd)
                if args.action == "approve"
                else batch.account(args.target, args.usd)
                if args.action == "account"
                else batch.cancel(args.target)
                if args.action == "cancel"
                else getattr(batch, args.action)()
            )
        case "fixtures":
            print(fixtures.export())
        case "touched":
            with connect() as conn:
                touched.backfill(conn, args.table)
        case "coarse":
            with connect() as conn:
                print(display.coarsen(conn))
        case "straddle":
            with connect() as conn:
                print(display.straddle(conn))
        case "tiles":
            print(tiles.build(args.scheme))
        case "rasters":
            print(rasters.build(args.scheme))
        case "basemap":
            if args.historical is not None:
                print(basemap.historical(args.scheme, args.historical))
            else:
                for scheme in args.scheme:
                    print(basemap.build(scheme))
        case "glyphs":
            print(basemap.glyphs())
        case "worldmap":
            from ea import worldmap

            print(worldmap.build())
        case "hexes":
            from ea import hexes

            print(hexes.build_tiles())
        case "cartograms":
            from ea import cartogram, hexes

            print(cartogram.build())
            print(hexes.build_tiles())
        case "search":
            print(search.build())
        case "names":
            from ea import latin

            print({"latin": latin.run, "model": latin.model, "quote": latin.quote}[args.action]())
        case "release":
            from ea import release

            if args.action == "status":
                from ea import completeness

                print(completeness.status())
            elif args.version is None:
                raise SystemExit(f"ea release {args.action} needs a version")
            elif args.action == "build":
                print(release.build(args.version, args.reason))
            else:
                print(
                    {"plan": release.plan, "check": release.check, "publish": release.publish}[args.action](
                        args.version
                    )
                )
        case "parties":
            subprocess.run(
                ["node", "scripts/party-pages.js"], cwd=Path(__file__).resolve().parents[2] / "apps" / "web", check=True
            )
        case "mosaics":
            subprocess.run(
                ["node", "scripts/mosaics.js"], cwd=Path(__file__).resolve().parents[2] / "apps" / "web", check=True
            )
        case "records":
            subprocess.run(
                ["node", "scripts/polity-records.js", *(["--all"] if args.all else args.polities)],
                cwd=Path(__file__).resolve().parents[2] / "apps" / "web",
                check=True,
            )
        case "crowns":
            subprocess.run(
                [
                    "node",
                    "scripts/election-crowns.js",
                    *(["--all"] if args.all else [args.target] if args.target else []),
                ],
                cwd=Path(__file__).resolve().parents[2] / "apps" / "web",
                check=True,
            )
        case "covers":
            subprocess.run(
                ["node", "scripts/contest-covers.js"],
                cwd=Path(__file__).resolve().parents[2] / "apps" / "web",
                check=True,
            )
        case "coverage" if args.polity in ("refresh", "rebuild"):
            print(coverage_tables.refresh(full=args.polity == "rebuild"))
        case "coverage" if args.polity == "check":
            print(coverage_check.check())
        case "coverage" if args.polity == "world":
            print(coverage_countries.world())
        case "coverage" if args.polity == "us":
            print(coverage_tables.refresh())
            print(coverage.us())
        case "coverage":
            print(coverage_countries.report(args.polity))
        case "raw" if args.action in ("push", "pull"):
            print(getattr(raw, args.action)(args.source))
        case "raw":
            cache.main(args.action, args.source, quick=args.quick)
        case "merged":
            with connect() as conn:
                for relation, column, entity, into, merge, rows in checks.merged(conn):
                    print(f"{relation}.{column}: {rows} rows reference {entity}, merged into {into} by {merge}")
        case "capitals":
            with connect() as conn, (DATA / "logs" / "capitals.tsv").open("w", encoding="utf-8") as log:
                counts = Counter()
                for entity, text, lang, pipeline in conn.execute(
                    """select n.entity_id::text, n.text, n.lang, c.pipeline from name n
                       join entity e on e.id = n.entity_id and e.type = 'person'
                       join changeset c on c.id = n.changeset_id
                       where n.is_preferred and n.valid_from is null and n.valid_to is null
                         and n.text ~ '[[:upper:]]{3}'
                         and not exists (select from entity_merge m where m.entity_id = n.entity_id)"""
                ):
                    if any(
                        len(word) >= 3 and word.isupper() and word not in names.ACRONYMS | names.ROMAN
                        for word in names.RUN.findall(text)
                    ):
                        counts[pipeline] += 1
                        log.write(f"{pipeline}\t{entity}\t{lang}\t{text}\n")
                for pipeline, count in counts.most_common():
                    print(f"{pipeline}\t{count}")
                print(f"total\t{counts.total()}")
        case "package":
            from ea import package

            package.run(args.action, args.keys, args.snapshot)
        case "rollup":
            with connect() as conn:
                if args.scope is not None:
                    scope(conn, args.scope, args.rebuild)
                if args.sets or args.affected:
                    rollup(conn, args.sets, args.affected)
        case "publish":
            with connect() as conn:
                publish(conn, args.changeset_id, args.reviewer)
        case "revert":
            with connect() as conn:
                revert(conn, args.changeset_id, args.reason, args.reviewer)
        case step:
            raw.REFETCH = step == "fetch" and args.refetch
            module = importlib.import_module(f"ea.sources.{args.source}")
            for loaded in [loaded for name, loaded in sys.modules.items() if name.startswith("ea.sources.")]:
                if isinstance(source := getattr(loaded, "SOURCE", None), str):
                    raw.parsed(source)
            if step == "parse":
                raw.atomic_parquet()
                for partial in (DATA / "parsed" / args.source).rglob(".*.parquet.*.tmp"):
                    try:
                        os.kill(int(partial.name.rsplit(".", 2)[1]), 0)
                    except ProcessLookupError:
                        partial.unlink(missing_ok=True)
                    except PermissionError:
                        pass
            result = getattr(module, step)()
            if result is not None:
                print(result)
            if raw.HOST and (DATA / "parsed" / args.source).is_dir():
                try:
                    raw.push(args.source)
                except subprocess.SubprocessError:
                    print(f"{args.source} is not on {raw.HOST} yet; run `ea raw push {args.source}`", file=sys.stderr)
