# electionsarchive.com

An election archive for humans and agents: every election in the world, down to the finest reporting unit and back to each polity's first election. One Postgres + PostGIS source of truth serves a SvelteKit app, a REST API, an MCP server, Markdown and JSON versions of each page, and bulk releases.

## Read first

Read the matching file before working in its area:

- `docs/architecture.md`: flows, repository layout, stack, API surfaces, access, and hosting. Read it before adding a package, service, route family, or dependency.
- `docs/data-model.md`: vocabulary, conventions, and tables. Read it before touching the database, changeset formats, or anything about results, geography, parties, people, offices, or provenance.
- `docs/pipelines.md`: the `ea` CLI, the raw cache, packages, apply and checks, digitization, entity resolution, and live ingestion. Read it before writing or running a pipeline.
- `docs/performance.md`: the procedure cache, warm-up, database settings, query patterns, and coarse geometry. Read it before writing an RPC query or changing the cache.
- `CONTRIBUTING.md`: setup, the checks CI runs, and conventions.

## Invariants

- Every write to core tables is recorded as a changeset: a package load (`uv run ea package load`) for a new source, or the apply path (`uv run ea apply`) for older pipelines and curated edits. Never write to core tables with ad hoc SQL.
- Until launch, a re-emit replaces the facts of a result set its own pipeline last wrote, so a pipeline's own bugs are fixed in place; a disagreeing or finer source publishes a superseding result set. After launch, a published result set is immutable.
- Every number traces to a source and a changeset; digitized numbers also trace to a page and bounding box.
- Official outcomes and seats are stored as declared; engine output is derived and only ever compared against them.
- Locales never occupy a URL path segment.

## Commands

- JavaScript: `pnpm install`, `pnpm dev` (app on http://localhost:5173), `pnpm run check`, `pnpm run test` (engine golden tests), `pnpm run lint`, and `pnpm run format`. The `:fix` variants of lint and format apply fixes.
- Interface text: edit `apps/web/messages/en.json`, run `pnpm run translate` to update every other locale, and commit all the locale files with `apps/web/messages/.source.json`; `pnpm run i18n:check` (run by CI on main) fails on missing, extra, or stale keys. Then run `pnpm run compile-paraglide`. Never edit `apps/web/src/lib/paraglide/`.
- Agent skill: edit `apps/web/src/lib/server/skill.md`, then run `pnpm run skill` to regenerate `skills/electionsarchive/SKILL.md`, the read-only copy that `npx skills add firatciftci/electionsarchive` installs. CI fails when the two drift.
- Database: `docker compose -f infra/compose.yaml up -d`, then `pnpm --filter @ea/db migrate`. The migrations in `packages/db/migrations` are the source of truth for the DDL.
- Python, from `pipelines/`: `uv sync`, `uv run ea --help`, `uv run ruff check`, `uv run ruff format`, and `uv run ty check`.

## Conventions

- Svelte 5 with runes. Strict TypeScript: no `any`; use `unknown` and narrow it.
- Svelte's experimental async mode is off, so `await` in markup and `$derived(await ...)` don't compile; don't turn it back on. Under it, a suspended incoming page kept the outgoing page mounted with the new route's data, the outgoing page crashed on it, and scheduled effects were dropped. To split a route's view code, return the component from a universal `+page.ts` load (see `src/routes/[...path]/+page.ts`). For a small optional widget, use `{#await import(...) then ...}`.
- Keep `packages/engine`, `packages/analytics`, and `packages/view-spec` free of Node-only APIs, because they also run in the browser.
- Every dependency version lives in the `catalog:` section of `pnpm-workspace.yaml`.
- American English in code, copy, and docs.
- Commit messages start with the area they touch, in lowercase (`web: ...`, `engine: ...`, `ca: ...`). Keep one change per pull request, and say how it was checked.
- Never commit secrets or files under `data/`. `.env.example` lists every variable.
