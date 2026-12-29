import type { QueryKey } from "@tanstack/svelte-query";
import { redirect } from "@sveltejs/kit";
import type { Primed } from "#lib/primed.js";
import { shapesOf } from "#lib/map/hexes.js";
import { pack } from "#lib/primed.js";
import { apart, isHeavy } from "#lib/remote.js";
import { orpc } from "#lib/rpc.js";
import { counting, liveFor, liveOf } from "#lib/server/counting.js";
import { isCrawler } from "#lib/server/guard.js";
import { archive, call, capped, settle, soon } from "#lib/server/pages.js";
import { router } from "#lib/server/rpc/router.js";
import type { PageServerLoad } from "./$types";
import { brief } from "./brief.js";
import { isLocalOf, sourceOf, upOf, UPPER } from "./polity-source.js";
import { crowd, lay, split, unplace } from "./races.server.js";
import { outline } from "./scene.server.js";
import { isCaucused, seatingOf } from "./seating.js";
import { isSwung, swingKey, swung } from "./swing.js";

const PRIMING = 400;

async function within(promise: Promise<Primed>) {
  return Promise.race([
    promise.catch((): Primed => []),
    new Promise<Primed>((done) => {
      setTimeout(done, PRIMING, []);
    }),
  ]);
}

async function keyed(key: QueryKey, promise: Promise<unknown>) {
  return within(promise.then((data) => [{ key, data }]));
}

async function drawn(polity: Parameters<typeof sourceOf>[0]) {
  const source = sourceOf(polity);
  if (source == null) {
    return [];
  }
  const up = upOf(source.unit);
  const place = async (unit: string | undefined, isWider: boolean) => {
    const input = { id: source.id, unit };
    const contest = await call(router.contests.get, input);
    if (isWider && contest.places == null) {
      return [{ key: orpc.contests.get.queryKey({ input }), data: contest }];
    }
    const bounded = { ...input, level: contest.places?.level };
    const bounds = await call(router.contests.boundaries, bounded);
    return [
      { key: orpc.contests.get.queryKey({ input }), data: contest },
      {
        key: orpc.contests.boundaries.queryKey({ input: bounded }),
        data: bounds,
      },
    ];
  };
  const found = await Promise.all([
    place(source.unit, false),
    source.unit == null ? [] : place(up, true),
  ]);
  return found.flat();
}

async function reads(id: string, polity: Parameters<typeof sourceOf>[0]) {
  const compare = { a: id, b: polity.parent ?? id };
  const found = await Promise.all([
    within(drawn(polity)),
    UPPER.includes(polity.kind)
      ? []
      : keyed(
          orpc.polities.holders.queryKey({ input: { id } }),
          call(router.polities.holders, { id }),
        ),
    isLocalOf(polity)
      ? keyed(
          orpc.polities.compare.queryKey({ input: compare }),
          call(router.polities.compare, compare),
        )
      : [],
  ]);
  return found.flat();
}

async function contested(id: string) {
  return keyed(
    orpc.coverage.known.queryKey({ input: { id } }),
    call(router.coverage.known, { id }),
  );
}

async function elected({
  id,
  scope,
  date,
  races,
  asked,
  hexing,
}: {
  id: string;
  scope: string | undefined;
  date: string | null;
  races: Array<
    Parameters<typeof isSwung>[0] & {
      anchor: string;
      body: string | null;
      results: Parameters<typeof isCaucused>[2][number]["results"];
      deferred: string | null;
      sample: string | null;
      isTier?: boolean;
      places: { level: string } | null;
    }
  >;
  asked: string;
  hexing: Promise<unknown> | null;
}) {
  const chosen = races.find((race) => race.anchor === asked);
  const lead = races.find((race) => race.results.length !== 1) ?? races[0];
  const active =
    chosen == null
      ? races.length > 2
        ? lead == null
          ? []
          : [lead]
        : races
      : [chosen];
  const head = active[0];
  const bodies = new Set(
    races.flatMap((race) =>
      race.deferred == null && race.body != null ? [race.body] : [],
    ),
  );
  const year = date?.slice(0, 4);
  const seats = { id, within: scope };
  const found = await Promise.all([
    keyed(
      orpc.coverage.known.queryKey({ input: { id } }),
      call(router.coverage.known, { id }),
    ),
    keyed(
      orpc.seats.gains.queryKey({ input: seats }),
      call(router.seats.gains, seats),
    ),
    keyed(
      orpc.seats.byElections.queryKey({ input: seats }),
      call(router.seats.byElections, seats),
    ),
    hexing == null
      ? []
      : within(
          hexing.then((data) =>
            data == null
              ? []
              : [{ key: orpc.seats.hexes.queryKey({ input: seats }), data }],
          ),
        ),
    scope == null && head?.body != null && head.isTier !== true
      ? keyed(
          orpc.indices.election.queryKey({ input: { id } }),
          call(router.indices.election, { id }),
        )
      : [],
    ...[...bodies].flatMap((body) => {
      const got = call(router.bodies.get, { id: body });
      return [
        keyed(orpc.bodies.get.queryKey({ input: { id: body } }), got),
        within(
          got.then(async (data): Promise<Primed> => {
            const seating = seatingOf(data.makeup, date);
            if (seating == null || !isCaucused(seating.term, body, races)) {
              return [];
            }
            const input = {
              id: body,
              from: seating.term.start,
              until: seating.next,
            };
            return [
              {
                key: orpc.bodies.members.queryKey({ input }),
                data: await call(router.bodies.members, input),
              },
            ];
          }),
        ),
      ];
    }),
    ...active.flatMap((race) => {
      if (
        scope != null ||
        race.sample == null ||
        race.map == null ||
        race.places == null
      ) {
        return [];
      }
      const input = { id, contest: race.sample };
      return [
        keyed(
          orpc.elections.regional.queryKey({ input }),
          call(router.elections.regional, input),
        ),
      ];
    }),
    ...active.filter(isSwung).map(async (race) => {
      const by = race.places?.level;
      return keyed(
        swingKey(race, by),
        call(router.contests.locate, { path: race.path ?? "" }).then(
          async (found) =>
            swung(
              await call(router.contests.get, {
                id: found.id,
                vs: "previous",
                by,
              }),
              year,
            ),
        ),
      );
    }),
  ]);
  return found.flat();
}

export const load: PageServerLoad = async ({
  params,
  url,
  request,
  setHeaders,
  isDataRequest,
  locals,
}) => {
  const counted = await liveFor(params.path);
  if (counted != null) {
    redirect(307, `/${counted}${url.search}`);
  }
  const data = await archive(params.path, url.searchParams);
  locals.view = data.kind;
  const isPrimed =
    !isDataRequest && !isCrawler(request.headers.get("user-agent"));
  const budget = isCrawler(request.headers.get("user-agent"))
    ? Infinity
    : isDataRequest
      ? 0
      : 150;
  if (data.kind === "contest") {
    const query = url.searchParams.toString();
    const at = `${params.path}${query === "" ? "" : `?${query}`}`;
    const body = data.body.then(({ contest: opened, ...rest }) => {
      const { locator, ...contest } = opened;
      const { places, targets } = contest;
      const isNear = (target: (typeof targets)[number]) =>
        target.series ||
        target.previous ||
        target.value === contest.target?.path;
      return {
        ...rest,
        rows: places == null ? null : apart(`/data/places/${at}`, places.rows),
        contest: {
          ...contest,
          logos: {},
          places:
            places == null
              ? null
              : { ...places, rows: places.rows.slice(0, 0) },
          targets: targets.filter((target) => isNear(target)),
          others: targets.every((target) => isNear(target))
            ? null
            : `/data/targets/${at}`,
        },
      };
    });
    const shapes = Promise.all([data.shapes, data.body]).then(
      ([
        { boundaries, surround },
        {
          contest: { locator },
        },
      ]) => ({
        boundaries,
        locator: locator == null ? null : apart(`/data/locator/${at}`, locator),
        rows:
          surround?.places == null
            ? null
            : apart(`/data/surround/${at}`, surround.places.rows),
        surround:
          surround?.places == null
            ? surround
            : {
                ...surround,
                places: {
                  ...surround.places,
                  rows: surround.places.rows.slice(0, 0),
                },
              },
      }),
    );
    void shapes.catch(() => null);
    const [streamed, sections] = await Promise.all([
      settle(
        {
          body,
          shapes,
          sameDay: data.sameDay,
          primed: isPrimed ? contested(data.id).then(pack) : [],
          ballot: data.ballot,
          standing: data.standing,
          crowned: data.crowned,
        },
        budget,
      ),
      settle(data.sections, budget),
    ]);
    if (
      [...Object.values(streamed), ...Object.values(sections)].some(
        (value) => value instanceof Promise,
      )
    ) {
      setHeaders({ "cache-control": "private, no-cache" });
    }
    return { ...data, ...streamed, sections };
  }
  if (data.kind === "election") {
    const asked = params.path
      .slice(data.path.length + 1)
      .replace(/-total$/u, "");
    const priming = Promise.withResolvers<Primed>();
    const body = data.body.then(async (opened) => {
      const { races, contests, elections, logos, ...election } =
        opened.election;
      const laid = lay(races);
      const { races: boarded, rest } = split(
        laid,
        laid.ordered.some(
          (race) => race.anchor === asked && !laid.board.has(race),
        )
          ? asked
          : "",
      );
      const hexing = boarded.some(
        (race) => race.map != null && race.places != null,
      )
        ? call(router.seats.hexes, {
            id: data.id,
            within: data.scope?.id,
          }).catch(() => null)
        : null;
      priming.resolve(
        !isPrimed
          ? []
          : elected({
              id: data.id,
              scope: data.scope?.id,
              date: opened.election.date,
              races: boarded,
              asked,
              hexing,
            }),
      );
      const { value: hexes } = await soon(hexing ?? Promise.resolve(null));
      const crowded = crowd(elections, opened.ledger);
      return {
        ...opened,
        election: {
          ...election,
          elections: crowded.elections,
          hasContests: contests.length > 0,
          contests: isHeavy(contests) ? [] : contests,
          isCrowded: crowded.isCrowded,
          unplaced: laid.isDeferred ? [] : unplace(races, contests),
          races:
            hexes == null || hexes instanceof Promise
              ? boarded
              : boarded.map((race) => {
                  if (race.places == null) {
                    return race;
                  }
                  const rows =
                    races.find((entry) => entry.anchor === race.anchor)?.places
                      ?.rows ?? [];
                  const keys = new Set(
                    [...rows, ...(race.places.districts ?? [])].map(
                      (row) => row.k,
                    ),
                  );
                  return {
                    ...race,
                    shapes: shapesOf(hexes, {
                      has: (k) => keys.has(k),
                      size: rows.length,
                    }),
                  };
                }),
          rest,
        },
      };
    });
    void body.catch(() => {
      priming.resolve([]);
    });
    const { sections } = data;
    const [streamed, early] = await Promise.all([
      settle({ body }, data.race == null ? budget : Infinity),
      settle({ primed: priming.promise.then(pack) }, budget),
    ]);
    if (streamed.body instanceof Promise) {
      setHeaders({ "cache-control": "private, no-cache" });
    }
    const light = <T extends object>(section: T | Promise<T | null> | null) =>
      section instanceof Promise || section == null || isHeavy(section)
        ? null
        : section;
    return {
      ...data,
      ...streamed,
      ...early,
      sections: {
        ...sections,
        tiers: light(sections.tiers),
        regions: light(sections.regions),
        regionTables:
          sections.regions == null || sections.regions instanceof Promise
            ? null
            : sections.regions.length,
        regionRows:
          sections.regions == null || sections.regions instanceof Promise
            ? null
            : sections.regions.flatMap((chamber) => chamber.regions).length,
        counties:
          sections.counties instanceof Promise
            ? sections.counties.then(brief)
            : brief(sections.counties),
        winners: light(sections.winners),
        isSwept:
          sections.mayoral ||
          (!(sections.winners instanceof Promise) &&
            (sections.winners?.tiers.length ?? 0) > 0),
      },
    };
  }
  if (data.kind !== "polity") {
    return data;
  }
  const now = await counting();
  const elections = data.polity.elections.map((election) => ({
    ...election,
    isCounting: liveOf(now, election.path) != null,
  }));
  const { polities } = data.polity;
  const live =
    elections
      .filter((election) => election.isCounting)
      .toSorted(
        (a, b) =>
          (a.path ?? "").split("/").length - (b.path ?? "").split("/").length,
      )[0] ?? null;
  const latest = ["sovereign_state", "supranational"].includes(data.polity.kind)
    ? data.polity.latest?.path
    : null;
  const recorded = call(router.polities.record, { id: data.id }).catch(
    () => null,
  );
  const framed = recorded.then(async (found) => {
    const last = found?.series
      .filter((series) => !series.isAbroad)
      .flatMap((series) => series.points)
      .filter((point) => point.path != null)
      .toSorted((a, b) => a.date.localeCompare(b.date))
      .at(-1);
    const path = last?.path ?? latest;
    return path == null ? null : outline(path).catch(() => null);
  });
  const [{ value: drawn }, { value: record }, map] = await Promise.all([
    latest == null ? { value: null } : soon(capped(framed)),
    soon(capped(recorded)),
    !isPrimed
      ? []
      : reads(data.id, {
          ...data.polity,
          calendar: { count: elections.length },
        }),
  ]);
  const primed: Primed = [
    ...(record == null || record instanceof Promise
      ? []
      : [
          {
            key: orpc.polities.record.queryKey({ input: { id: data.id } }),
            data: record,
          },
        ]),
    ...map,
  ];
  const groups = Map.groupBy(polities, (child) => child.kind);
  const places = {
    total: polities.length,
    sizes: Object.fromEntries(
      groups.entries().map(([kind, rows]) => [kind, rows.length]),
    ),
    isPartial: polities.length > 200,
  };
  const dated = elections.flatMap((election) => election.year ?? []);
  const calendar = {
    count: elections.length,
    first: dated.length === 0 ? null : Math.min(...dated),
    last: dated.length === 0 ? null : Math.max(...dated),
  };
  const polity = {
    ...data.polity,
    elections: apart(`/data/elections/${params.path}`, elections),
    counting:
      live?.path == null
        ? null
        : { name: live.name, date: live.date, path: live.path },
    calendar,
    places,
    primed: pack(primed),
    outline: drawn instanceof Promise ? null : drawn,
    hasRecord:
      record instanceof Promise ||
      (record != null &&
        (record.series.length > 0 || record.governments.length > 0)),
  };
  if (!places.isPartial) {
    return { ...data, polity };
  }
  const kept = new Set([
    ...groups.values().flatMap((rows) => rows.slice(0, 20)),
    ...polities
      .filter(
        (child) => child.kind === "municipality" && child.population != null,
      )
      .toSorted((a, b) => (b.population ?? 0) - (a.population ?? 0))
      .slice(0, 10),
  ]);
  return {
    ...data,
    polity: {
      ...polity,
      polities: polities.filter((child) => kept.has(child)),
    },
  };
};
