<script lang="ts">
  import { invalidateAll } from "$app/navigation";
  import { page as current } from "$app/state";
  import { onMount } from "svelte";
  import Districts from "#lib/components/live/tally/districts.svelte";
  import LastSeats from "#lib/components/live/tally/last-seats.svelte";
  import PartyTable from "#lib/components/live/tally/party-table.svelte";
  import ProvinceMap from "#lib/components/live/tally/province-map.svelte";
  import SeatBar from "#lib/components/live/tally/seat-bar.svelte";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import { count, percent, points } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { getLocale } from "#lib/paraglide/runtime.js";
  import type { PageProps } from "./$types";

  const { data }: PageProps = $props();

  const board = $derived(data.page);
  const locale = $derived(getLocale());
  const place = $derived(
    new Intl.DisplayNames([locale], { type: "region" }).of(
      board.election.polity.toUpperCase(),
    ) ?? board.election.polity.toUpperCase(),
  );
  const date = $derived(
    new Intl.DateTimeFormat(locale, {
      dateStyle: "long",
      timeZone: "UTC",
    }).format(new Date(`${board.election.date}T12:00:00Z`)),
  );
  const clock = $derived(
    new Intl.DateTimeFormat(locale, {
      timeStyle: "short",
      timeZone: board.election.timeZone,
    }),
  );
  const heading = $derived(m.tally_title({ place }));
  const title = $derived(
    board.chamber.key === board.chambers[0]?.key
      ? heading
      : `${heading} · ${board.chamber.name}`,
  );
  const description = $derived(m.tally_meta_description({ place, date }));
  const canonical = $derived(`${current.url.origin}/live/${board.path}`);
  const updated = $derived(
    board.asOf == null ? null : new Date(board.asOf).toISOString(),
  );
  const image = $derived(
    `${current.url.origin}/og/live/${board.path}.png${updated == null ? "" : `?v=${encodeURIComponent(updated)}`}`,
  );
  const alt = $derived(m.tally_og_alt({ chamber: board.chamber.name, place }));
  const jsonld = $derived(
    JSON.stringify({
      "@context": "https://schema.org",
      "@type": "Dataset",
      name: title,
      description,
      url: canonical,
      isAccessibleForFree: true,
      creator: {
        "@type": "Organization",
        name: m.wordmark(),
        url: current.url.origin,
      },
      temporalCoverage: board.election.date,
      dateModified: updated ?? undefined,
      image,
      distribution: [
        ["application/json", "json"],
        ["text/markdown", "md"],
      ].map(([type, suffix]) => ({
        "@type": "DataDownload",
        encodingFormat: type,
        contentUrl: `${canonical}.${suffix}`,
      })),
    })
      .replaceAll("<", String.raw`\u003c`)
      .replaceAll("&", String.raw`\u0026`),
  );
  const progress = $derived(board.progress);
  const hasCount = $derived((progress?.votes ?? 0) > 0);
  const isLists = $derived(board.chamber.by === "lists");
  const previousYear = $derived(
    progress?.previousElection == null
      ? null
      : `20${progress.previousElection.split("-")[1] ?? ""}`,
  );

  function share(value: number | null) {
    return value == null ? "–" : percent(value / 100, 2);
  }

  onMount(() => {
    const timer = setInterval(() => {
      void invalidateAll();
    }, 30_000);
    return () => clearInterval(timer);
  });
</script>

<svelte:head>
  <title>{title} | {m.wordmark()}</title>
  <meta name="description" content={description} />
  <meta
    name="robots"
    content="index, follow, max-image-preview:large, max-snippet:-1"
  />
  <link rel="canonical" href={canonical} />
  <link rel="alternate" type="text/markdown" href="{canonical}.md" />
  <link rel="alternate" type="application/json" href="{canonical}.json" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content={m.wordmark()} />
  <meta property="og:locale" content="en_US" />
  <meta property="og:title" content={title} />
  <meta property="og:description" content={description} />
  <meta property="og:url" content={canonical} />
  <meta property="og:image" content={image} />
  <meta property="og:image:secure_url" content={image} />
  <meta property="og:image:type" content="image/png" />
  <meta property="og:image:width" content="2400" />
  <meta property="og:image:height" content="1260" />
  <meta property="og:image:alt" content={alt} />
  {#if updated != null}
    <meta property="og:updated_time" content={updated} />
  {/if}
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content={title} />
  <meta name="twitter:description" content={description} />
  <meta name="twitter:image" content={image} />
  <meta name="twitter:image:alt" content={alt} />
  <svelte:element this={"script"} type="application/ld+json"
    >{jsonld}</svelte:element
  >
</svelte:head>

<main class="mx-auto grid gap-10 px-4 pbs-6 pbe-16 max-inline-6xl">
  <header class="grid gap-4">
    <div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div class="grid gap-1.5">
        <h1 class="heading text-[clamp(1.75rem,1.4rem+1.4vw,2.5rem)]!">
          {heading}
        </h1>
        <p class="text-sm text-muted-foreground">
          {m.tally_dateline({ date })}
          {#if board.fetchedAt != null}
            {m.tally_updated_in({
              time: clock.format(new Date(board.fetchedAt)),
            })}
          {/if}
          <a
            href={board.election.url}
            class="underline underline-offset-2"
            rel="external noopener"
            >{m.tally_source({ publisher: board.election.publisher })}</a
          >
        </p>
      </div>
      <Segmented
        label={m.tally_chamber()}
        value={board.chamber.key}
        options={board.chambers.map((chamber) => ({
          value: chamber.key,
          label: chamber.name,
          count: count(chamber.seats),
          href: `/live/${chamber.path}`,
        }))}
      />
    </div>
    {#if board.isShown && hasCount && progress != null}
      <div class="grid gap-2">
        <div
          class="overflow-hidden rounded-full bg-muted block-1.5"
          aria-hidden="true"
        >
          <div
            class="rounded-full bg-foreground transition-[inline-size] duration-700 block-1.5 motion-reduce:transition-none"
            style:inline-size="{Math.min(100, progress.counted ?? 0)}%"
          ></div>
        </div>
        <dl
          class="flex flex-wrap items-baseline gap-x-8 gap-y-2 text-sm tabular-nums"
        >
          <div class="flex items-baseline gap-2">
            <dt class="sr-only">{m.tally_counted()}</dt>
            <dd class="font-figures text-2xl font-[760]">
              {share(progress.counted)}
            </dd>
            {#if progress.tables != null && progress.tablesCounted != null}
              <dd class="text-muted-foreground">
                {m.tally_tables_counted({
                  counted: count(progress.tablesCounted),
                  total: count(progress.tables),
                })}
              </dd>
            {/if}
          </div>
          <div class="flex items-baseline gap-2">
            <dt class="text-muted-foreground">{m.tally_turnout()}</dt>
            <dd class="font-figures text-lg font-semibold">
              {share(progress.turnout)}
            </dd>
            {#if progress.previousTurnout != null && progress.turnout != null && previousYear != null}
              <dd class="font-figures text-muted-foreground">
                {m.tally_turnout_change({
                  change: points(
                    (progress.turnout - progress.previousTurnout) / 100,
                    1,
                  ),
                  year: previousYear,
                })}
              </dd>
            {/if}
          </div>
          <div class="flex items-baseline gap-2">
            <dt class="text-muted-foreground">{m.tally_votes()}</dt>
            <dd class="font-figures font-semibold">
              {count(progress.votes ?? 0)}
            </dd>
          </div>
          <div class="flex items-baseline gap-2 max-sm:hidden">
            <dt class="text-muted-foreground">{m.tally_blank()}</dt>
            <dd class="font-figures">{count(progress.blank ?? 0)}</dd>
          </div>
          <div class="flex items-baseline gap-2 max-sm:hidden">
            <dt class="text-muted-foreground">{m.tally_null()}</dt>
            <dd class="font-figures">{count(progress.null ?? 0)}</dd>
          </div>
        </dl>
      </div>
    {/if}
  </header>

  {#if !board.isShown}
    <p class="text-lg">{m.tally_paused()}</p>
  {:else if !hasCount || progress == null}
    <p class="text-lg">
      {m.tally_waiting({ time: clock.format(new Date(board.election.closes)) })}
    </p>
  {:else}
    <section class="grid gap-3" aria-labelledby="seats">
      <h2 id="seats" class="heading">{m.tally_seats_title()}</h2>
      <SeatBar
        parties={board.parties}
        total={board.chamber.seats}
        year={previousYear}
        hasMajority={isLists}
      />
      <p
        class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-3xl"
      >
        {isLists ? m.tally_seats_note() : m.tally_seats_note_senate()}
        {#if board.mismatches.length > 0}
          {m.tally_mismatch({ count: count(board.mismatches.length) })}
        {:else}
          {m.tally_engine_agrees()}
        {/if}
      </p>
    </section>

    <section class="grid gap-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div class="grid content-start gap-3">
        <h2 class="heading">{m.tally_parties_title()}</h2>
        <PartyTable
          parties={board.parties}
          year={previousYear}
          hasVotes={isLists}
        />
      </div>
      {#if board.election.map != null && isLists}
        <div class="grid content-start gap-3">
          <h2 class="heading">{m.tally_map_title()}</h2>
          <ProvinceMap
            map={board.election.map}
            districts={board.districts}
            label={m.tally_map_title()}
          />
        </div>
      {/if}
    </section>

    <section class="grid gap-3" aria-labelledby="close">
      <h2 id="close" class="heading">{m.tally_close_title()}</h2>
      <p
        class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-3xl"
      >
        {isLists ? m.tally_close_note() : m.tally_close_note_senate()}
      </p>
      <LastSeats districts={board.districts} />
    </section>

    <section class="grid gap-3" aria-labelledby="districts">
      <h2 id="districts" class="heading">{m.tally_districts()}</h2>
      <Districts districts={board.districts} year={previousYear} {isLists} />
    </section>
  {/if}
</main>
