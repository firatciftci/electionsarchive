import type { ChamberSystem } from "@ea/engine";

export type BoardChamber = {
  key: string;
  name: string;
  system: ChamberSystem;
  by: "lists" | "candidates";
};

export type BoardElection = {
  path: string;
  polity: string;
  feed: string;
  date: string;
  closes: string;
  timeZone: string;
  publisher: string;
  url: string;
  map: string | null;
  chambers: Array<BoardChamber>;
};

const SENATE_ISLANDS: Record<string, number> = {
  "071": 3,
  "072": 1,
  "073": 1,
  "074": 1,
  "351": 3,
  "352": 1,
  "353": 1,
  "384": 3,
  "385": 1,
  "386": 1,
  "387": 1,
};

export const BOARDS: Array<BoardElection> = [
  {
    path: "es/2026-11-29-general",
    polity: "es",
    feed: "es.interior_live.2026-11-29",
    date: "2026-11-29",
    closes: "2026-11-29T20:00:00Z",
    timeZone: "Europe/Madrid",
    publisher: "Ministerio del Interior",
    url: "https://resultados.29neleccionesgenerales.es/",
    map: "es-provinces",
    chambers: [
      {
        key: "congreso",
        name: "Congreso de los Diputados",
        by: "lists",
        system: {
          seats: 350,
          rules: { formula: "dhondt", tieBreak: "votes" },
          single: { formula: "fptp", tieBreak: "votes" },
          threshold: { percent: 3, level: "list", scope: "contest" },
          base: "valid",
        },
      },
      {
        key: "senado",
        name: "Senado",
        by: "candidates",
        system: {
          seats: 209,
          rules: { formula: "limited", tieBreak: "votes" },
          magnitude: 4,
          magnitudes: { "51": 2, "52": 2, ...SENATE_ISLANDS },
        },
      },
    ],
  },
];

export const BOARD_POLITIES = new Set(BOARDS.map((board) => board.polity));

export function boardFor(path: string) {
  const trimmed = path.replace(/\/+$/u, "");
  for (const board of BOARDS) {
    if (trimmed === board.path || trimmed.startsWith(`${board.path}/`)) {
      const rest = trimmed.slice(board.path.length).replace(/^\//u, "");
      const chamber =
        board.chambers.find((entry) => entry.key === rest) ??
        (rest === "" ? board.chambers[0] : undefined);
      return chamber == null ? null : { board, chamber };
    }
  }
  return null;
}
