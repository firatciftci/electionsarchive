import type { LiveElection } from "@ea/analytics/live";
import type { Control, Trail } from "#lib/live/nation.js";
import { holder } from "#lib/live/ballot.js";
import { pulse, sides } from "#lib/live/nation.js";
import { apart } from "#lib/remote.js";
import { liveBallot } from "#lib/server/live-ballot.js";
import { trend } from "#lib/server/live-estimates.js";
import { livePage, stamped } from "#lib/server/live-page.js";
import { liveParts, slim } from "#lib/server/live-parts.js";
import type { PageServerLoad } from "./$types";

const trails = new WeakMap<
  LiveElection,
  { control: Control | null; trail: Trail }
>();

export const load: PageServerLoad = async ({ params, url }) => {
  const segments = params.path.split("/");
  const [page, ballot, state, stamp] = await Promise.all([
    livePage(params.path, url.searchParams.get("at")),
    liveBallot(params.path),
    segments.length === 4
      ? liveBallot(segments.slice(0, 3).join("/"))
      : Promise.resolve(null),
    stamped(params.path),
  ]);
  const { election, estimates, control, geography, ...rest } = page;
  const isSingle = page.isRace && page.place == null;
  const night = slim(page);
  const extra = (name: string) => `/live/parts/${params.path}?of=${name}`;
  const focus =
    isSingle && page.shown.forecasts
      ? (election.races.find((race) => race.slug === page.focus) ?? null)
      : null;
  const contest =
    page.focus == null
      ? null
      : (state?.contests.find((entry) => entry.contest.slug === page.focus)
          ?.contest ?? null);
  return {
    ...rest,
    stamp,
    trail: page.nation == null ? null : trail(election, control),
    board: liveParts(night, control, `${params.path}?view=page`).board,
    geography: geography == null ? null : apart(extra("map"), geography),
    ballot: ballot == null ? null : apart(extra("ballot"), ballot),
    points:
      focus == null
        ? null
        : apart(
            `/live/trend/${focus.slug}?v=${stamp.newest}`,
            await trend(focus),
          ),
    seat:
      contest == null || contest.isMeasure
        ? null
        : {
            held: holder(state?.parties ?? {}, contest.held),
            families: state?.families ?? {},
          },
  };
};

function trail(election: LiveElection, control: Control | null) {
  let found = trails.get(election);
  if (found?.control !== control) {
    const pair = sides(control);
    found = {
      control,
      trail:
        pair == null
          ? []
          : pulse(
              election.races.filter((race) => race.office === "house"),
              control,
              pair,
            ),
    };
    trails.set(election, found);
  }
  return found.trail;
}
