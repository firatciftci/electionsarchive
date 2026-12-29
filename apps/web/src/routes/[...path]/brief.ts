import type { orpc } from "#lib/rpc.js";

const NAMED = 4;

export function brief(
  found: Awaited<ReturnType<typeof orpc.elections.counties.call>> | null,
) {
  if (found == null) {
    return null;
  }
  let governments = 0;
  const counties = found.counties.map((county) => {
    governments += county.governments.length;
    return {
      ...county,
      count: county.governments.length,
      governments: county.governments.slice(0, NAMED),
    };
  });
  return { ...found, counties, governments };
}
