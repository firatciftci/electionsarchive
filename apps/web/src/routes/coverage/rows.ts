import type { CountryTier, Tier } from "#lib/coverage.js";
import { COUNTRY_TIERS, covered, headline, STRICT } from "#lib/coverage.js";
import type { PageData } from "./$types";

type Polity = PageData["polities"][number];

const COLUMNS: Partial<Record<Tier, CountryTier>> = {
  federal: "national",
  statewide: "subnational",
  legislative: "subnational",
};

const columnOf = (key: string) => COLUMNS[key as Tier] ?? key;

export const isStrict = (polity: string, key: string) =>
  STRICT.includes(headline(polity, key).column) && key !== "precinct_shapes";

function kindsOf(classes: Polity["classes"]) {
  const kinds = { held: 0, queued: 0, open: 0, blocked: 0, scoped: 0, out: 0 };
  for (const row of classes) {
    if (row.status === "out_of_scope") {
      kinds.out += 1;
      continue;
    }
    kinds[row.status] += 1;
    kinds.scoped += 1;
  }
  return kinds;
}

export function rowsOf(
  polities: Array<Polity>,
  standing: PageData["standing"]["polities"],
) {
  return polities.map((polity) => {
    const kinds = kindsOf(polity.classes);
    const columns = COUNTRY_TIERS.map((column) => {
      const tiers = polity.tiers.filter(
        (tier) => columnOf(tier.key) === column,
      );
      let done = 0;
      let total = 0;
      for (const tier of tiers) {
        if (tier.cell != null) {
          done += covered(tier.cell, isStrict(polity.polity, tier.key));
          total += tier.cell.total;
        }
      }
      return { column, tiers, share: total === 0 ? null : done / total };
    });
    const released = standing[polity.polity] ?? null;
    return {
      ...polity,
      kinds,
      columns,
      tier: released?.tier ?? (polity.surveyed ? null : -1),
      provisional: released?.provisional ?? false,
      held: kinds.scoped === 0 ? null : kinds.held / kinds.scoped,
      queued: kinds.scoped === 0 ? 0 : kinds.queued / kinds.scoped,
    };
  });
}

export type Row = ReturnType<typeof rowsOf>[number];
