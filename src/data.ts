export type Trail = Array<[path: string, name: string]>;
export type ElectionRow = [
  path: string,
  name: string,
  date: string,
  contests: string,
  kind?: string,
];
export type PlaceRow = [
  path: string,
  name: string,
  kind: string,
  elections: string,
];
export type ContestRow = [
  path: string,
  name: string,
  kind: string,
  leader: string | null,
  party: string | null,
  color: string | null,
  share: string | null,
  votes: string | null,
  won: string | null,
];
export type OptionRow = [
  name: string | null,
  party: string | null,
  color: string | null,
  votes: string | null,
  seats: string | null,
  won: string | null,
  child: string | null,
  incumbent: string | null,
  kind: string,
];

export type Past = [
  path: string,
  name: string,
  date: string,
  color: string | null,
  lead: string,
];
export type Layer = {
  s: string;
  g: string | null;
  r: Array<
    [
      area: string,
      color: string | null,
      leader: string,
      party: string | null,
      share: string | null,
      won: string | null,
      path: string,
    ]
  >;
};

export type Polity = {
  t: "p";
  n: string;
  k: string;
  i: string | null;
  up: Trail | null;
  h?: Array<Past> | null;
  s: Array<PlaceRow> | null;
  sn: number | null;
  e: Array<ElectionRow> | null;
  en: number | null;
};
export type Race = {
  name: string;
  path: string | null;
  count: number | null;
  size: number | null;
  options: Array<{
    l: string;
    s: string | null;
    c: string | null;
    v: number | null;
    p: number | null;
    n: number | null;
  }> | null;
};
export type Turnout = { registered: number | null; voters: number | null };
export type Election = {
  t: "e";
  n: string;
  k: string;
  d: string;
  d2: string | null;
  q: string;
  up: Trail | null;
  r: Array<Race> | null;
  v: Turnout | null;
  m?: number | null;
  c: Array<ContestRow> | null;
  cn: number | null;
  s: Array<ElectionRow> | null;
  sn: number | null;
};
export type Level = {
  s: string;
  n: number;
  z: number;
  f: boolean;
  p: Array<number | null>;
};
export type Contest = {
  t: "c";
  n: string;
  k: string;
  g: number | null;
  w: number | null;
  d: string;
  q: string;
  up: Trail | null;
  st: string | null;
  rk: string | null;
  m: number | null;
  b: string | null;
  bt: string | null;
  bu: string | null;
  o: Array<OptionRow> | null;
  a: Record<string, number> | null;
  l: Array<Level> | null;
};
export type Page = Polity | Election | Contest;
export type Chunk = {
  n: Array<string | null>;
  a: Array<number | null>;
  p: Array<number | null>;
  v: Record<string, string>;
};
export type Shapes = {
  w: number;
  h: number;
  k: Array<number>;
  p: Array<string>;
};
export type Country = {
  path: string;
  name: string;
  k: number | null;
  elections: number;
  contests: number;
  from: number;
  to: number;
};
export type Home = {
  countries: Array<Country>;
  schemes: Record<string, string>;
  maps: Record<string, Array<string>>;
  credits?: Record<string, Array<string>>;
};

const BASE =
  import.meta.env?.VITE_DATA ?? "https://data.electionsarchive.com/v1";
const kept = new Map<string, Promise<string>>();

export async function load(path: string): Promise<string> {
  const held = kept.get(path);
  if (held != null) {
    return held;
  }
  const text = (async () => {
    const response = await fetch(`${BASE}/${path}.gz`);
    if (!response.ok || response.body == null) {
      throw new Error(`Could not load ${path}`);
    }
    return new Response(
      response.body.pipeThrough(new DecompressionStream("gzip")),
    ).text();
  })();
  kept.set(path, text);
  text.catch(() => kept.delete(path));
  if (kept.size > 60) {
    for (const key of kept.keys()) {
      if (!key.endsWith("index") && key !== "home") {
        kept.delete(key);
        break;
      }
    }
  }
  return text;
}

async function locate(set: string, key: string) {
  const firsts = (await load(`${set}/index`)).split("\n");
  let low = 0;
  let high = firsts.length - 1;
  while (low < high) {
    const middle = (low + high + 1) >> 1;
    if ((firsts[middle] ?? "") <= key) {
      low = middle;
    } else {
      high = middle - 1;
    }
  }
  return { at: low, firsts };
}

export async function find<T>(set: string, key: string): Promise<T | null> {
  const { at } = await locate(set, key);
  const text = `\n${await load(`${set}/${at}`)}`;
  const start = text.indexOf(`\n${key}\t`);
  if (start === -1) {
    return null;
  }
  const from = start + key.length + 2;
  const end = text.indexOf("\n", from);
  return JSON.parse(text.slice(from, end === -1 ? undefined : end)) as T;
}

export async function scan<T>(
  set: string,
  prefix: string,
  limit: number,
): Promise<Array<T>> {
  const { at, firsts } = await locate(set, prefix);
  const out: Array<T> = [];
  for (
    let i = at;
    i < Math.min(firsts.length, at + 4) && out.length < limit;
    i++
  ) {
    if (i > at && !(firsts[i] ?? "").startsWith(prefix)) {
      break;
    }
    for (const line of (await load(`${set}/${i}`)).split("\n")) {
      if (line.startsWith(prefix)) {
        out.push(JSON.parse(line.slice(line.indexOf("\t") + 1)) as T);
        if (out.length >= limit) {
          break;
        }
      }
    }
  }
  return out;
}

export const home = async () => JSON.parse(await load("home")) as Home;
export const page = async (path: string) => find<Page>("pages", path);

export async function rest<T>(
  path: string,
  tag: "s" | "e" | "c",
  total: number,
  size = 1500,
): Promise<Array<T>> {
  const parts = await Promise.all(
    Array.from({ length: Math.ceil(total / size) - 1 }, async (_, i) =>
      find<Array<T>>("pages", `${path}\u0002${tag}${i + 1}`),
    ),
  );
  return parts.flatMap((part) => part ?? []);
}

export function unpack(
  text: string | undefined,
  length: number,
): Array<number | null> {
  const out = Array.from<number | null>({ length }).fill(null);
  let at = 0;
  for (const token of text?.split(",") ?? []) {
    const cut = token.indexOf("_");
    if (cut !== -1) {
      at += Number(token.slice(0, cut));
    }
    out[at++] = Number(token.slice(cut + 1));
  }
  return out;
}

export type Row = {
  name: string;
  area: number | null;
  parent: number | null;
  votes: Array<number>;
  total: number;
  lead: number;
  margin: number;
  facts: Record<string, number>;
};

export async function rows(
  path: string,
  level: number,
  chunks: Array<number>,
  options: number,
  counted: (option: number) => boolean,
): Promise<Array<Row>> {
  const loaded = await Promise.all(
    chunks.map(async (chunk) =>
      find<Chunk>("units", `${path}\u0001${level}.${chunk}`),
    ),
  );
  return loaded.flatMap((chunk) => {
    if (chunk == null) {
      return [];
    }
    const columns = Array.from({ length: options }, (_, i) =>
      unpack(chunk.v[i], chunk.n.length),
    );
    const facts = [2, 3, 4, 5, 6]
      .filter((fact) => chunk.v[-fact] != null)
      .map((fact) => [fact, unpack(chunk.v[-fact], chunk.n.length)] as const);
    return chunk.n.map((name, i) => {
      const votes = columns.map((column) => column[i] ?? 0);
      let total = 0;
      let lead = -1;
      let first = 0;
      let second = 0;
      for (const [option, value] of votes.entries()) {
        if (!counted(option)) {
          continue;
        }
        total += value;
        if (value > first) {
          second = first;
          first = value;
          lead = option;
        } else if (value > second) {
          second = value;
        }
      }
      return {
        name: name ?? "Unnamed",
        area: chunk.a[i] ?? null,
        parent: chunk.p[i] ?? null,
        votes,
        total,
        lead: first === second ? -1 : lead,
        margin: total > 0 ? (first - second) / total : 0,
        facts: Object.fromEntries(
          facts.map(([fact, values]) => [fact, values[i] ?? 0]),
        ),
      };
    });
  });
}

export async function shapes(
  maps: Record<string, Array<string>>,
  scheme: string,
  date: string,
): Promise<Shapes | null> {
  const days = maps[scheme];
  if (days == null) {
    return null;
  }
  const day = days.findLast((held) => held <= date) ?? days[0];
  return JSON.parse(await load(`maps/${scheme}-${day}`)) as Shapes;
}

export function crop(map: Shapes, has: (area: number) => boolean): Shapes {
  const held = map.k.flatMap((key, i) => (has(key) ? [i] : []));
  if (held.length > map.k.length * 0.6) {
    return map;
  }
  return {
    ...map,
    k: held.map((i) => map.k[i] ?? 0),
    p: held.map((i) => map.p[i] ?? ""),
  };
}

type Box = [left: number, top: number, right: number, bottom: number];

function extent(path: string): Box {
  const box: Box = [Infinity, Infinity, -Infinity, -Infinity];
  for (const ring of path.split("M").slice(1)) {
    const [head = "", tail = ""] = ring.split("l");
    let [x = 0, y = 0] = head.split(" ").map(Number);
    const steps = tail.match(/-?\d+/gu) ?? [];
    for (let i = -2; i < steps.length; i += 2) {
      x += i < 0 ? 0 : Number(steps[i]);
      y += i < 0 ? 0 : Number(steps[i + 1]);
      box[0] = Math.min(box[0], x);
      box[1] = Math.min(box[1], y);
      box[2] = Math.max(box[2], x);
      box[3] = Math.max(box[3], y);
    }
  }
  return box;
}

export type View = [left: number, top: number, width: number, height: number];

export function frame(map: Shapes): { near: View; full: View; far: number } {
  const all = map.p.map(extent).filter((box) => box[2] > -Infinity);
  const around = (boxes: Array<Box>): View => {
    let [left, top, right, bottom] = [Infinity, Infinity, 0, 0];
    for (const box of boxes) {
      [left, top, right, bottom] = [
        Math.min(left, box[0]),
        Math.min(top, box[1]),
        Math.max(right, box[2]),
        Math.max(bottom, Math.min(map.h, box[3])),
      ];
    }
    const pad = Math.max(right - left, bottom - top) * 0.025;
    return [
      left - pad,
      top - pad,
      right - left + pad * 2,
      bottom - top + pad * 2,
    ];
  };
  const full = around(all);
  let kept = all;
  for (const [low, high, size] of [
    [0, 2, full[2]],
    [1, 3, full[3]],
    [0, 2, full[2]],
  ] as const) {
    const groups: Array<Array<Box>> = [];
    let end = -Infinity;
    for (const box of kept.toSorted((a, b) => a[low] - b[low])) {
      if (box[low] - end > size * 0.08) {
        groups.push([]);
      }
      groups.at(-1)?.push(box);
      end = Math.max(end, box[high]);
    }
    const main = groups.toSorted((a, b) => b.length - a.length)[0] ?? kept;
    if (main.length >= kept.length * 0.8) {
      kept = main;
    }
  }
  return { near: around(kept), full, far: all.length - kept.length };
}

export const fold = (text: string) =>
  text
    .toLowerCase()
    .replaceAll("ı", "i")
    .replaceAll("ß", "ss")
    .replaceAll("ø", "o")
    .normalize("NFD")
    .replaceAll(/\p{M}/gu, "")
    .replaceAll(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
