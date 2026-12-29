import { dev } from "$app/env";
import { redirect } from "@sveltejs/kit";
import { apart } from "#lib/remote.js";
import { remember } from "#lib/server/cache.js";
import { house } from "#lib/server/live-board.js";
import { stamped } from "#lib/server/live-page.js";
import { boardNight, liveParts } from "#lib/server/live-parts.js";
import type { PageServerLoad } from "./$types";

export const load: PageServerLoad = async ({ params, setHeaders, url }) => {
  const [{ election, estimates, shown, isNation, control }, stamp] =
    await Promise.all([boardNight(params.path), stamped(params.path)]);
  if (election.slug !== params.path) {
    redirect(307, `/live/board/${election.slug}`);
  }
  setHeaders({ "x-robots-tag": "noindex, follow" });
  const district = isNation
    ? await remember(`live:house:v3:${election.date}`, async () =>
        house(election.id, election.date),
      )
    : null;
  const isFull = dev && url.searchParams.has("rehearsal");
  return {
    ...liveParts(
      { election, estimates },
      isNation ? control : null,
      `${params.path}?view=${isFull ? "full" : "board"}`,
      isFull,
    ),
    shown,
    stamp,
    isNation,
    cartogram:
      district?.cartogram == null
        ? null
        : apart(`/live/parts/${params.path}?of=cartogram`, district.cartogram),
    holders: isNation ? null : control,
  };
};
