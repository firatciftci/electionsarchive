import { apart, isHeavy } from "#lib/remote.js";
import { chamber } from "#lib/server/pages.js";
import { sparse } from "#lib/server/sparse.js";
import type { PageServerLoad } from "./$types";
import { stepsOf } from "./steps.server.js";

export const load: PageServerLoad = async ({ params }) => {
  const { terms, members, logos, body, parties, ...page } = await chamber(
    params.path,
  );
  const { makeup, parties: seated, ...rest } = body;
  return {
    ...page,
    body: rest,
    parties: parties.map((party) => sparse(party)),
    members:
      members != null && isHeavy(members)
        ? { ...members, members: null }
        : members,
    terms: terms.map(({ steps, ...term }) => term),
    steps: apart(`/data/steps/${params.path}`, stepsOf(terms)),
  };
};
