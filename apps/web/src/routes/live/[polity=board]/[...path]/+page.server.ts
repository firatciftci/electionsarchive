import { error } from "@sveltejs/kit";
import { boardPage } from "#lib/server/live-boards.js";
import type { PageServerLoad } from "./$types";

export const load: PageServerLoad = async ({ params }) => {
  const page = await boardPage(`${params.polity}/${params.path}`);
  if (page == null) {
    error(404);
  }
  return { page };
};
