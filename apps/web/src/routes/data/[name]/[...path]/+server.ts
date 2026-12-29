import { error, json } from "@sveltejs/kit";
import { thin } from "#lib/rows.js";
import { counting, liveOf } from "#lib/server/counting.js";
import { archive, chamber, home } from "#lib/server/pages.js";
import { atlas } from "#lib/server/world.js";
import { crowd, lay, split } from "#routes/[...path]/races.server.js";
import { scene } from "#routes/[...path]/scene.server.js";
import { stepsOf } from "#routes/chambers/[...path]/steps.server.js";
import type { RequestHandler } from "./$types";

type Read = (path: string, search: URLSearchParams) => Promise<unknown>;

async function contest(path: string, search: URLSearchParams) {
  const page = await archive(path, search, false);
  return page.kind === "contest" ? page : error(404);
}

async function election(path: string, search: URLSearchParams) {
  const page = await archive(path, search);
  return page.kind === "election" ? page.body : error(404);
}

const READS: Record<string, Read> = {
  places: async (path, search) =>
    thin((await (await contest(path, search)).body).contest.places?.rows ?? []),
  surround: async (path, search) =>
    thin(
      (await (await contest(path, search)).shapes).surround?.places?.rows ?? [],
    ),
  locator: async (path, search) =>
    (await (await contest(path, search)).body).contest.locator,
  targets: async (path, search) =>
    (await (await contest(path, search)).body).contest.targets,
  race: async (path, search) => {
    const { races } = (await election(path, search)).election;
    const race = races.find((entry) => entry.anchor === search.get("race"));
    return race == null
      ? null
      : {
          rows: thin(race.places?.rows ?? []),
          legend: race.places?.legend ?? [],
          holders: race.holders,
          wards: race.wards,
        };
  },
  rest: async (path, search) =>
    split(
      lay((await election(path, search)).election.races),
      search.get("asked") ?? "",
    ).left,
  contests: async (path, search) =>
    (await election(path, search)).election.contests,
  children: async (path, search) => {
    const found = await election(path, search);
    return crowd(found.election.elections, found.ledger).children;
  },
  elections: async (path, search) => {
    const page = await archive(path, search);
    if (page.kind !== "polity") {
      error(404);
    }
    const now = await counting();
    return page.polity.elections.map((entry) => ({
      ...entry,
      isCounting: liveOf(now, entry.path) != null,
    }));
  },
  steps: async (path) => stepsOf((await chamber(path)).terms),
  scrubber: async (path) => scene(path),
  world: async () => atlas((await home()).polities),
  strata: async () => (await home()).strata,
};

export const GET: RequestHandler = async ({ params, url }) => {
  const read = Object.hasOwn(READS, params.name) ? READS[params.name] : null;
  const search = new URLSearchParams(url.searchParams);
  search.delete("build");
  return json((await read?.(params.path, search)) ?? error(404));
};
