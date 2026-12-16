<script lang="ts">
  import { browser } from "$app/env";
  import { resolve } from "$app/paths";
  import { page } from "$app/state";
  import ArrowLeftRightIcon from "@lucide/svelte/icons/arrow-left-right";
  import {
    createQuery,
    keepPreviousData,
    useQueryClient,
  } from "@tanstack/svelte-query";
  import { untrack } from "svelte";
  import { Await, Island } from "svelte-islands";
  import { SvelteSet } from "svelte/reactivity";
  import { compactPlaces } from "#lib/compare.js";
  import Name from "#lib/components/name.svelte";
  import NativeName from "#lib/components/native-name.svelte";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import {
    capitalize,
    count,
    date,
    fold,
    percent,
    plural,
  } from "#lib/format.js";
  import { keep } from "#lib/linked.js";
  import { m } from "#lib/paraglide/messages.js";
  import { getLocale } from "#lib/paraglide/runtime.js";
  import { swatch } from "#lib/party.js";
  import { prime } from "#lib/primed.js";
  import { formerly } from "#lib/relations.js";
  import { orpc } from "#lib/rpc.js";
  import { cn } from "#lib/utils.js";
  import { Windowed } from "#lib/windowed.svelte.js";
  import Versus from "#routes/compare/places.svelte";
  import type { PageData } from "./$types";
  import Bar from "./bar.svelte";
  import Elections from "./elections.svelte";
  import Holders from "./holders.svelte";
  import Known from "./known.svelte";
  import PlaceMap from "./map.svelte";
  import Offices from "./offices.svelte";
  import { isLocalOf, isNationalOf, sourceOf, upOf } from "./polity-source.js";
  import Preview from "./preview.svelte";
  import Timeline from "./record.svelte";
  import Scrubber from "./scrubber.svelte";

  const {
    id,
    polity,
  }: { id: string; polity: Extract<PageData, { kind: "polity" }>["polity"] } =
    $props();

  const client = useQueryClient();
  if (!browser) {
    untrack(() => {
      prime(client, polity.primed);
    });
  }

  const former = $derived(formerly(polity.former, getLocale()));
  const memberGroups = $derived(
    Map.groupBy(polity.memberships, (row) =>
      row.isParent ? m.polity_member_of() : capitalize(plural(row.noun)),
    )
      .entries()
      .toArray(),
  );

  const uid = $props.id();
  const isLocal = $derived(isLocalOf(polity));
  const above = $derived(polity.breadcrumbs.at(-1)?.name ?? "");
  const isState = $derived(
    polity.kind === "federal_unit" && polity.breadcrumbs.at(-1)?.path === "us",
  );
  const largest = $derived(
    polity.polities
      .filter(
        (child) => child.kind === "municipality" && child.population != null,
      )
      .toSorted((a, b) => (b.population ?? 0) - (a.population ?? 0))
      .slice(0, 10),
  );
  const GROUPS: Record<string, () => string> = {
    county: m.coverage_group_county,
    municipality: m.coverage_group_municipality,
    township: m.coverage_group_township,
    school: m.coverage_group_school,
    college: m.coverage_group_college,
    special: m.coverage_group_special,
    other: m.coverage_group_other,
  };
  const versus = createQuery(() => ({
    ...orpc.polities.compare.queryOptions({
      input: { a: id, b: polity.parent ?? id },
    }),
    enabled: isLocal,
  }));
  const shared = $derived.by(() => {
    const data = versus.data;
    if (data == null) {
      return null;
    }
    const contested = (entry: (typeof data.series)[number]) =>
      entry.points.filter(
        (point) =>
          point.sides.every((side) => (side[1]?.share ?? 0) >= 0.05) &&
          point.sides[0]?.[0]?.party != null,
      );
    const series = data.series
      .filter(
        (entry) =>
          !entry.isQuestion &&
          entry.points.filter((point) => point.sides[0]?.[0] != null).length >
            1,
      )
      .map((entry) => ({ entry, points: contested(entry) }))
      .toSorted(
        (a, b) =>
          Number(b.points.length > 1) - Number(a.points.length > 1) ||
          Math.min(a.entry.rank, 5) - Math.min(b.entry.rank, 5) ||
          (b.points.at(-1)?.date ?? "").localeCompare(
            a.points.at(-1)?.date ?? "",
          ) ||
          b.points.length - a.points.length,
      )
      .slice(0, 2)
      .map(({ entry }) => entry);
    return series.length === 0 ? null : compactPlaces({ ...data, series });
  });

  let query = $state(page.url.searchParams.get("q") ?? "");
  let picked = $state<string | null>(page.url.searchParams.get("within"));

  $effect(() => {
    keep({ q: query.trim() === "" ? null : query, within: picked });
  });
  let isAllYears = $state(false);
  const opened = new SvelteSet<string>();
  let isAllPlaces = $state(false);
  let isAllRaces = $state(false);

  const span = $derived.by(() => {
    const dated = [
      ...(polity.calendar.first == null ? [] : [polity.calendar.first]),
      ...(polity.calendar.last == null ? [] : [polity.calendar.last]),
      ...polity.years,
    ];
    return dated.length === 0
      ? null
      : { first: Math.min(...dated), last: Math.max(...dated) };
  });
  const KINDS: Record<string, () => string> = {
    all: m.polity_filter_all,
    federal_unit: m.polity_subdivisions,
    region: m.polity_kind_region,
    county: m.polity_kind_county,
    municipality: m.polity_kind_municipality,
    school_district: m.polity_kind_school_district,
    special_district: m.polity_kind_special_district,
    judicial_district: m.polity_kind_judicial_district,
    tribal_nation: m.polity_kind_tribal_nation,
  };
  const kinds = $derived(
    Object.keys(KINDS).filter(
      (key) => key === "all" || key in polity.places.sizes,
    ),
  );
  const kind = $derived(
    picked != null && kinds.includes(picked)
      ? picked
      : (["county", "municipality", "federal_unit"].find((key) =>
          kinds.includes(key),
        ) ?? "all"),
  );
  const kindOptions = $derived(
    kinds.map((key) => ({ value: key, label: KINDS[key]?.() ?? key })),
  );
  let searched = $state(untrack(() => query.trim()));
  $effect(() => {
    const next = query.trim();
    const timer = setTimeout(() => {
      searched = next;
    }, 150);
    return () => {
      clearTimeout(timer);
    };
  });
  const isSearching = $derived(polity.places.isPartial && query.trim() !== "");
  const listed = createQuery(() => ({
    ...orpc.polities.get.queryOptions({ input: { id } }),
    enabled: polity.places.isPartial && isAllPlaces && !isSearching,
  }));
  const found = createQuery(() => ({
    ...orpc.polities.places.queryOptions({
      input: {
        id,
        q: searched,
        kind: kind === "all" ? undefined : kind,
        limit: 200,
      },
    }),
    enabled: isSearching && searched !== "",
    placeholderData: keepPreviousData,
  }));
  const pool = $derived(
    isSearching
      ? (found.data?.polities ?? polity.polities)
      : (listed.data?.polities ?? polity.polities),
  );
  const children = $derived.by(() => {
    const needle = fold(query.trim());
    return pool.filter(
      (child) =>
        (kind === "all" || child.kind === kind) &&
        fold(child.name).includes(needle),
    );
  });
  const placeRows = new Windowed(() => ({
    items:
      isAllPlaces || query.trim() !== "" ? children : children.slice(0, 20),
    key: (_, index) => String(index),
    size: 29,
  }));
  const size = $derived(
    kind === "all" ? polity.places.total : (polity.places.sizes[kind] ?? 0),
  );
  const full = createQuery(() => ({
    ...orpc.polities.get.queryOptions({ input: { id, all: true } }),
    enabled: isAllYears && polity.results.length < polity.dates,
  }));
  const results = $derived(
    isAllYears ? (full.data?.results ?? polity.results) : polity.results,
  );
  const sourced = $derived.by(() => {
    const tally = new Map<string, number>();
    for (const group of results) {
      for (const race of group.races) {
        if (race.source != null) {
          tally.set(race.source, (tally.get(race.source) ?? 0) + 1);
        }
      }
    }
    const usual = tally
      .entries()
      .toArray()
      .toSorted((a, b) => b[1] - a[1])[0]?.[0];
    return usual == null ? null : { usual, isMixed: tally.size > 1 };
  });
  const isNational = $derived(isNationalOf(polity));
  const headline = $derived(
    isNational
      ? null
      : (polity.latest?.races.find((race) => race.contest != null) ?? null),
  );

  const source = $derived(sourceOf(polity));

  let loaded = $state<{
    id: string;
    contest: Awaited<ReturnType<typeof orpc.contests.get.call>>;
    bounds: Awaited<ReturnType<typeof orpc.contests.boundaries.call>>;
    around: {
      contest: Awaited<ReturnType<typeof orpc.contests.get.call>>;
      bounds: Awaited<ReturnType<typeof orpc.contests.boundaries.call>>;
    } | null;
  } | null>(null);
  let failed = $state<string | null>(null);

  $effect(() => {
    const wanted = source;
    if (wanted == null || loaded?.id === wanted.key) {
      return;
    }
    const stop = new AbortController();
    void (async () => {
      try {
        const up = upOf(wanted.unit);
        const place = async (unit: string | undefined) =>
          client.fetchQuery({
            ...orpc.contests.get.queryOptions({
              input: { id: wanted.id, unit },
            }),
            meta: { quiet: true },
          });
        const bounded = async (
          unit: string | undefined,
          level: string | undefined,
        ) =>
          client.fetchQuery({
            ...orpc.contests.boundaries.queryOptions({
              input: { id: wanted.id, unit, level },
            }),
            meta: { quiet: true },
          });
        const [[contest, bounds], wider] = await Promise.all([
          (async () => {
            const own = await place(wanted.unit);
            return [
              own,
              await bounded(wanted.unit, own.places?.level),
            ] as const;
          })(),
          wanted.unit == null
            ? null
            : (async () => {
                const whole = await place(up);
                return whole.places == null
                  ? null
                  : {
                      contest: whole,
                      bounds: await bounded(up, whole.places.level),
                    };
              })(),
        ]);
        const isDrawn = bounds.some(
          (entry) =>
            entry.scheme === contest.places?.level && entry.tiles != null,
        );
        const around = isDrawn ? null : wider;
        if (!stop.signal.aborted) {
          loaded = { id: wanted.key, contest, bounds, around };
        }
      } catch {
        loaded = null;
        failed = wanted.key;
      }
    })();
    return () => {
      stop.abort();
    };
  });

  const drawn = $derived.by(() => {
    if (loaded == null) {
      return null;
    }
    const own = loaded.bounds.find(
      (entry) =>
        entry.k != null && entry.scheme !== loaded?.contest.places?.level,
    );
    const isAround = loaded.around != null;
    const bounds = loaded.around?.bounds ?? loaded.bounds;
    const places = (loaded.around?.contest ?? loaded.contest).places;
    if (places == null) {
      return null;
    }
    const level = bounds.find((entry) => entry.scheme === places.level);
    const inner = isAround
      ? undefined
      : bounds.find(
          (entry) =>
            entry.k == null &&
            entry.scheme !== places.level &&
            entry.tiles != null,
        );
    const districts = places.districts ?? [];
    const outline =
      own?.tiles ??
      bounds.find((entry) => entry.scheme === own?.scheme)?.tiles ??
      null;
    return level?.tiles == null || own?.frame == null
      ? null
      : {
          places,
          tiles: level.tiles,
          own:
            outline == null || own.k == null
              ? null
              : { tiles: outline, k: own.k },
          nested:
            inner?.tiles == null || districts.length === 0
              ? null
              : { tiles: inner.tiles, ks: districts.map((row) => row.k) },
          frame: isAround
            ? {
                west: own.frame.west - (own.frame.east - own.frame.west) * 1.5,
                south:
                  own.frame.south - (own.frame.north - own.frame.south) * 1.5,
                east: own.frame.east + (own.frame.east - own.frame.west) * 1.5,
                north:
                  own.frame.north + (own.frame.north - own.frame.south) * 1.5,
              }
            : own.frame,
          blank: level.blank,
          outlying: level.outlying ?? null,
          parted: level.parted ?? null,
          approximate: level.approximate,
          noun:
            places.levels.find((entry) => entry.code === places.level)?.noun ??
            level.noun,
          colors: places.legend.map((item) => swatch(item.color, item.key)),
          names: places.legend.map((item) =>
            item.person == null ? (item.short ?? item.label) : item.label,
          ),
          sources: [
            ...new Set(
              [...level.sources, ...own.sources].flatMap((source) =>
                source.attribution == null
                  ? [source.publisher]
                  : [source.publisher, source.attribution],
              ),
            ),
          ],
        };
  });
  const explore = $derived.by(() => {
    const steps = source?.unit?.split("/") ?? [];
    const unit = loaded?.around == null ? steps : steps.slice(0, -1);
    return loaded?.contest.path == null
      ? null
      : [loaded.contest.path, ...unit].join("/");
  });
  const upward = $derived.by(() => {
    const parent = polity.breadcrumbs.at(-1);
    return parent?.path == null
      ? null
      : { name: parent.name, path: parent.path };
  });
  const isMapped = $derived(
    source != null &&
      (loaded?.id === source.key ? drawn != null : failed !== source.key),
  );
  const isSeries = $derived(
    polity.latest != null &&
      ["sovereign_state", "supranational", "federal_unit"].includes(
        polity.kind,
      ),
  );
</script>

<header class="col-span-12 grid gap-1.5 bg-card px-3.5 pbs-4 pbe-3.5">
  <div class="flex items-start justify-between gap-3">
    <h1 class="title">
      <NativeName name={polity.name} native={polity.native} />
    </h1>
    <a
      class="inline-flex shrink-0 items-center gap-1.5 rounded-sm border border-input px-2.5 text-[0.8125rem] font-semibold block-8 hover:bg-secondary"
      href={resolve(`/compare?a=${id}`)}
      rel="nofollow"
      ><ArrowLeftRightIcon class="block-3.5 inline-3.5" />{m.versus_action()}</a
    >
  </div>
  {#if former != null}
    <p class="text-[0.9375rem] text-pretty text-muted-foreground">
      {former}
    </p>
  {/if}
  {#if span != null}
    <p class="text-[0.9375rem] text-muted-foreground">
      {m.polity_lede({
        elections: m.home_elections({ count: polity.held }),
        first: String(span.first),
        last: String(span.last),
      })}{#if polity.within > 0}{" "}{m.polity_within({
          count: count(polity.within),
        })}{/if}
    </p>
  {/if}
  {#if polity.population != null}
    <p class="text-[0.8125rem] text-muted-foreground">
      {m.population_figure({
        population: count(polity.population.value),
        date: date(polity.population.date),
        source: polity.population.source,
      })}
    </p>
  {/if}
  {#if polity.latest == null && polity.results.length > 0 && ["county", "municipality", "school_district", "special_district"].includes(polity.kind)}
    <p
      class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
    >
      {m.polity_no_local({ place: polity.name })}
    </p>
  {/if}
</header>

{#if polity.counting != null}
  {const counted = $derived(polity.counting)}
  {const href = $derived(resolve("/live/[...path]", { path: counted.path }))}
  <section
    class="col-span-12 grid items-center gap-x-8 gap-y-3 bg-card px-3.5 pbs-3 pbe-3.5 sm:grid-cols-[minmax(0,1fr)_auto]"
    aria-labelledby="{uid}-counting"
  >
    <div class="grid gap-1.5 min-inline-0">
      <p class="flex flex-wrap items-center gap-x-2 text-[0.8125rem]">
        <span
          class="relative grid place-items-center block-2 inline-2"
          aria-hidden="true"
        >
          <span
            class="absolute inset-0 animate-ping rounded-full bg-destructive/60 motion-reduce:animate-none"
          ></span>
          <span class="relative rounded-full bg-destructive block-2 inline-2"
          ></span>
        </span>
        <span class="font-bold">{m.polity_counting()}</span>
        <time class="text-muted-foreground" datetime={counted.date}
          >{date(counted.date)}</time
        >
      </p>
      <h2 id="{uid}-counting" class="heading text-pretty">
        <a
          class="underline decoration-border underline-offset-4 hover:decoration-foreground"
          {href}>{counted.name}</a
        >
      </h2>
      <p
        class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
      >
        {m.polity_counting_body()}
      </p>
    </div>
    <a
      class="inline-flex items-center gap-2 justify-self-start rounded-sm bg-primary px-3 text-sm font-semibold text-primary-foreground block-9 hover:bg-primary/90"
      {href}
      ><span class="rounded-full bg-marker block-2 inline-2" aria-hidden="true"
      ></span>{m.home_next_live()}</a
    >
  </section>
{/if}

{#if isMapped}
  <div
    class={cn(
      "col-span-12 grid content-start gap-2 bg-card px-3.5 pbs-3 pbe-3.5 min-inline-0",
      {
        "lg:col-span-8":
          polity.latest != null && polity.latest.races.length > 0,
      },
    )}
  >
    {#if drawn == null}
      <p
        class="grid place-items-center rounded-sm text-sm text-muted-foreground ring-1 ring-border block-[min(32rem,60svh)]"
      >
        {m.map_loading()}
      </p>
    {:else}
      <h2 class="text-[0.8125rem] font-bold">
        {const race = $derived(
          loaded == null
            ? (headline?.name ?? "")
            : /\b\d{4}\b/u.test(loaded.contest.name) ||
                loaded.contest.election.date == null
              ? loaded.contest.name
              : `${loaded.contest.election.date.slice(0, 4)} ${loaded.contest.name}`,
        )}
        {source?.unit != null && loaded?.around == null
          ? m.polity_map_title_in({
              race,
              place: polity.name,
              noun: drawn.noun,
            })
          : m.polity_map_title({ race, noun: drawn.noun })}
      </h2>
      <PlaceMap
        places={drawn.places}
        {explore}
        colors={drawn.colors}
        tiles={drawn.tiles}
        own={drawn.own}
        nested={drawn.nested}
        frame={drawn.frame}
        blank={drawn.blank}
        outlying={drawn.outlying}
        parted={drawn.parted}
        approximate={drawn.approximate}
        noun={drawn.noun}
        votes={m.col_votes()}
        names={drawn.names}
        sources={drawn.sources}
        levels={[]}
        span={null}
        neighbors={async () =>
          orpc.polities.neighbors.call({
            id,
            on: loaded?.contest.election.date ?? undefined,
          })}
        up={upward}
      />
    {/if}
  </div>
{/if}

{#if isNational}
  <Scrubber
    {id}
    place={polity.name}
    latest={polity.latest}
    seed={polity.scrubber}
    recordSeed={polity.record}
    isExpected={polity.calendar.first != null &&
      polity.calendar.first !== polity.calendar.last}
  />
{:else if (polity.latest != null && polity.latest.races.length > 0) || polity.next != null}
  <section
    class={cn(
      "col-span-12 grid content-start gap-3 bg-card px-3.5 pbs-3 pbe-3.5",
      { "lg:col-span-4": isMapped },
    )}
    aria-labelledby="{uid}-{polity.latest != null &&
    polity.latest.races.length > 0
      ? 'latest'
      : 'next'}"
  >
    {#if polity.next != null}
      <div
        class={cn(
          "flex flex-wrap items-baseline gap-x-3 gap-y-0.5",
          { "lg:flex-col lg:items-start": isMapped },
          {
            "border-be border-border pbe-3":
              polity.latest != null && polity.latest.races.length > 0,
          },
        )}
      >
        <h2 id="{uid}-next" class="text-[0.8125rem] font-bold">
          {m.polity_next()}
        </h2>
        {#if polity.next.path == null}
          <span class="heading">{polity.next.name}</span>
        {:else}
          <Preview
            class="heading underline decoration-border underline-offset-4 hover:decoration-foreground"
            path={polity.next.path}>{polity.next.name}</Preview
          >
        {/if}
        <span class="text-[0.8125rem] text-muted-foreground">
          <time datetime={polity.next.date}>{date(polity.next.date)}</time>
          {#if polity.next.races > 0}
            · {m.polity_next_races({ count: polity.next.races })}
          {/if}
        </span>
      </div>
    {/if}
    {#if polity.latest != null && polity.latest.races.length > 0}
      <div
        class={cn("flex flex-wrap items-baseline gap-x-3 gap-y-0.5", {
          "lg:flex-col lg:items-start": isMapped,
        })}
      >
        <h2 id="{uid}-latest" class="text-[0.8125rem] font-bold">
          {polity.latest.isLocal ? m.polity_latest_local() : m.polity_latest()}
        </h2>
        {#if polity.latest.path == null}
          <span class="heading">{polity.latest.name}</span>
        {:else if polity.latest.scope != null}
          <a
            class="heading underline decoration-border underline-offset-4 hover:decoration-foreground"
            href="{resolve('/[...path]', {
              path: polity.latest.path,
            })}?in={polity.latest.scope}">{polity.latest.name}</a
          >
        {:else}
          <Preview
            class="heading underline decoration-border underline-offset-4 hover:decoration-foreground"
            path={polity.latest.path}>{polity.latest.name}</Preview
          >
        {/if}
        <time
          class="text-[0.8125rem] text-muted-foreground"
          datetime={polity.latest.date}>{date(polity.latest.date)}</time
        >
      </div>
      <ul
        class="grid grid-cols-[repeat(auto-fit,minmax(min(100%,17rem),1fr))] gap-x-6 gap-y-4"
      >
        {#each isAllRaces ? polity.latest.races : polity.latest.races.slice(0, 8) as race, index (index)}
          {const isSeated = $derived(
            race.contested > 1 &&
              race.results.filter((row) => (row.seats ?? 0) > 0).length > 1,
          )}
          {const plain = $derived(
            race.name.replace(/^\d{4} /u, "").replace(/ election$/u, ""),
          )}
          {const short = $derived(
            plain.replace(
              new RegExp(`^${RegExp.escape(polity.name)} `, "u"),
              "",
            ),
          )}
          {const local = $derived(
            plain.replace(
              new RegExp(`^(?:${RegExp.escape(polity.name)}[:,]? )+`, "u"),
              "",
            ),
          )}
          {const stripped = $derived(
            polity.parent != null
              ? /^\p{Lu}\S*\s/u.test(local)
                ? local
                : plain
              : polity.latest.races.some(
                    (other) =>
                      other !== race &&
                      other.name
                        .replace(/ election$/u, "")
                        .endsWith(` ${short}`),
                  )
                ? plain
                : short,
          )}
          {const label = $derived(capitalize(stripped))}
          <li class="grid content-start gap-1.5">
            <p class="text-sm font-semibold text-pretty">
              {#if race.path == null}
                {label}
              {:else}
                <Preview
                  class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                  path={race.path}>{label}</Preview
                >
              {/if}
            </p>
            {#if race.isPartyless}
              <p
                class="font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
              >
                {m.record_seats_filled({ count: race.contested })}
              </p>
            {:else if race.results.length > 1}
              <div
                class="flex overflow-hidden rounded-xs bg-muted block-2"
                aria-hidden="true"
              >
                {#each race.results as row (row.key)}
                  <span
                    class="block-full"
                    style:inline-size="{(isSeated
                      ? (row.seats ?? 0) / race.contested
                      : row.share) * 100}%"
                    style:background-color={swatch(row.color, row.key)}
                  ></span>
                {/each}
              </div>
            {/if}
            {#if !race.isPartyless}
              <ul class="grid gap-0.5 text-sm">
                {#each race.results.slice(0, 2) as row (row.key)}
                  <li
                    class="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3"
                  >
                    <Name
                      class="truncate min-inline-0"
                      label={row.label}
                      color={swatch(row.color, row.key)}
                      person={row.person}
                      party={row.party}
                    />
                    <span class="font-figures text-[0.8125rem] tabular-nums"
                      >{isSeated
                        ? m.polity_seats({
                            seats: count(row.seats ?? 0),
                            size: count(race.contested),
                          })
                        : race.results.length === 1
                          ? m.map_unopposed()
                          : percent(row.share)}</span
                    >
                  </li>
                {/each}
              </ul>
            {/if}
            {#if race.first != null || race.pending != null}
              <p
                class="flex flex-wrap gap-x-3 text-[0.8125rem] text-muted-foreground"
              >
                {#if race.first != null}
                  <Preview
                    class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                    path={race.first}>{m.round_first()}</Preview
                  >
                {/if}
                {#if race.pending != null}
                  <span
                    >{(race.pending.isGeneral
                      ? m.race_next_general
                      : m.race_next_runoff)({
                      date: date(race.pending.date),
                    })}</span
                  >
                {/if}
              </p>
            {/if}
          </li>
        {/each}
      </ul>
      {#if polity.latest.races.length > 8}
        <button
          type="button"
          class="justify-self-start rounded-sm border border-input bg-card px-2.5 text-[0.8125rem] font-semibold keycap block-7 hover:bg-secondary pointer-coarse:block-10"
          aria-expanded={isAllRaces}
          onclick={() => (isAllRaces = !isAllRaces)}
          >{isAllRaces
            ? m.regions_fewer()
            : m.regions_more({
                count: count(polity.latest.races.length),
              })}</button
        >
      {/if}
    {/if}
  </section>
{/if}

{#if !isNational && !["sovereign_state", "supranational", "federal_unit"].includes(polity.kind)}
  <Holders {id} />
{/if}

{#if isState}
  {#if polity.places.total > 0}
    {@render places()}
  {/if}
  {#if largest.length > 0}
    <section
      class="col-span-12 grid content-start gap-2.5 bg-card px-3.5 py-3 lg:col-span-6"
      aria-labelledby="{uid}-largest"
    >
      <h2 id="{uid}-largest" class="text-[0.8125rem] font-bold">
        {m.polity_largest_cities()}
      </h2>
      <ol class="grid text-sm">
        {#each largest as child, index (index)}
          <li
            class="grid grid-cols-[1.5rem_minmax(0,1fr)_auto] items-baseline gap-x-2 border-be border-border/60 py-1 last:border-be-0 pointer-coarse:py-2"
          >
            <span
              class="font-figures text-xs text-muted-foreground tabular-nums"
              >{index + 1}</span
            >
            {#if child.path == null}
              <span class="truncate">{child.name}</span>
            {:else}
              <Preview class="truncate hover:highlighter" path={child.path}
                >{child.name}</Preview
              >
            {/if}
            {#if child.elections > 0}
              <span class="text-xs text-muted-foreground tabular-nums"
                >{m.home_elections({ count: child.elections })}</span
              >
            {/if}
          </li>
        {/each}
      </ol>
    </section>
  {/if}
  <Offices {id} place={polity.name} />
  {#if polity.holdings.length > 0}
    <section
      class="col-span-12 grid content-start gap-2.5 bg-card px-3.5 py-3"
      aria-labelledby="{uid}-holdings"
    >
      <div class="grid gap-0.5">
        <h2 id="{uid}-holdings" class="text-[0.8125rem] font-bold">
          {m.polity_holdings_title()}
        </h2>
        <p
          class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
        >
          {m.polity_holdings_lede({ place: polity.name })}
        </p>
      </div>
      <dl
        class="grid grid-cols-[repeat(auto-fit,minmax(min(100%,10rem),1fr))] gap-x-6 gap-y-2"
      >
        {#each polity.holdings as row (row.level)}
          <div class="grid gap-1">
            <dt class="text-[0.8125rem] text-muted-foreground">
              {GROUPS[row.level]?.() ?? row.level}
            </dt>
            <dd class="font-figures text-xl font-[760] tabular-nums">
              {percent(row.covered / row.population, 0)}
            </dd>
            <dd
              class="overflow-hidden rounded-xs bg-muted block-1.5"
              aria-hidden="true"
            >
              <span
                class="block bg-foreground block-full"
                style:inline-size="{(row.covered / row.population) * 100}%"
              ></span>
            </dd>
          </div>
        {/each}
      </dl>
      <a
        class="justify-self-start text-[0.8125rem] font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
        href={resolve("/coverage/[cc]", { cc: "us" })}
        >{m.polity_holdings_link()}</a
      >
    </section>
  {/if}
{/if}

{#if isLocal}
  <Offices {id} place={polity.name} />
  {#if shared != null}
    <section
      class="col-span-12 grid gap-1 bg-card px-3.5 pbs-4 pbe-1"
      aria-labelledby="{uid}-versus"
    >
      <h2
        id="{uid}-versus"
        class="text-[clamp(1.5rem,2.4vw,2rem)]/tight font-[760] tracking-[-0.015em]"
      >
        {m.polity_versus_title({ place: polity.name })}
      </h2>
      <p class="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-[0.9375rem]">
        <span class="text-pretty text-muted-foreground"
          >{m.polity_versus_lede({
            place: polity.name,
            parent: versus.data?.places[1]?.name ?? above,
          })}</span
        >
        <a
          class="text-[0.8125rem] font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
          href={resolve(`/compare?a=${id}&b=${polity.parent ?? ""}`)}
          rel="nofollow"
          >{m.polity_versus_all({
            place: polity.name,
            parent: versus.data?.places[1]?.name ?? above,
          })}</a
        >
      </p>
    </section>
    <Versus data={shared} />
  {/if}
  {@render inPlace()}
{/if}

{#snippet recorded(found: Awaited<typeof polity.record>)}
  {#if found != null}
    <div class="col-span-12 grid">
      <Island part={found} ssr={false} when="visible">
        {#snippet children(record)}
          <Timeline {id} {record} isExpected={isSeries} />
        {/snippet}
      </Island>
    </div>
  {/if}
{/snippet}

{#if isSeries}
  <Await promise={polity.record} name="polity.record" reserve="24rem">
    {#snippet children(found)}
      {@render recorded(found)}
    {/snippet}
  </Await>
  <Await
    promise={import("./system.svelte")}
    name="polity.system"
    reserve="19rem"
  >
    {#snippet children(system)}
      <system.default {id} />
    {/snippet}
  </Await>
{:else}
  {#await polity.record then found}
    {@render recorded(found)}
  {/await}
{/if}

{#if polity.calendar.count > 0 || polity.results.length === 0}
  <section
    class={cn("col-span-12 grid content-start gap-2.5 bg-card px-3.5 py-3", {
      "lg:col-span-8": polity.places.total > 0 && !isState,
      "max-lg:order-1": isLocal && polity.places.total > 0,
    })}
    aria-labelledby="{uid}-elections"
  >
    <Island part={polity.elections}>
      {#snippet children(
        elections: NonNullable<typeof polity.elections.loaded>["value"],
      )}
        <Elections {elections} place={polity.name} heading="{uid}-elections" />
      {/snippet}
    </Island>
  </section>
{/if}

{#if !isLocal}
  {@render inPlace()}
{/if}

{#if polity.places.total > 0 && !isState}
  {@render places()}
{/if}

{#if polity.memberships.length > 0}
  <section
    class="col-span-12 grid content-start gap-2.5 bg-card px-3.5 py-3 lg:col-span-4"
    aria-labelledby="{uid}-memberships"
  >
    {#each memberGroups as [heading, rows], index (heading)}
      <h2
        id={index === 0 ? `${uid}-memberships` : undefined}
        class="text-[0.8125rem] font-bold"
      >
        {heading}
      </h2>
      <ul class="grid text-sm">
        {#each rows as row (row.name)}
          <li
            class="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3 border-be border-border/60 py-1 last:border-be-0"
          >
            {#if row.path == null}
              <span class="truncate">{row.name}</span>
            {:else}
              <Preview class="truncate hover:highlighter" path={row.path}
                >{row.name}</Preview
              >
            {/if}
            {#if row.isPartial}
              <span class="text-xs text-muted-foreground"
                >{m.polity_member_partial()}</span
              >
            {/if}
          </li>
        {/each}
      </ul>
    {/each}
  </section>
{/if}

{#if isNational}
  <Known {id} />
{/if}

{#snippet places()}
  <section
    class={cn("col-span-12 grid content-start gap-2.5 bg-card px-3.5 py-3", {
      "lg:col-span-4": !isState,
      "lg:col-span-6": isState,
    })}
    aria-labelledby="{uid}-places"
  >
    <div class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
      <h2 id="{uid}-places" class="text-[0.8125rem] font-bold">
        {kinds.length === 2
          ? (KINDS[kinds[1] ?? ""]?.() ?? m.polity_subdivisions())
          : polity.kind === "municipality"
            ? m.polity_districts()
            : m.polity_subdivisions()}
      </h2>
      {#if kinds.length > 2}
        <Segmented
          options={kindOptions}
          value={kind}
          label={m.polity_kind_label()}
          onValueChange={(next: string) => (picked = next)}
        />
      {/if}
    </div>
    {#if polity.places.total > 12}
      <input
        class="rounded-sm border border-input bg-card px-2.5 text-sm block-8 placeholder:text-muted-foreground"
        type="search"
        placeholder={m.places_filter()}
        aria-label={m.places_filter()}
        bind:value={query}
      />
    {/if}
    {#if children.length === 0}
      <p class="text-sm text-muted-foreground">
        {m.places_filter_empty({ query })}
      </p>
    {:else}
      <ul class="grid text-sm" {@attach placeRows.anchor}>
        {#if placeRows.before > 0}
          <li aria-hidden="true" style:block-size="{placeRows.before}px"></li>
        {/if}
        {#each placeRows.entries as { value: child, index, key } (key)}
          <li
            {@attach placeRows.measure(index)}
            class="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3 border-be border-border/60 py-1 last:border-be-0"
          >
            {#if child.path == null}
              <span class="truncate">{child.name}</span>
            {:else}
              <Preview class="truncate hover:highlighter" path={child.path}
                >{child.name}</Preview
              >
            {/if}
            {#if child.elections > 0}
              <span class="text-xs text-muted-foreground tabular-nums"
                >{m.home_elections({
                  count: child.elections,
                })}{#if child.first != null && child.last != null}<span
                    class="ms-2 font-figures text-[0.6875rem]"
                    >{child.first === child.last
                      ? child.first
                      : m.polity_span({
                          first: String(child.first),
                          last: String(child.last),
                        })}</span
                  >{/if}</span
              >
            {/if}
          </li>
        {/each}
        {#if placeRows.after > 0}
          <li aria-hidden="true" style:block-size="{placeRows.after}px"></li>
        {/if}
      </ul>
      {#if !isAllPlaces && query.trim() === "" && size > 20}
        <button
          type="button"
          class="justify-self-start rounded-sm border border-input bg-card px-2.5 text-[0.8125rem] font-semibold keycap block-7 hover:bg-secondary"
          onclick={() => (isAllPlaces = true)}
          >{m.places_show_more({ count: count(size - 20) })}</button
        >
      {/if}
    {/if}
  </section>
{/snippet}

{#snippet inPlace()}
  {#if polity.results.length > 0}
    <section
      class="col-span-12 grid content-start gap-2.5 bg-card px-3.5 py-3"
      aria-labelledby="{uid}-results"
    >
      <div class="grid gap-0.5">
        <h2 id="{uid}-results" class="text-[0.8125rem] font-bold">
          {m.polity_results_title({ place: polity.name })}
        </h2>
        {#if sourced != null}
          <p class="text-[0.8125rem] text-muted-foreground">
            {(sourced.isMixed
              ? m.polity_results_sourced_most
              : m.polity_results_sourced_one)({
              place: polity.name,
              publisher: sourced.usual,
            })}
          </p>
        {/if}
      </div>
      <ol class="grid">
        {#each results as group (group.date)}
          <li
            class="grid items-baseline gap-x-3 gap-y-1.5 border-be border-border/60 py-2 last:border-be-0 sm:grid-cols-[4.5rem_minmax(0,1fr)]"
          >
            <time
              class="font-figures text-[0.9375rem] tracking-[-0.02em] tabular-nums"
              datetime={group.date}>{group.year ?? ""}</time
            >
            {const common = $derived(
              group.races.every(
                (race) =>
                  race.source != null &&
                  race.source !== sourced?.usual &&
                  race.source === group.races[0]?.source,
              )
                ? (group.races[0]?.source ?? null)
                : null,
            )}
            <ul class="grid gap-2">
              {#if common != null}
                <li class="text-xs text-muted-foreground">
                  {m.polity_results_source({ publisher: common })}
                </li>
              {/if}
              {#each opened.has(group.date) ? group.races : group.races.slice(0, 8) as race (race.id)}
                {const leader = $derived(race.leaders[0])}
                {const runner = $derived(race.leaders[1])}
                <li
                  class="grid items-center gap-x-4 gap-y-1 text-sm sm:grid-cols-[minmax(0,1fr)_6rem_minmax(0,15rem)]"
                >
                  <div class="grid gap-0.5">
                    <Preview
                      class="text-pretty first-letter:uppercase hover:highlighter"
                      path={race.path}
                      >{group.year != null &&
                      race.name.startsWith(`${group.year} `)
                        ? race.name.slice(String(group.year).length + 1)
                        : race.name}</Preview
                    >
                    {#if common == null && race.source != null && race.source !== sourced?.usual}
                      <span class="text-xs text-muted-foreground"
                        >{m.polity_results_source({
                          publisher: race.source,
                        })}</span
                      >
                    {/if}
                  </div>
                  <Bar
                    class="max-sm:hidden"
                    parts={race.leaders.map((row) => ({
                      ...row,
                      color: swatch(row.color, row.key),
                      value: row.share,
                    }))}
                    total={1}
                    isCount={false}
                    isSlim
                  />
                  <div
                    class="grid gap-0.5 text-[0.8125rem] pointer-coarse:gap-2"
                  >
                    {#each [leader, runner] as row, index (index)}
                      {#if row != null}
                        <span
                          class={cn(
                            "grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-3",
                            { "text-muted-foreground": index > 0 },
                          )}
                        >
                          <Name
                            class="truncate min-inline-0"
                            label={row.label}
                            color={swatch(row.color, row.key)}
                            person={row.person}
                            party={row.party}
                          />
                          <span class="font-figures text-xs tabular-nums"
                            >{percent(row.share)}</span
                          >
                        </span>
                      {/if}
                    {/each}
                  </div>
                </li>
              {/each}
            </ul>
            {#if !opened.has(group.date) && group.races.length > 8}
              <button
                type="button"
                class="justify-self-start rounded-sm border border-input bg-card px-2.5 text-[0.8125rem] font-semibold keycap block-7 hover:bg-secondary sm:col-start-2"
                onclick={() => opened.add(group.date)}
                >{m.places_show_all({
                  count: count(group.races.length),
                })}</button
              >
            {/if}
          </li>
        {/each}
      </ol>
      {#if polity.results.length < polity.dates}
        <button
          type="button"
          class="justify-self-start rounded-sm border border-input bg-card px-2.5 text-[0.8125rem] font-semibold keycap block-7 hover:bg-secondary"
          aria-expanded={isAllYears}
          onclick={() => (isAllYears = !isAllYears)}
          >{isAllYears
            ? m.polity_results_fewer()
            : m.polity_results_more({ count: String(polity.dates) })}</button
        >
      {/if}
    </section>
  {/if}
{/snippet}
