import { sql } from "drizzle-orm";
import type { BoardChamber, BoardElection } from "#lib/live/boards.js";
import { boardFor } from "#lib/live/boards.js";
import { type BoardPage, type Doc, readBoard } from "#lib/live/tally.js";
import { liveDb as db } from "#lib/server/db/index.js";

export type { BoardPage };

const MEMO_MS = 10_000;
const memo = new Map<string, { at: number; value: Promise<BoardPage> }>();

export function isBoard(path: string) {
  return boardFor(path) != null;
}

export async function boardPage(path: string): Promise<BoardPage | null> {
  const found = boardFor(path);
  if (found == null) {
    return null;
  }
  const key = `${found.board.path}/${found.chamber.key}`;
  const hit = memo.get(key);
  if (hit != null && Date.now() - hit.at < MEMO_MS) {
    return hit.value;
  }
  const value = build(found.board, found.chamber);
  memo.set(key, { at: Date.now(), value });
  value.catch(() => {
    if (memo.get(key)?.value === value) {
      memo.delete(key);
    }
  });
  return value;
}

async function build(
  board: BoardElection,
  chamber: BoardChamber,
): Promise<BoardPage> {
  const [rows, shown] = await Promise.all([
    db.execute<{ doc: Doc; as_of: string; fetched_at: string }>(sql`
      select b.doc, b.as_of::text as as_of, x.fetched_at::text as fetched_at
      from live.board b
      left join lateral (
        select fetched_at from live.fetch where feed_id = b.feed_id order by id desc limit 1
      ) x on true
      where b.feed_id = ${board.feed} and b.key = ${chamber.key}
        and b.as_of <= coalesce((
          select h.since from live.hold h
          where h.kind = 'projecting' and h.scope = 'election' and h.target = ${board.path}
        ), 'infinity')
      order by b.as_of desc limit 1
    `),
    db.execute<{ shown: boolean }>(sql`
      select coalesce(bool_or(shown) filter (where name = 'results'), false) as shown from live.switch
    `),
  ]);
  const row = rows.rows[0];
  const isShown = shown.rows[0]?.shown === true;
  const base: BoardPage = {
    kind: "board",
    path: `${board.path}${chamber.key === board.chambers[0]?.key ? "" : `/${chamber.key}`}`,
    election: {
      path: board.path,
      polity: board.polity,
      date: board.date,
      closes: board.closes,
      timeZone: board.timeZone,
      publisher: board.publisher,
      url: board.url,
      map: board.map,
    },
    chamber: {
      key: chamber.key,
      name: chamber.name,
      seats: chamber.system.seats,
      by: chamber.by,
    },
    chambers: board.chambers.map((entry, index) => ({
      key: entry.key,
      name: entry.name,
      path: index === 0 ? board.path : `${board.path}/${entry.key}`,
      seats: entry.system.seats,
    })),
    isShown,
    asOf: row?.as_of ?? null,
    fetchedAt: row?.fetched_at ?? null,
    progress: null,
    parties: [],
    districts: [],
    mismatches: [],
    ties: [],
  };
  if (row == null || !isShown) {
    return base;
  }
  return { ...base, ...readBoard(row.doc, chamber) };
}
