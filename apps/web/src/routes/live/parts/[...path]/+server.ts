import { error, json } from "@sveltejs/kit";
import { Remote } from "#lib/remote.js";
import { liveBallot } from "#lib/server/live-ballot.js";
import { house } from "#lib/server/live-board.js";
import { livePage } from "#lib/server/live-page.js";
import { boardNight, liveParts, slim } from "#lib/server/live-parts.js";
import type { RequestHandler } from "./$types";

async function pieces(path: string, view: string) {
  const at = `${path}?view=${view}`;
  if (view === "page") {
    const page = await livePage(path, null);
    return { ...liveParts(slim(page), page.control, at), shown: page.shown };
  }
  const { election, estimates, shown, isNation, control } =
    await boardNight(path);
  if (election.slug !== path) {
    error(404);
  }
  return {
    ...liveParts(
      { election, estimates },
      isNation ? control : null,
      at,
      view === "full",
    ),
    shown,
  };
}

function plain<T>(value: T | Remote<T>) {
  return value instanceof Remote ? value.value : value;
}

export const GET: RequestHandler = async ({ params: { path }, url }) => {
  const of = url.searchParams.get("of");
  if (of === "map") {
    return json((await livePage(path, null)).geography);
  }
  if (of === "ballot") {
    return json(await liveBallot(path));
  }
  const { board, shown, updates } = await pieces(
    path,
    url.searchParams.get("view") ?? "board",
  );
  if (of === "cartogram") {
    return json((await house(board.head.id, board.head.date))?.cartogram);
  }
  if (of === "races") {
    return json(plain(board.stable));
  }
  if (of === "counts") {
    return json(plain(board.changing));
  }
  const sent = <T>(value: T | Remote<T>) =>
    value instanceof Remote ? value.url : value;
  return json({
    shown,
    head: board.head,
    stable: sent(board.stable),
    changing: sent(board.changing),
    updates,
  });
};
