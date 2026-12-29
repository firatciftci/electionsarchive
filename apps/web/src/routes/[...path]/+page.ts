import { browser } from "$app/env";
import type { Remote } from "#lib/remote.js";
import type { ThinRows } from "#lib/rows.js";
import { gather } from "#lib/primed.js";
import { makeQueryClient } from "#lib/query-client.js";
import { open } from "#lib/remote.js";
import { thicken } from "#lib/rows.js";
import type { PageLoad, PageServerData } from "./$types";

type Contest = Extract<PageServerData, { kind: "contest" }>;
type Shapes = Awaited<Contest["shapes"]>;
type Body = Awaited<Contest["body"]>;
type Rows = Exclude<NonNullable<Body["rows"]>, Remote<unknown>>;
type Drawn = Omit<Shapes, "locator" | "rows"> & {
  locator: Exclude<Shapes["locator"], Remote<unknown>>;
};

let isHydrated = false;

async function filled<P extends { rows: Rows }>(
  places: P | null,
  rows: Rows | Remote<Rows> | null,
) {
  return places == null || rows == null
    ? places
    : {
        ...places,
        rows: await open<Rows, ThinRows<Rows[number]>>(rows, thicken),
      };
}

async function seat({
  rows,
  contest,
  ...body
}: Body): Promise<Omit<Body, "rows">> {
  return {
    ...body,
    contest: { ...contest, places: await filled(contest.places, rows) },
  };
}

async function encircle({
  rows,
  locator,
  surround,
  ...shapes
}: Shapes): Promise<Drawn> {
  const places =
    surround == null
      ? null
      : await filled(surround.places, rows).catch(() => null);
  return {
    ...shapes,
    locator: locator == null ? null : await open(locator).catch(() => null),
    surround:
      surround == null || rows == null ? surround : { ...surround, places },
  };
}

async function due<T>(promise: Promise<T>) {
  if (!browser) {
    return promise;
  }
  return new Promise<T>((done, fail) => {
    const timer = setTimeout(
      fail,
      120_000,
      new Error("The results timed out."),
    );
    void promise
      .then(done)
      .catch(fail)
      .finally(() => clearTimeout(timer));
  });
}

async function primed(
  found: Extract<PageServerData, { kind: "election" }>["primed"],
) {
  if (!browser) {
    return;
  }
  const isFirst = !isHydrated;
  isHydrated = true;
  const gathered = Promise.resolve(found)
    .then(async (entries) => gather(makeQueryClient(), entries))
    .catch(() => {});
  if (isFirst && !(found instanceof Promise)) {
    await gathered;
  }
}

export const load: PageLoad = async ({ data }) => {
  if (data.kind === "contest") {
    const { body, shapes } = data;
    const [{ default: View }, ready, drawn] = await Promise.all([
      import("./contest.svelte"),
      body instanceof Promise ? null : seat(body),
      shapes instanceof Promise ? null : encircle(shapes),
      primed(data.primed),
    ]);
    return {
      ...data,
      body: ready ?? due(Promise.resolve(body).then(seat)),
      shapes: drawn ?? Promise.resolve(shapes).then(encircle),
      View,
    };
  }
  if (data.kind === "election") {
    const [{ default: View }] = await Promise.all([
      import("./election.svelte"),
      primed(data.primed),
    ]);
    return { ...data, View };
  }
  if (data.kind === "day") {
    return { ...data, View: (await import("./day.svelte")).default };
  }
  const [{ default: View }, elections] = await Promise.all([
    import("./polity.svelte"),
    open(data.polity.elections),
    primed(data.polity.primed),
  ]);
  return { ...data, polity: { ...data.polity, elections }, View };
};
