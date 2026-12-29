import { thin } from "#lib/rows.js";
import { call } from "#lib/server/pages.js";
import { router } from "#lib/server/rpc/router.js";

async function read(path: string) {
  const { id } = await call(router.elections.locate, { path });
  const [{ name, coverage, races }, hexes] = await Promise.all([
    call(router.elections.get, { id }),
    call(router.seats.hexes, { id }).catch(() => null),
  ]);
  const race = races.find((entry) => entry.map != null && entry.places != null);
  const states =
    race == null ? await call(router.elections.states, { id }) : null;
  const rounds = races.filter(
    (entry) =>
      entry === race ||
      (entry.name === race?.name && (entry.round ?? 1) > (race.round ?? 1)),
  );
  return { name, coverage, races: rounds, hexes, states };
}

export async function scene(path: string) {
  const { races, ...rest } = await read(path);
  return {
    ...rest,
    races: races.map(
      ({ name, count, round, electors, map, results, places }) => ({
        name,
        count,
        round,
        electors,
        map,
        results,
        places: places == null ? null : { ...places, rows: thin(places.rows) },
      }),
    ),
  };
}

export async function outline(path: string) {
  const { races } = await read(path);
  const race = races.find((entry) => entry.map != null && entry.places != null);
  if (race?.map == null) {
    return null;
  }
  return {
    map: { frame: race.map.frame, parted: race.map.parted },
    places: race.places?.rows.length ?? 0,
  };
}
