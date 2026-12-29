import type { LiveElection, LiveEstimate } from "@ea/analytics/live";
import { createHash } from "node:crypto";
import type { Control } from "#lib/live/nation.js";
import type { LivePage } from "#lib/server/live-page.js";
import { split } from "#lib/live/board.js";
import { apart } from "#lib/remote.js";
import { night } from "#lib/server/live-page.js";
import { holders } from "#lib/server/rpc/tonight.js";

type Night = {
  election: LiveElection;
  estimates: Record<string, LiveEstimate>;
};

const slims = new WeakMap<
  LiveElection,
  Map<
    string,
    {
      from: Record<string, LiveEstimate>;
      election: LiveElection;
      estimates: Record<string, LiveEstimate>;
    }
  >
>();

const made = new WeakMap<
  LiveElection,
  {
    isTrimmed: boolean;
    control: Control | null;
    estimates: Record<string, LiveEstimate>;
    versions: { races: string; counts: string };
  } & ReturnType<typeof split>
>();

function version(value: unknown) {
  return createHash("sha1")
    .update(JSON.stringify(value))
    .digest("base64url")
    .slice(0, 12);
}

export function liveParts(
  { election, estimates }: Night,
  control: Control | null,
  at: string,
  isFull = false,
) {
  const isTrimmed = !isFull && election.slug.split("/").length === 2;
  let found = made.get(election);
  if (
    found?.isTrimmed !== isTrimmed ||
    found.control !== control ||
    found.estimates !== estimates
  ) {
    const pieces = split(election, estimates, control, isTrimmed);
    found = {
      isTrimmed,
      control,
      estimates,
      versions: {
        races: version(pieces.stable),
        counts: version(pieces.changing),
      },
      ...pieces,
    };
    made.set(election, found);
  }
  const { head, stable, changing, updates, versions } = found;
  return {
    board: {
      head,
      stable: apart(`/live/parts/${at}&of=races&v=${versions.races}`, stable),
      changing: apart(
        `/live/parts/${at}&of=counts&v=${versions.counts}`,
        changing,
      ),
    },
    updates,
  };
}

export async function boardNight(path: string) {
  const { election, estimates, shown } = await night(path);
  const isNation = election.slug.split("/").length === 2;
  return {
    election,
    estimates,
    shown,
    isNation,
    control: await holders(
      election.races,
      election.date,
      election.slug,
      isNation,
    ),
  };
}

export function slim(page: LivePage): Night {
  if (!page.isRace || page.place != null) {
    return page;
  }
  const key = page.focus ?? "";
  let held = slims.get(page.election);
  if (held == null) {
    held = new Map();
    slims.set(page.election, held);
  }
  let found = held.get(key);
  if (found?.from !== page.estimates) {
    found = { from: page.estimates, ...slimmed(page) };
    held.set(key, found);
  }
  return found;
}

function slimmed(page: LivePage) {
  const { races } = page.election;
  const focus = races.find((race) => race.slug === page.focus) ?? null;
  const anchor =
    focus != null && focus.office !== "house"
      ? focus
      : (races.find((race) => race.office === "senate") ??
        races.find((race) => race.office === "governor") ??
        null);
  const full = new Set([focus?.id, anchor?.id]);
  const estimates = { ...page.estimates };
  for (const [id, estimate] of Object.entries(estimates)) {
    if (!full.has(id)) {
      estimates[id] = { ...estimate, units: [] };
    }
  }
  return {
    election: {
      ...page.election,
      races: races.map((race) =>
        full.has(race.id)
          ? race
          : {
              ...race,
              units: [],
              counts: [],
              baseline: [],
              frames: race.frames.slice(-1),
            },
      ),
    },
    estimates,
  };
}
