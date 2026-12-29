import type { Handle } from "@sveltejs/kit/hooks";
import { building } from "$app/env";
import { createHash } from "node:crypto";
import { promises as dns } from "node:dns";
import { BlockList, isIP } from "node:net";
import { networkInterfaces } from "node:os";
import { isTraining } from "#lib/server/crawlers.js";
import { redis } from "#lib/server/redis.js";
import { keyOwner } from "#lib/server/rpc/keyed.js";
import { VISITOR, visitor } from "#lib/server/visitor.js";

type Operator = {
  name: string;
  agent: RegExp;
  lists?: Array<string>;
  hosts?: Array<string>;
  isFetcher?: true;
  isSearch?: true;
};

type Client = { tokens: number; seconds: number; at: number; running: number };

const GOOGLE = "https://developers.google.com/static/search/apis/ipranges/";

const OPERATORS: Array<Operator> = [
  {
    name: "google",
    agent:
      /Googlebot|Google-InspectionTool|GoogleOther|Storebot-Google|AdsBot-Google|Mediapartners-Google|APIs-Google|FeedFetcher-Google|Google-Site-Verification|Google-Read-Aloud/iu,
    lists: [
      `${GOOGLE}googlebot.json`,
      `${GOOGLE}special-crawlers.json`,
      `${GOOGLE}user-triggered-fetchers.json`,
      `${GOOGLE}user-triggered-fetchers-google.json`,
    ],
    hosts: [".googlebot.com", ".google.com", ".googleusercontent.com"],
    isSearch: true,
  },
  {
    name: "bing",
    agent: /bingbot|BingPreview|adidxbot|MicrosoftPreview/iu,
    lists: ["https://www.bing.com/toolbox/bingbot.json"],
    hosts: [".search.msn.com"],
    isSearch: true,
  },
  {
    name: "apple",
    agent: /Applebot/iu,
    lists: ["https://search.developer.apple.com/applebot.json"],
    hosts: [".applebot.apple.com"],
  },
  {
    name: "duckduckgo",
    agent: /DuckDuckBot|DuckAssistBot/iu,
    lists: ["https://duckduckgo.com/duckduckbot.json"],
  },
  {
    name: "yandex",
    agent: /YandexBot|YandexImages|YandexMobileBot|YandexRenderResourcesBot/iu,
    hosts: [".yandex.ru", ".yandex.net", ".yandex.com"],
  },
  { name: "baidu", agent: /Baiduspider/iu, hosts: [".baidu.com", ".baidu.jp"] },
  {
    name: "parallel",
    agent: /ShapBot/iu,
    lists: ["https://docs.parallel.ai/resources/shapbot.json"],
  },
  {
    name: "openai-search",
    agent: /OAI-SearchBot/iu,
    lists: ["https://openai.com/searchbot.json"],
  },
  {
    name: "openai-user",
    agent: /ChatGPT-User/iu,
    lists: ["https://openai.com/chatgpt-user.json"],
    isFetcher: true,
  },
  {
    name: "perplexity",
    agent: /PerplexityBot/iu,
    lists: ["https://www.perplexity.com/perplexitybot.json"],
  },
  {
    name: "perplexity-user",
    agent: /Perplexity-User/iu,
    lists: ["https://www.perplexity.com/perplexity-user.json"],
    isFetcher: true,
  },
];

const PREVIEW =
  /facebookexternalhit|Twitterbot|Slackbot|LinkedInBot|Discordbot|TelegramBot|redditbot|Pinterestbot|SkypeUriPreview|Embedly|Iframely|HatchFeed|meta-webindexer|Slack-ImgProxy/iu;

const REFUSED = /Epochal-Search/iu;

const BOT =
  /(?:^|[\s;(+,])[\w.-]*?(?:bot|spider|crawler|slurp|scrapy|archiver)(?=[\s/;)+,_-]|$)|HeadlessChrome|PhantomJS|Puppeteer|Playwright|Selenium/iu;

const SPARED = /\bCubot\b/u;

const SCRIPT =
  /^(?:python-requests|python-urllib|python-httpx|aiohttp|httpx|Go-http-client|curl|Wget|okhttp|Java\/|Apache-HttpClient|node-fetch|axios|undici|node|libwww-perl|Ruby|PHP|Dart|reqwest|colly|Faraday)/iu;

const FREE =
  /^\/(?:_app\/immutable\/|robots\.txt$|llms\.txt$|sitemap|favicon|\.well-known\/)/u;

const MACHINE = /^\/(?:api\/|mcp(?:\/|$)|rpc\/)|\.(?:md|json)$/u;

const DECLARED = /(?:^|[\s(;])\+?https?:\/\//u;

const BROWSER =
  /\b(Chrome|Firefox)\/(\d+)|\bVersion\/(\d+)(?:\.\d+)* (?:Mobile\/\S+ )?Safari\//u;

const RECYCLED = /"Not_A Brand";v="24"/u;

const RECYCLED_UNTIL = 133;

const FETCHING = { Chrome: 80, Firefox: 90, Safari: 17 } as const;

const PRIVATE = new BlockList();
PRIVATE.addSubnet("127.0.0.0", 8, "ipv4");
PRIVATE.addSubnet("10.0.0.0", 8, "ipv4");
PRIVATE.addSubnet("172.16.0.0", 12, "ipv4");
PRIVATE.addSubnet("192.168.0.0", 16, "ipv4");
PRIVATE.addSubnet("100.64.0.0", 10, "ipv4");
PRIVATE.addAddress("::1", "ipv6");
PRIVATE.addSubnet("fc00::", 7, "ipv6");
for (const { address, family } of Object.values(networkInterfaces()).flatMap(
  (entries) => entries ?? [],
)) {
  PRIVATE.addAddress(address, family === "IPv4" ? "ipv4" : "ipv6");
}

const CRAWLERS = 6;
const EACH = 2;
const FETCHERS = 6;
const PREVIEWS = 3;
const SHED = 24;
const CROWDED = 36;
const CEILING = 44;
const BURST = 240;
const RATE = 4;
const BUDGET = 300;
const EARNED = 2;
const CONCURRENT = 16;
const KEYED = 4;
const CHARGED = 30;
const LONGEST = 120_000;
const REMEMBERED = 6 * 3_600_000;
const REMEMBER_LIMIT = 50_000;
const REFRESH = 12 * 3_600_000;
const STORED = "guard:lists:v1";
const VERIFIED = 300_000;
const REPORTED = 600_000;
const REPORT_LIMIT = 5000;
const REPORT_LINES = 25;

const FORBIDDEN =
  "This site admits only verified search crawlers. Scripts and agents can read any page as Markdown or JSON by adding .md or .json to its URL.";
const BUSY = "The site is busy. Try again in a minute.";
const LIMITED =
  "Too many requests from your address. Wait a moment and try again.";
const FORGED =
  "Your browser sent a visitor cookie this site did not issue, so we removed it. Reload the page to continue.";

const pools = new Map<string, number>();
const clients = new Map<string, Client>();
const verdicts = new Map<string, { isGenuine: boolean; at: number }>();
const ranges = new Map<string, BlockList>();
const keys = new Map<string, { id: string | null; at: number }>();
let crawling = 0;
let inFlight = 0;

function prefixes(body: unknown) {
  const found: Array<string> = [];
  if (typeof body !== "object" || body == null || !("prefixes" in body)) {
    return found;
  }
  const list: unknown = body.prefixes;
  if (!Array.isArray(list)) {
    return found;
  }
  const items: Array<unknown> = list;
  for (const entry of items) {
    if (typeof entry !== "object" || entry == null) {
      continue;
    }
    const fields = new Map<string, unknown>(Object.entries(entry));
    const prefix = fields.get("ipv4Prefix") ?? fields.get("ipv6Prefix");
    if (typeof prefix === "string") {
      found.push(prefix);
    }
  }
  return found;
}

function build(lists: Record<string, Array<string>>) {
  for (const operator of OPERATORS) {
    const block = new BlockList();
    let count = 0;
    for (const url of operator.lists ?? []) {
      for (const prefix of lists[url] ?? []) {
        const [address, bits] = prefix.split("/", 2);
        const family = address == null ? 0 : isIP(address);
        const size = Number(bits);
        if (address != null && family !== 0 && Number.isSafeInteger(size)) {
          block.addSubnet(address, size, family === 4 ? "ipv4" : "ipv6");
          count++;
        }
      }
    }
    if (count > 0) {
      ranges.set(operator.name, block);
    }
  }
  verdicts.clear();
}

async function load() {
  const lists: Record<string, Array<string>> = {};
  try {
    const stored = await redis().get(STORED);
    const parsed: unknown = stored == null ? null : JSON.parse(stored);
    if (typeof parsed === "object" && parsed != null) {
      for (const [url, value] of Object.entries<unknown>({ ...parsed })) {
        if (Array.isArray(value)) {
          lists[url] = value.filter((item) => typeof item === "string");
        }
      }
    }
  } catch {}
  await Promise.all(
    OPERATORS.flatMap((operator) => operator.lists ?? []).map(async (url) => {
      try {
        const response = await fetch(url, {
          signal: AbortSignal.timeout(15_000),
        });
        if (response.ok) {
          const found = prefixes(await response.json());
          if (found.length > 0) {
            lists[url] = found;
          }
        }
      } catch {}
    }),
  );
  build(lists);
  try {
    await redis().set(STORED, JSON.stringify(lists));
  } catch {}
}

function sweep() {
  const now = Date.now();
  for (const [key, client] of clients) {
    if (client.running === 0 && now - client.at > 600_000) {
      clients.delete(key);
    }
  }
}

const reports = new Map<string, { count: number; path: string }>();

function suspect(request: Request, agent: string, pathname: string) {
  if (REFUSED.test(agent)) {
    return "named";
  }
  if (isTraining(agent)) {
    return null;
  }
  if (DECLARED.test(agent)) {
    return "declared";
  }
  if (
    (request.headers.get("sec-ch-ua") ?? "").includes('"Not_A Brand";v="24"') &&
    Number(/\bChrome\/(\d+)/u.exec(agent)?.[1]) > RECYCLED_UNTIL
  ) {
    return "spoofed";
  }
  if (
    MACHINE.test(pathname) ||
    request.headers.has("sec-fetch-mode") ||
    request.headers.has("if-none-match") ||
    request.headers.has("if-modified-since")
  ) {
    return null;
  }
  const match = BROWSER.exec(agent);
  if (match == null) {
    return null;
  }
  const engine =
    match[1] === "Firefox" ? "Firefox" : match[1] == null ? "Safari" : "Chrome";
  return Number(match[2] ?? match[3]) >= FETCHING[engine] ? "headerless" : null;
}

function report(
  rule: string,
  agent: string,
  address: string,
  family: 4 | 6,
  pathname: string,
) {
  const network =
    family === 4
      ? `${address.split(".", 2).join(".")}.0.0/16`
      : `${bucket(address, 6).split(":", 2).join(":")}::/32`;
  const key = `${rule}\t${network}\t${agent.slice(0, 160)}`;
  const known = reports.get(key);
  if (known != null) {
    known.count++;
  } else if (reports.size < REPORT_LIMIT) {
    reports.set(key, { count: 1, path: pathname.slice(0, 120) });
  }
}

function flush() {
  if (reports.size === 0) {
    return;
  }
  const ranked = [...reports].toSorted((a, b) => b[1].count - a[1].count);
  let total = 0;
  for (const [, entry] of ranked) {
    total += entry.count;
  }
  console.warn(
    `guard flagged: ${total} requests in ${reports.size} groups in the last ${REPORTED / 60_000} minutes; named, headerless, spoofed, and forged were refused, declared is report-only`,
  );
  for (const [key, entry] of ranked.slice(0, REPORT_LINES)) {
    const [rule, network, agent] = key.split("\t", 3);
    console.warn(
      `guard flagged: ${rule} ${entry.count} from ${network} path ${entry.path} agent ${agent}`,
    );
  }
  reports.clear();
}

if (!building) {
  void load();
  setInterval(() => void load(), REFRESH).unref();
  setInterval(sweep, 60_000).unref();
  setInterval(flush, REPORTED).unref();
}

async function resolves(address: string, hosts: Array<string>) {
  try {
    const names = await Promise.race([
      dns.reverse(address),
      new Promise<Array<string>>((_, reject) =>
        setTimeout(() => reject(new Error("timeout")), 2000),
      ),
    ]);
    for (const name of names) {
      const host = name.toLowerCase().replace(/\.$/u, "");
      if (hosts.every((suffix) => !host.endsWith(suffix))) {
        continue;
      }
      const forward =
        isIP(address) === 6
          ? await dns.resolve6(host)
          : await dns.resolve4(host);
      if (forward.includes(address)) {
        return true;
      }
    }
  } catch {}
  return false;
}

async function genuine(operator: Operator, address: string, family: 4 | 6) {
  const key = `${operator.name}|${address}`;
  const known = verdicts.get(key);
  if (known != null && Date.now() - known.at < REMEMBERED) {
    return known.isGenuine;
  }
  let isGenuine =
    ranges.get(operator.name)?.check(address, `ipv${family}`) === true;
  if (!isGenuine && operator.hosts != null) {
    isGenuine = await resolves(address, operator.hosts);
  }
  if (verdicts.size >= REMEMBER_LIMIT) {
    verdicts.clear();
  }
  verdicts.set(key, { isGenuine, at: Date.now() });
  return isGenuine;
}

export function isCrawler(agent: string | null) {
  return (
    agent != null && OPERATORS.some((operator) => operator.agent.test(agent))
  );
}

export function bucket(address: string, family: 4 | 6) {
  if (family === 4) {
    return address;
  }
  const [head = "", tail] = address.split("::", 2);
  const groups = head.split(":");
  const width = tail == null ? groups.length : 4;
  while (groups.length < width) {
    groups.push("0");
  }
  return groups.slice(0, 4).join(":");
}

function refuse(status: 403 | 429 | 503, wait = 60, scale = 1) {
  return new Response(
    status === 403 ? FORBIDDEN : status === 429 ? LIMITED : BUSY,
    {
      status,
      headers: {
        "cache-control": "no-store",
        "content-type": "text/plain; charset=utf-8",
        ...(status !== 403 && { "retry-after": String(wait) }),
        ...(status === 429 && {
          "ratelimit-policy": `"requests";q=${BURST * scale};w=${BURST / RATE}, "time";q=${BUDGET * scale};w=${BUDGET / EARNED}`,
          ratelimit: `"requests";r=0;t=${wait}`,
        }),
      },
    },
  );
}

function unsign() {
  return new Response(FORGED, {
    status: 403,
    headers: {
      "cache-control": "no-store",
      "content-type": "text/plain; charset=utf-8",
      "set-cookie": `${VISITOR}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax`,
    },
  });
}

function isNavigation(request: Request, url: URL) {
  return (
    request.method === "GET" &&
    !MACHINE.test(url.pathname) &&
    !url.searchParams.has("embed") &&
    !/markdown|json/u.test(request.headers.get("accept") ?? "") &&
    (request.headers.get("sec-fetch-mode") ?? "navigate") === "navigate"
  );
}

function track(response: Response, done: () => void) {
  const body = response.body;
  if (body == null) {
    done();
    return response;
  }
  const reader = body.getReader();
  const stream = new ReadableStream<Uint8Array>({
    async pull(controller) {
      try {
        const { done: isDone, value } = await reader.read();
        if (isDone) {
          done();
          controller.close();
        } else {
          controller.enqueue(value);
        }
      } catch (error) {
        done();
        controller.error(error);
      }
    },
    async cancel(reason) {
      done();
      await reader.cancel(reason);
    },
  });
  return new Response(stream, {
    status: response.status,
    statusText: response.statusText,
    headers: response.headers,
  });
}

function crawl(pool: string, limit: number, isShared = true, ceiling = SHED) {
  const mine = pools.get(pool) ?? 0;
  if (
    mine >= limit ||
    (isShared && crawling >= CRAWLERS) ||
    inFlight >= ceiling
  ) {
    return null;
  }
  pools.set(pool, mine + 1);
  const counted = isShared ? 1 : 0;
  crawling += counted;
  return () => {
    crawling -= counted;
    const left = (pools.get(pool) ?? 1) - 1;
    if (left > 0) {
      pools.set(pool, left);
    } else {
      pools.delete(pool);
    }
  };
}

function limit(key: string, scale: number) {
  const now = Date.now();
  const client = clients.get(key) ?? {
    tokens: BURST * scale,
    seconds: BUDGET * scale,
    at: now,
    running: 0,
  };
  const elapsed = (now - client.at) / 1000;
  client.tokens = Math.min(
    BURST * scale,
    client.tokens + elapsed * RATE * scale,
  );
  client.seconds = Math.min(
    BUDGET * scale,
    client.seconds + elapsed * EARNED * scale,
  );
  client.at = now;
  clients.set(key, client);
  if (client.running >= CONCURRENT * Math.min(scale, 2)) {
    return 1;
  }
  if (client.tokens < 1) {
    return Math.ceil((1 - client.tokens) / (RATE * scale));
  }
  if (client.seconds <= 0) {
    return Math.ceil(-client.seconds / (EARNED * scale)) + 1;
  }
  client.tokens -= 1;
  client.running++;
  const started = performance.now();
  return () => {
    client.running--;
    client.seconds -= Math.min(CHARGED, (performance.now() - started) / 1000);
  };
}

async function keyed(headers: Headers) {
  const key =
    headers.get("x-api-key") ??
    /^Bearer\s+(ea_\S+)$/iu.exec(headers.get("authorization") ?? "")?.[1];
  if (key == null || key === "") {
    return null;
  }
  const now = Date.now();
  const hash = createHash("sha256").update(key).digest("hex");
  const known = keys.get(hash);
  if (known != null && now - known.at < VERIFIED) {
    return known.id;
  }
  let id: string | null = null;
  try {
    id = (await keyOwner(headers))?.keyId ?? null;
  } catch {}
  if (keys.size >= REMEMBER_LIMIT) {
    keys.clear();
  }
  keys.set(hash, { id, at: now });
  return id;
}

async function admit(request: Request, url: URL) {
  const { pathname } = url;
  const address = request.headers
    .get("x-forwarded-for")
    ?.split(",", 1)[0]
    ?.trim();
  const family = address == null ? 0 : isIP(address);
  if (
    address == null ||
    family === 0 ||
    FREE.test(pathname) ||
    PRIVATE.check(address, family === 4 ? "ipv4" : "ipv6")
  ) {
    return { status: 200, release: null } as const;
  }
  const version = family === 4 ? 4 : 6;
  const agent = request.headers.get("user-agent")?.trim() ?? "";
  const operator = OPERATORS.find((entry) => entry.agent.test(agent));
  if (operator != null) {
    if (!(await genuine(operator, address, version))) {
      return { status: 403 } as const;
    }
    const release =
      operator.isFetcher === true
        ? crawl(operator.name, FETCHERS, false, CROWDED)
        : crawl(
            operator.name,
            EACH,
            true,
            operator.isSearch === true ? CROWDED : SHED,
          );
    return release == null
      ? ({ status: 503 } as const)
      : ({ status: 200, release } as const);
  }
  const preview = PREVIEW.exec(agent)?.[0];
  if (preview != null) {
    const release = crawl(preview.toLowerCase(), PREVIEWS);
    return release == null
      ? ({ status: 503 } as const)
      : ({ status: 200, release } as const);
  }
  const accept = request.headers.get("accept") ?? "";
  if (
    agent === "" ||
    (BOT.test(agent) && !SPARED.test(agent) && !isTraining(agent)) ||
    (SCRIPT.test(agent) &&
      !MACHINE.test(pathname) &&
      !/markdown|json/u.test(accept))
  ) {
    return { status: 403 } as const;
  }
  const rule = suspect(request, agent, pathname);
  if (rule != null) {
    report(rule, agent, address, version, pathname);
    if (rule !== "declared") {
      return { status: 403 } as const;
    }
  }
  const visit = visitor(request.headers.get("cookie"));
  if (visit.status === "forged" && isNavigation(request, url)) {
    report("forged", agent, address, version, pathname);
    return { status: 403, isForged: true } as const;
  }
  const key = await keyed(request.headers);
  const scale = key == null ? 1 : KEYED;
  const name =
    key != null
      ? `key:${key}`
      : visit.status === "valid"
        ? `v:${visit.id}`
        : bucket(address, version);
  if (
    key == null &&
    !(request.method === "POST" && pathname === "/visitor") &&
    inFlight >= (visit.status === "valid" ? CEILING : CROWDED) &&
    !clients.has(name)
  ) {
    return { status: 503 } as const;
  }
  const outcome = limit(name, scale);
  return typeof outcome === "number"
    ? ({ status: 429, wait: outcome, scale } as const)
    : ({ status: 200, release: outcome } as const);
}

export const guardHandle: Handle = async ({ event, resolve }) => {
  const verdict = await admit(event.request, event.url);
  if ("isForged" in verdict) {
    return unsign();
  }
  if (verdict.status === 403 || verdict.status === 503) {
    return refuse(verdict.status);
  }
  if (verdict.status === 429) {
    return refuse(429, verdict.wait, verdict.scale);
  }
  if (FREE.test(event.url.pathname)) {
    return resolve(event);
  }
  inFlight++;
  let isDone = false;
  const done = () => {
    if (isDone) {
      return;
    }
    isDone = true;
    clearTimeout(timer);
    inFlight--;
    verdict.release?.();
  };
  const timer = setTimeout(done, LONGEST);
  try {
    return track(await resolve(event), done);
  } catch (error) {
    done();
    throw error;
  }
};
