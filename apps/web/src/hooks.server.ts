import type { RequestEvent } from "@sveltejs/kit";
import type { Handle, ServerInit } from "@sveltejs/kit/hooks";
import { building, dev, version } from "$app/env";
import { READ_ONLY } from "$app/env/public";
import { sequence } from "@sveltejs/kit/hooks";
import { svelteKitHandler } from "better-auth/svelte-kit";
import { handle as islands } from "svelte-islands/server";
import { preloads } from "virtual:view-preloads";
import {
  cookieName,
  defineCustomServerStrategy,
  extractLocaleFromRequest,
  isLocale,
} from "#lib/paraglide/runtime.js";
import { paraglideMiddleware } from "#lib/paraglide/server.js";
import { auth } from "#lib/server/auth.js";
import { refreshing, stash, unstash } from "#lib/server/cache.js";
import { isTraining } from "#lib/server/crawlers.js";
import { LOCALE, mark, skewed } from "#lib/server/edge.js";
import { guardHandle } from "#lib/server/guard.js";
import { timing } from "#lib/server/pages.js";
import { READ_ONLY_MESSAGE } from "#lib/server/rpc/router.js";
import { shareHandle } from "#lib/server/share.js";
import { twin } from "#lib/server/twin.js";

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

const CHOSEN = new RegExp(String.raw`(?:^|;\s*)${cookieName}=`, "u");

function edgeLocale(request: Request | undefined) {
  const edge = request?.headers.get(LOCALE);
  return edge != null &&
    isLocale(edge) &&
    !CHOSEN.test(request?.headers.get("cookie") ?? "")
    ? edge
    : undefined;
}

defineCustomServerStrategy("custom-edge", { getLocale: edgeLocale });

const REFRESH = "x-ea-refresh";

const LOOPBACK = new Set(["127.0.0.1", "::1", "::ffff:127.0.0.1"]);

const WRITABLE =
  /^\/(?:api\/auth|rpc|api\/v1|mcp|sign-in|sign-up|sign-out|forgot-password|reset-password|verify-email|settings\/account|settings\/keys|visitor)(?:\/|$)/u;

const FORM_TYPES = new Set([
  "application/x-www-form-urlencoded",
  "multipart/form-data",
  "text/plain",
  "application/x-sveltekit-formdata",
]);

function preloaded(html: string, view: App.Locals["view"]) {
  const files = view == null ? undefined : preloads[view];
  if (files == null || !html.includes("</head>")) {
    return html;
  }
  const links = files
    .filter((file) => !html.includes(file.slice(1)))
    .map(
      (file) => `<link fetchpriority="low" href="${file}" rel="modulepreload">`,
    )
    .join("");
  return html.replace("</head>", () => `${links}</head>`);
}

const PRELOADED =
  /\/sofia-sans-semi-condensed-latin-wght-normal\.[\w-]+\.woff2$/u;

const SHUT =
  /^\/api\/auth\/(?:api-key|admin|update-user|change-email|delete-user)(?:\/|$)/u;

const csrfHandle: Handle = async ({ event, resolve }) => {
  const { request, url } = event;
  const type = request.headers
    .get("content-type")
    ?.split(";", 1)[0]
    ?.trim()
    .toLowerCase();
  if (
    !dev &&
    !SAFE.has(request.method) &&
    (type == null || FORM_TYPES.has(type)) &&
    request.headers.get("origin") !== url.origin
  ) {
    return new Response(
      `Cross-site ${request.method} form submissions are forbidden`,
      { status: 403 },
    );
  }
  return resolve(event);
};

const readOnlyHandle: Handle = async ({ event, resolve }) => {
  const { pathname } = event.url;
  if (
    READ_ONLY &&
    !SAFE.has(event.request.method) &&
    (!WRITABLE.test(pathname) || SHUT.test(pathname))
  ) {
    return Response.json({ message: READ_ONLY_MESSAGE }, { status: 403 });
  }
  return resolve(event);
};

const paraglideHandle: Handle = async ({ event, resolve }) =>
  paraglideMiddleware(
    event.request,
    async ({ request: localizedRequest, locale }) =>
      resolve(
        { ...event, request: localizedRequest },
        {
          transformPageChunk: ({ html }) =>
            preloaded(
              html.replace("%lang%", () => locale),
              event.locals.view,
            ),
          preload: ({ type, path }) =>
            type === "js" ||
            type === "css" ||
            (type === "font" && PRELOADED.test(path)),
        },
      ),
  );

const authHandle: Handle = async ({ event, resolve }) => {
  const session = await auth.api.getSession({ headers: event.request.headers });

  if (session !== null) {
    event.locals.user = session.user;
    event.locals.session = session.session;
  }

  return svelteKitHandler({ event, resolve, auth, building });
};

const twinHandle: Handle = async ({ event, resolve }) => {
  const isReader = isTraining(event.request.headers.get("user-agent"));
  const twinned = await twin(event, isReader);
  const isFallback =
    isReader &&
    twinned?.status === 404 &&
    !/\.(?:md|json)$/u.test(event.url.pathname);
  const response =
    twinned == null || isFallback ? await resolve(event) : twinned;
  if (response.headers.get("content-type")?.startsWith("text/html") === true) {
    response.headers.append("vary", "Accept");
  }
  if (isFallback) {
    response.headers.append("vary", "User-Agent");
    response.headers.set("cache-control", "private, no-cache");
  }
  return response;
};

const islandsHandle = islands({
  vary: ({ request }) =>
    edgeLocale(request) ?? extractLocaleFromRequest(request),
  store: {
    get: async (key) => unstash(`islands:${key}`),
    set: async (key, text) => stash(`islands:${key}`, text),
  },
  prepare: ({ url, headers }, event) => {
    url.searchParams.set("build", version);
    const locale = event.request.headers.get(LOCALE);
    if (locale != null) {
      headers.set(LOCALE, locale);
    }
  },
});

const edgeHandle: Handle = async ({ event, resolve }) =>
  skewed(event) ?? mark(event, await resolve(event));

function isLocal(event: RequestEvent) {
  try {
    return LOOPBACK.has(event.getClientAddress());
  } catch {
    return false;
  }
}

const refreshHandle: Handle = async ({ event, resolve }) =>
  event.request.headers.get(REFRESH) === "1" && isLocal(event)
    ? refreshing.run(true, async () => resolve(event))
    : resolve(event);

const timingHandle: Handle = async ({ event, resolve }) => {
  const start = performance.now();
  const response = await resolve(event);
  const entries = [
    timing(event.locals),
    event.url.pathname.startsWith("/rpc/")
      ? `rpc;dur=${(performance.now() - start).toFixed(1)}`
      : null,
  ].filter((entry) => entry != null);
  if (entries.length > 0) {
    response.headers.set("server-timing", entries.join(", "));
  }
  return response;
};

export const init: ServerInit = () => {
  process.on("unhandledRejection", (error) => {
    console.error("An unhandled rejection:", error);
  });
};

export const handle: Handle = sequence(
  guardHandle,
  csrfHandle,
  shareHandle,
  islandsHandle,
  edgeHandle,
  refreshHandle,
  timingHandle,
  readOnlyHandle,
  paraglideHandle,
  twinHandle,
  authHandle,
);
