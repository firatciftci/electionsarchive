import { home } from "#lib/server/pages.js";
import type { PageServerLoad } from "./$types";

export const load: PageServerLoad = async () => {
  const { strata, ...found } = await home();
  return { ...found, hasStrata: strata.rows.length > 0 };
};
