import { sql } from "drizzle-orm";
import { BOARDS, boardFor } from "#lib/live/boards.js";
import { db } from "#lib/server/db/index.js";

const FRESH_MS = 300_000;
const FRESH_DAYS = 90;

export type Counting = {
  elections: Map<string, { path: string; date: string; polity: string }>;
  paths: Set<string>;
};

let held: { at: number; value: Promise<Counting> } | null = null;
let last: Counting | null = null;

async function load(): Promise<Counting> {
  const found = await db.execute<{
    id: string;
    path: string;
    date: string;
    polity: string;
    contests: Array<string> | null;
  }>(sql`
    with recursive lit as materialized (
      select c.id, c.election_id from contest c join election e on e.id = c.election_id
      where e.date_from between current_date - ${FRESH_DAYS}::int and current_date
        and exists (select from live.switch w where w.name = 'results' and w.shown)
        and exists (select from live.frame f where f.contest_id = c.id and f.status = 'active')
        and not exists (
          select from result_set rs where rs.contest_id = c.id and rs.is_default and rs.kind = 'counted'
            and rs.stage in ('official', 'certified', 'court_revised', 'recount')
        )
    ),
    up(id) as (
      select distinct election_id from lit
      union
      select e.parent_id from election e join up on up.id = e.id where e.parent_id is not null
    ),
    listed as (
      select lit.election_id, array_agg(cs.path) as contests
      from lit join slug cs on cs.entity_id = lit.id and cs.is_current
        and cs.path ~ '^us/([a-z]{2}/)?[0-9]{4}-[0-9]{2}-[0-9]{2}-general/[^/]+$'
      group by lit.election_id
    )
    select e.id, s.path, e.date_from::text as date, e.polity_id as polity, l.contests
    from up join election e on e.id = up.id join slug s on s.entity_id = e.id and s.is_current
    left join listed l on l.election_id = e.id
  `);
  const boarded = await Promise.all(
    BOARDS.map(async (board) => {
      const rows = await db.execute<{
        id: string;
        path: string;
        date: string;
        polity: string;
      }>(sql`
        select e.id, s.path, e.date_from::text as date, e.polity_id as polity
        from slug s join election e on e.id = s.entity_id
        where s.is_current and s.path = ${board.path}
          and e.date_from between current_date - ${FRESH_DAYS}::int and current_date
          and exists (select from live.switch w where w.name = 'results' and w.shown)
          and exists (select from live.board b where b.feed_id = ${board.feed})
      `);
      return rows.rows;
    }),
  );
  const rows = [
    ...found.rows,
    ...boarded.flat().map((row) => ({ ...row, contests: null })),
  ];
  return {
    elections: new Map(
      rows.map((row) => [
        row.id,
        { path: row.path, date: row.date, polity: row.polity },
      ]),
    ),
    paths: new Set(rows.flatMap((row) => [row.path, ...(row.contests ?? [])])),
  };
}

function reload() {
  const value = load();
  held = { at: Date.now(), value };
  value
    .then((loaded) => {
      last = loaded;
    })
    .catch(() => {
      if (held?.value === value) {
        held = null;
      }
    });
}

export async function counting() {
  if (held == null || Date.now() - held.at > FRESH_MS) {
    reload();
  }
  return last ?? held?.value ?? load();
}

const LIVE =
  /^us\/(?:\d{4}-\d{2}-\d{2}-general|[a-z]{2}\/\d{4}-\d{2}-\d{2}-general(?:\/[^/]+)?)$/u;

export function isFresh(path: string) {
  const day = /(?:^|\/)(\d{4}-\d{2}-\d{2})-/u.exec(path)?.[1];
  return (
    day != null && Date.now() - Date.parse(day) <= (FRESH_DAYS + 1) * 86_400_000
  );
}

const isLivePath = (path: string) => LIVE.test(path) || boardFor(path) != null;

export function liveOf(now: Counting, path: string | null) {
  return path != null && isLivePath(path) && now.paths.has(path)
    ? `live/${path}`
    : null;
}

export async function liveFor(path: string) {
  return isLivePath(path) && isFresh(path)
    ? liveOf(await counting(), path)
    : null;
}
