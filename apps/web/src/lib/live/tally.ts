import { project, type ProjectedDistrict } from "@ea/engine";
import type { BoardChamber, BoardElection } from "#lib/live/boards.js";

type Candidate = {
  code: string;
  name: string;
  position: number | null;
  votes: number;
  elected: unknown;
};

type Option = {
  code: string;
  votes: number;
  share: number | null;
  seats: number | null;
  candidates?: Array<Candidate>;
};

type Prior = {
  code: string;
  votes: number | null;
  share: number | null;
  seats: number | null;
  now: string;
};

export type Tally = {
  code: string;
  name: string | null;
  at: string | null;
  sent: number | null;
  tables: number | null;
  tables_counted: number | null;
  counted_share: number | null;
  electorate: number | null;
  electorate_counted: number | null;
  magnitude?: number | null;
  votes: number | null;
  valid: number | null;
  blank: number | null;
  null: number | null;
  abstention: number | null;
  turnout: number | null;
  options: Array<Option>;
  last_seat?: { codigo?: string | null } | null;
  closest?: {
    codigo?: string | null;
    votosFaltantes?: number | null;
    porcentajeFaltante?: number | null;
  } | null;
  previous: {
    election: string | null;
    votes: number | null;
    turnout: number | null;
    valid: number | null;
  } | null;
  previous_options?: Array<Prior>;
};

type Label = {
  name: string | null;
  short: string | null;
  group: string | null;
  color: string | null;
};

export type Doc = {
  chamber: string;
  parties: Record<string, Record<string, Label>>;
  nation: Tally;
  districts: Array<Tally>;
  islands: Array<Tally>;
};

export type BoardParty = {
  key: string;
  name: string;
  short: string;
  color: string | null;
  votes: number;
  share: number | null;
  seats: number;
  projected: number;
  previousSeats: number | null;
  previousShare: number | null;
};

export type BoardMark = { key: string; short: string; color: string | null };

export type BoardLastSeat = {
  holder: BoardMark & { name: string | null };
  challenger: BoardMark & { name: string | null };
  needs: number;
  share: number | null;
};

export type BoardDistrict = {
  code: string;
  name: string;
  community: string;
  magnitude: number;
  isMagnitudeOfficial: boolean;
  counted: number | null;
  turnout: number | null;
  previousTurnout: number | null;
  valid: number;
  leader: BoardMark | null;
  last: BoardLastSeat | null;
  parties: Array<
    BoardMark & {
      votes: number;
      share: number | null;
      seats: number;
      projected: number;
      previousSeats: number | null;
      previousShare: number | null;
    }
  >;
  candidates: Array<
    BoardMark & { name: string; votes: number; isElected: boolean }
  >;
};

export type BoardPage = {
  kind: "board";
  path: string;
  election: Pick<
    BoardElection,
    | "path"
    | "polity"
    | "date"
    | "closes"
    | "timeZone"
    | "publisher"
    | "url"
    | "map"
  >;
  chamber: { key: string; name: string; seats: number; by: BoardChamber["by"] };
  chambers: Array<{ key: string; name: string; path: string; seats: number }>;
  isShown: boolean;
  asOf: string | null;
  fetchedAt: string | null;
  progress: {
    counted: number | null;
    tables: number | null;
    tablesCounted: number | null;
    electorate: number | null;
    votes: number | null;
    valid: number | null;
    blank: number | null;
    null: number | null;
    abstention: number | null;
    turnout: number | null;
    previousTurnout: number | null;
    previousElection: string | null;
  } | null;
  parties: Array<BoardParty>;
  districts: Array<BoardDistrict>;
  mismatches: Array<{
    district: string;
    official: Record<string, number>;
    projected: Record<string, number>;
  }>;
  ties: Array<string>;
};

export function readBoard(doc: Doc, chamber: BoardChamber) {
  const labels = doc.parties["11-26"] ?? {};
  const group = (code: string) => labels[code]?.group ?? code;
  const label = (code: string, fallback = code) => {
    const found = labels[code] ?? labels[group(code)];
    return {
      name: tidy(found?.name ?? fallback),
      short: found?.short ?? found?.name ?? fallback,
      color: found?.color ?? null,
    };
  };
  const mark = (code: string): BoardMark => {
    const named = label(code);
    return { key: group(code), short: named.short, color: named.color };
  };
  const isLists = chamber.by === "lists";
  const constituencies = constituenciesOf(doc, chamber);
  const projected = project(
    chamber.system,
    constituencies.map(({ district }) => district),
  );
  const official: Record<string, Record<string, number>> = {};
  for (const { district, tallies } of constituencies) {
    const seats: Record<string, number> = {};
    for (const tally of tallies) {
      for (const option of tally.options) {
        const won = option.seats ?? 0;
        if (won > 0) {
          const key = group(option.code);
          seats[key] = (seats[key] ?? 0) + won;
        }
      }
    }
    official[district.id] = seats;
  }
  const mismatches = [];
  for (const { district } of constituencies) {
    const stated = official[district.id] ?? {};
    const mine = projected.districts[district.id] ?? {};
    const statedTotal = sum(Object.values(stated));
    if (statedTotal !== district.seats) {
      continue;
    }
    const keys = new Set([...Object.keys(stated), ...Object.keys(mine)]);
    for (const key of keys) {
      if ((stated[key] ?? 0) !== (mine[key] ?? 0)) {
        mismatches.push({
          district: district.id,
          official: stated,
          projected: mine,
        });
        break;
      }
    }
  }
  const nation = doc.nation;
  const prior = new Map<string, { seats: number; votes: number }>();
  for (const old of nation.previous_options ?? []) {
    const key = group(old.now);
    const entry = prior.get(key) ?? { seats: 0, votes: 0 };
    entry.seats += old.seats ?? 0;
    entry.votes += old.votes ?? 0;
    prior.set(key, entry);
  }
  const previousValid = nation.previous?.valid ?? null;
  const parties: Array<BoardParty> = [];
  const seen = new Set<string>();
  for (const option of nation.options) {
    const key = group(option.code);
    seen.add(key);
    const named = label(option.code);
    const old = prior.get(key);
    parties.push({
      key,
      name: named.name,
      short: named.short,
      color: named.color,
      votes: option.votes,
      share: option.share,
      seats: option.seats ?? 0,
      projected: projected.totals[key] ?? 0,
      previousSeats: old?.seats ?? null,
      previousShare:
        old == null || previousValid == null || previousValid === 0
          ? null
          : Math.round((old.votes * 10_000) / previousValid) / 100,
    });
  }
  for (const [key, won] of Object.entries(projected.totals)) {
    if (!seen.has(key)) {
      const named = label(key);
      parties.push({
        key,
        name: named.name,
        short: named.short,
        color: named.color,
        votes: 0,
        share: null,
        seats: 0,
        projected: won,
        previousSeats: prior.get(key)?.seats ?? null,
        previousShare: null,
      });
    }
  }
  parties.sort(
    (a, b) =>
      b.seats - a.seats ||
      b.projected - a.projected ||
      b.votes - a.votes ||
      a.key.localeCompare(b.key),
  );
  const districts: Array<BoardDistrict> = [];
  for (const {
    district,
    tallies,
    name,
    isMagnitudeOfficial,
  } of constituencies) {
    const first = tallies[0];
    if (first == null) {
      continue;
    }
    const before = new Map<string, { seats: number; votes: number }>();
    let beforeValid = 0;
    for (const tally of tallies) {
      beforeValid += tally.previous?.valid ?? 0;
      for (const old of tally.previous_options ?? []) {
        const key = group(old.now);
        const entry = before.get(key) ?? { seats: 0, votes: 0 };
        entry.seats += old.seats ?? 0;
        entry.votes += old.votes ?? 0;
        before.set(key, entry);
      }
    }
    const totals = new Map<
      string,
      { votes: number; share: number | null; code: string }
    >();
    for (const tally of tallies) {
      for (const option of tally.options) {
        const key = group(option.code);
        const entry = totals.get(key) ?? {
          votes: 0,
          share: tallies.length === 1 ? option.share : null,
          code: option.code,
        };
        entry.votes += option.votes;
        totals.set(key, entry);
      }
    }
    const rows = [...totals.entries()]
      .map(([key, entry]) => {
        const named = label(entry.code, key);
        const old = before.get(key);
        return {
          key,
          short: named.short,
          color: named.color,
          votes: entry.votes,
          share: entry.share,
          seats: official[district.id]?.[key] ?? 0,
          projected: projected.districts[district.id]?.[key] ?? 0,
          previousSeats: old?.seats ?? null,
          previousShare:
            old == null || beforeValid === 0
              ? null
              : Math.round((old.votes * 10_000) / beforeValid) / 100,
        };
      })
      .filter((entry) => entry.votes > 0 || entry.seats > 0)
      .sort((a, b) => b.votes - a.votes);
    const top = rows[0];
    const candidates = isLists ? [] : ranked(tallies, mark, district.seats);
    districts.push({
      code: district.id,
      name,
      community: COMMUNITIES[district.id.slice(0, 2)] ?? "",
      magnitude: district.seats,
      isMagnitudeOfficial,
      valid: sum(tallies.map((tally) => tally.valid ?? 0)),
      last: isLists
        ? lastList(tallies, mark)
        : lastCandidate(
            candidates,
            district.seats,
            sum(tallies.map((tally) => tally.valid ?? 0)),
          ),
      candidates,
      counted: weighted(tallies, (tally) => tally.counted_share),
      turnout: weighted(tallies, (tally) => tally.turnout),
      previousTurnout: weighted(
        tallies,
        (tally) => tally.previous?.turnout ?? null,
      ),
      leader: top == null || top.votes === 0 ? null : mark(top.key),
      parties: rows,
    });
  }
  return {
    progress: {
      counted: nation.counted_share,
      tables: nation.tables,
      tablesCounted: nation.tables_counted,
      electorate: nation.electorate,
      votes: nation.votes,
      valid: nation.valid,
      blank: nation.blank,
      null: nation.null,
      abstention: nation.abstention,
      turnout: nation.turnout,
      previousTurnout: nation.previous?.turnout ?? null,
      previousElection: nation.previous?.election ?? null,
    },
    parties: parties.filter(
      (party) =>
        party.votes > 0 ||
        party.seats > 0 ||
        party.projected > 0 ||
        (isLists ? false : (party.previousSeats ?? 0) > 0),
    ),
    districts,
    mismatches,
    ties: projected.ties,
  };
}

function constituenciesOf(doc: Doc, chamber: BoardChamber) {
  const system = chamber.system;
  const isLists = chamber.by === "lists";
  const merged = system.merged ?? {};
  const inMerge = new Map<string, string>();
  for (const [id, members] of Object.entries(merged)) {
    for (const member of members) {
      inMerge.set(member, id);
    }
  }
  const groups = new Map<string, Array<Tally>>();
  const names = new Map<string, string>();
  const islandParents = new Set(
    doc.islands.length > 0 ? ["07", "35", "38"] : [],
  );
  const pool = [
    ...doc.districts.filter((tally) => !islandParents.has(tally.code)),
    ...doc.islands,
  ];
  for (const tally of pool) {
    const id = inMerge.get(tally.code) ?? tally.code;
    const list = groups.get(id) ?? [];
    list.push(tally);
    groups.set(id, list);
    names.set(
      id,
      names.has(id)
        ? `${names.get(id) ?? ""} – ${tidy(tally.name ?? tally.code)}`
        : tidy(tally.name ?? tally.code),
    );
  }
  const labels = doc.parties["11-26"] ?? {};
  const result: Array<{
    district: ProjectedDistrict;
    tallies: Array<Tally>;
    name: string;
    isMagnitudeOfficial: boolean;
  }> = [];
  for (const [id, tallies] of groups) {
    const stated = sum(
      tallies.flatMap((tally) =>
        tally.options.map((option) => option.seats ?? 0),
      ),
    );
    const fixed =
      system.magnitudes?.[id] ?? (isLists ? undefined : system.magnitude);
    const declared = tallies.every((tally) => tally.magnitude != null)
      ? sum(tallies.map((tally) => tally.magnitude ?? 0))
      : null;
    const seats = fixed ?? declared ?? stated;
    const entries = isLists
      ? tallies.flatMap((tally) =>
          tally.options.map((option) => ({
            id: option.code,
            votes: option.votes,
            group: labels[option.code]?.group ?? option.code,
          })),
        )
      : candidatesOf(tallies, labels);
    result.push({
      district: {
        id,
        seats,
        valid: sum(tallies.map((tally) => tally.valid ?? 0)),
        entries,
      },
      tallies,
      name: names.get(id) ?? id,
      isMagnitudeOfficial: fixed != null || declared != null || stated > 0,
    });
  }
  return result.sort((a, b) => a.district.id.localeCompare(b.district.id));
}

function candidatesOf(tallies: Array<Tally>, labels: Record<string, Label>) {
  const found = new Map<string, { id: string; votes: number; group: string }>();
  for (const tally of tallies) {
    for (const option of tally.options) {
      for (const candidate of option.candidates ?? []) {
        const entry = found.get(candidate.code) ?? {
          id: candidate.code,
          votes: 0,
          group: labels[option.code]?.group ?? option.code,
        };
        entry.votes += candidate.votes;
        found.set(candidate.code, entry);
      }
    }
  }
  return [...found.values()];
}

const COMMUNITIES: Record<string, string> = {
  "04": "Andalucía",
  "11": "Andalucía",
  "14": "Andalucía",
  "18": "Andalucía",
  "21": "Andalucía",
  "23": "Andalucía",
  "29": "Andalucía",
  "41": "Andalucía",
  "22": "Aragón",
  "44": "Aragón",
  "50": "Aragón",
  "33": "Asturias",
  "07": "Illes Balears",
  "35": "Canarias",
  "38": "Canarias",
  "39": "Cantabria",
  "05": "Castilla y León",
  "09": "Castilla y León",
  "24": "Castilla y León",
  "34": "Castilla y León",
  "37": "Castilla y León",
  "40": "Castilla y León",
  "42": "Castilla y León",
  "47": "Castilla y León",
  "49": "Castilla y León",
  "02": "Castilla-La Mancha",
  "13": "Castilla-La Mancha",
  "16": "Castilla-La Mancha",
  "19": "Castilla-La Mancha",
  "45": "Castilla-La Mancha",
  "08": "Catalunya",
  "17": "Catalunya",
  "25": "Catalunya",
  "43": "Catalunya",
  "03": "Comunitat Valenciana",
  "12": "Comunitat Valenciana",
  "46": "Comunitat Valenciana",
  "06": "Extremadura",
  "10": "Extremadura",
  "15": "Galicia",
  "27": "Galicia",
  "32": "Galicia",
  "36": "Galicia",
  "28": "Madrid",
  "30": "Murcia",
  "31": "Navarra",
  "01": "País Vasco",
  "20": "País Vasco",
  "48": "País Vasco",
  "26": "La Rioja",
  "51": "Ceuta",
  "52": "Melilla",
};

function lastList(
  tallies: Array<Tally>,
  mark: (code: string) => BoardMark,
): BoardLastSeat | null {
  const [only] = tallies;
  const holder = only?.last_seat?.codigo;
  const challenger = only?.closest?.codigo;
  const needs = only?.closest?.votosFaltantes;
  if (
    tallies.length !== 1 ||
    holder == null ||
    challenger == null ||
    needs == null
  ) {
    return null;
  }
  return {
    holder: { ...mark(holder), name: null },
    challenger: { ...mark(challenger), name: null },
    needs,
    share: only?.closest?.porcentajeFaltante ?? null,
  };
}

function ranked(
  tallies: Array<Tally>,
  mark: (code: string) => BoardMark,
  seats: number,
) {
  const found = new Map<
    string,
    BoardMark & { name: string; votes: number; isElected: boolean }
  >();
  for (const tally of tallies) {
    for (const option of tally.options) {
      for (const candidate of option.candidates ?? []) {
        const entry = found.get(candidate.code) ?? {
          ...mark(option.code),
          name: candidate.name,
          votes: 0,
          isElected: candidate.elected === true,
        };
        entry.votes += candidate.votes;
        found.set(candidate.code, entry);
      }
    }
  }
  const rows = [...found.values()].sort(
    (a, b) => b.votes - a.votes || a.name.localeCompare(b.name, "es"),
  );
  if (!rows.some((row) => row.isElected) && (rows[0]?.votes ?? 0) > 0) {
    for (const row of rows.slice(0, seats)) {
      row.isElected = true;
    }
  }
  return rows;
}

function lastCandidate(
  rows: Array<BoardMark & { name: string; votes: number; isElected: boolean }>,
  seats: number,
  valid: number,
): BoardLastSeat | null {
  const winners = rows.filter((row) => row.isElected);
  const holder = winners.at(-1);
  const challenger = rows.find(
    (row) => !row.isElected && row.key !== holder?.key,
  );
  if (
    holder == null ||
    challenger == null ||
    winners.length !== seats ||
    holder.votes === 0
  ) {
    return null;
  }
  const needs = holder.votes - challenger.votes + 1;
  return {
    holder,
    challenger,
    needs,
    share: valid === 0 ? null : Math.round((needs * 10_000) / valid) / 100,
  };
}

function weighted(
  tallies: Array<Tally>,
  pick: (tally: Tally) => number | null,
) {
  let total = 0;
  let weight = 0;
  for (const tally of tallies) {
    const value = pick(tally);
    const size = tally.electorate ?? 0;
    if (value != null && size > 0) {
      total += value * size;
      weight += size;
    }
  }
  return weight === 0 ? null : Math.round((total / weight) * 100) / 100;
}

function sum(values: Array<number>) {
  let total = 0;
  for (const value of values) {
    total += value;
  }
  return total;
}

function tidy(name: string) {
  return name
    .toLocaleLowerCase("es")
    .replace(
      /(^|[\s\-/(])(\p{L})/gu,
      (_, lead: string, letter: string) =>
        `${lead}${letter.toLocaleUpperCase("es")}`,
    )
    .replace(/\b(De|Del|La|Las|Los|Y|El)\b/gu, (word) =>
      word.toLocaleLowerCase("es"),
    )
    .replace(/^(\p{Ll})/u, (letter) => letter.toLocaleUpperCase("es"));
}
