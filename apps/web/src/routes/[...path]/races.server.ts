import type { shapesOf } from "#lib/map/hexes.js";
import type { archive } from "#lib/server/pages.js";
import { isHeavy } from "#lib/remote.js";
import { sparse } from "#lib/server/sparse.js";
import { tallied } from "./tally.js";

type Election = Awaited<
  Extract<Awaited<ReturnType<typeof archive>>, { kind: "election" }>["body"]
>;
type Races = Election["election"]["races"];

const BOARD = 49;
const FLOOR = 12;
const WEIGHT = 64_000;
const QUESTIONS = 7;
const PULL = { executive: 4, general: 1, special: 0.25 };
const CROWD = 40;
const TILED = /^us\/[a-z]{2}\/[^/]+$/u;
const LEGEND = 8;
const FOLD = 18;
const FOLDED = 20;

function isQuestion(race: { kind: string }) {
  return race.kind === "ballot_question";
}

const laid = new WeakMap<Races, ReturnType<typeof arrange>>();

function arrange(races: Races) {
  const isDeferred = races.some((race) => race.deferred != null);
  const shaped = races.map((race) => {
    const loose = new Set(
      race.results.flatMap((row) => (row.party == null ? [row.key] : [])),
    );
    const isStaffed = race.holders != null && isHeavy(race.holders);
    const wards = race.wards ?? [];
    const isFolded = wards.length > FOLDED;
    const staffed = {
      ...race,
      results: race.results.map((row) => sparse(row)),
      shapes: [] as ReturnType<typeof shapesOf>,
      wards: isFolded
        ? wards.map((row, at) =>
            at < FOLD ? row : { ...row, label: "", field: [] },
          )
        : race.wards,
      isFolded,
      holders:
        race.holders == null || !isStaffed
          ? race.holders
          : {
              places: race.holders.places.slice(0, 0),
              seats: Object.fromEntries(
                Object.entries(race.holders.seats).filter(([key]) =>
                  loose.has(key),
                ),
              ),
            },
      isStaffed,
    };
    if (race.places == null) {
      return { ...staffed, places: null };
    }
    const { legend, rows } = race.places;
    const tally = tallied(race.places);
    const named = Math.max(
      tally.leads.findLastIndex((leads) => leads > 0) + 1,
      LEGEND,
    );
    return {
      ...staffed,
      places: {
        ...race.places,
        legend: legend.slice(0, named),
        rows: isHeavy(rows) ? rows.slice(0, 0) : rows,
        isApart: isHeavy(rows),
        tally,
      },
    };
  });
  const ordered = isDeferred
    ? Map.groupBy(shaped, (race) => race.scope)
        .values()
        .flatMap((group) => [
          ...group.filter((race) => race.results.length !== 1),
          ...group.filter((race) => race.results.length === 1),
        ])
        .toArray()
    : shaped;
  const pick = (rows: typeof ordered) => {
    const picked: typeof ordered = [];
    let total = 0;
    for (const race of rows) {
      total += JSON.stringify(race).length;
      if (
        picked.length >= BOARD ||
        (picked.length >= FLOOR && total > WEIGHT)
      ) {
        break;
      }
      picked.push(race);
    }
    return picked;
  };
  const pull = (race: (typeof ordered)[number]) =>
    (race.valid ?? 0) * PULL[race.level];
  const ranked = ordered.toSorted(
    (a, b) =>
      Number(b.results.length !== 1) - Number(a.results.length !== 1) ||
      pull(b) - pull(a),
  );
  const board = new Set(
    isDeferred
      ? [
          ...pick(ranked.filter((race) => !isQuestion(race))),
          ...ranked.filter((race) => isQuestion(race)).slice(0, QUESTIONS),
        ]
      : pick(ordered),
  );
  return { isDeferred, shaped, ordered, board };
}

export function lay(races: Races) {
  const found = laid.get(races) ?? arrange(races);
  laid.set(races, found);
  return found;
}

export function split(
  { isDeferred, shaped, ordered, board }: ReturnType<typeof lay>,
  asked: string,
) {
  const kept = new Set([
    ...ordered.filter((race) => race.anchor === asked),
    ...board,
  ]);
  const left = ordered.filter((race) => !kept.has(race));
  return {
    isDeferred,
    races:
      left.length === 0 ? shaped : ordered.filter((race) => kept.has(race)),
    rest:
      left.length === 0
        ? null
        : {
            races: left.filter((race) => !isQuestion(race)).length,
            questions: left.filter((race) => isQuestion(race)).length,
            asked,
          },
    left: {
      at: ordered.flatMap((race, at) => (kept.has(race) ? [] : [at])),
      races: left,
    },
  };
}

export function unplace(
  races: Races,
  contests: Election["election"]["contests"],
) {
  const placed = new Set(
    races.flatMap((race) => [
      ...(race.places?.rows.flatMap((row) => row.path ?? []) ?? []),
      ...(race.path == null ? [] : [race.path]),
    ]),
  );
  return contests.flatMap((contest) =>
    contest.path == null || placed.has(contest.path)
      ? []
      : [{ name: contest.name, path: contest.path }],
  );
}

export function crowd(
  elections: Election["election"]["elections"],
  ledger: Election["ledger"],
) {
  const rounds = new Set(
    ledger?.kind === "rounds"
      ? ledger.rounds.flatMap((round) => round.path ?? [])
      : [],
  );
  const children = elections.filter(
    (child) => !child.isStage && !rounds.has(child.path ?? ""),
  );
  const isCrowded =
    children.length >= CROWD &&
    children.some((child) => !TILED.test(child.path ?? ""));
  return {
    isCrowded,
    elections: isCrowded
      ? elections.filter((child) => child.isStage)
      : elections,
    children: isCrowded ? children : null,
  };
}
