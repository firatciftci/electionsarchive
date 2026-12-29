import type { chamber } from "#lib/server/pages.js";
import { fold } from "#lib/steps.js";

type Terms = Awaited<ReturnType<typeof chamber>>["terms"];

function folded(terms: Terms) {
  return terms.map((term) => fold(term.steps));
}

const kept = new WeakMap<Terms, ReturnType<typeof folded>>();

export function stepsOf(terms: Terms) {
  const found = kept.get(terms) ?? folded(terms);
  kept.set(terms, found);
  return found;
}
