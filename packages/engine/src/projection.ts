import type { Threshold } from "./rules.ts";
import { allocate, qualify } from "./allocation.ts";

type Allocating = Parameters<typeof allocate>[0];

export type ChamberSystem = {
  seats: number;
  rules: Allocating;
  single?: Allocating | undefined;
  threshold?: Threshold | undefined;
  base?: "valid" | "cast" | undefined;
  magnitude?: number | undefined;
  magnitudes?: Record<string, number> | undefined;
  merged?: Record<string, Array<string>> | undefined;
};

export type ProjectedDistrict = {
  id: string;
  seats: number;
  valid: number;
  entries: Array<{ id: string; votes: number; group?: string | undefined }>;
};

export type Projection = {
  districts: Record<string, Record<string, number>>;
  totals: Record<string, number>;
  ties: Array<string>;
};

export function project(
  system: ChamberSystem,
  districts: Array<ProjectedDistrict>,
): Projection {
  const placed: Record<string, Record<string, number>> = {};
  const totals: Record<string, number> = {};
  const ties: Array<string> = [];
  for (const district of districts) {
    const counted = district.entries.filter((entry) => entry.votes > 0);
    if (district.seats < 1 || counted.length === 0) {
      continue;
    }
    const rules =
      district.seats === 1 && system.single != null
        ? system.single
        : system.rules;
    const passed =
      system.threshold == null
        ? null
        : qualify(
            system.threshold,
            counted.map(({ id, votes }) => ({ id, votes })),
            district.valid,
          );
    const eligible =
      passed == null
        ? counted
        : counted.filter((entry) => passed.has(entry.id));
    const result = allocate(rules, district.seats, eligible);
    if (result.tie != null) {
      ties.push(district.id);
    }
    const seats: Record<string, number> = {};
    for (const entry of eligible) {
      const won = result.seats[entry.id] ?? 0;
      if (won === 0) {
        continue;
      }
      const key = entry.group ?? entry.id;
      seats[key] = (seats[key] ?? 0) + won;
      totals[key] = (totals[key] ?? 0) + won;
    }
    placed[district.id] = seats;
  }
  return { districts: placed, totals, ties };
}
