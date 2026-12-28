<script lang="ts">
  import CopyIcon from "@lucide/svelte/icons/copy";
  import { toast } from "svelte-sonner";
  import { SvelteSet } from "svelte/reactivity";
  import type { Release, ReleaseRow } from "#lib/server/downloads.js";
  import { copy } from "#lib/clipboard.js";
  import CiteBody from "#lib/components/cite-body.svelte";
  import ShareImage from "#lib/components/share-image.svelte";
  import { Button } from "#lib/components/ui/button/index.js";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import {
    bytes,
    changeLabel,
    channelLabel,
    compact,
    contestLabel,
    countryName,
    dataset,
    describe,
    electionLabel,
    formulaLabel,
    latestUrl,
    measureLabel,
    questionLabel,
    quickstart,
    sectionLabel,
    sharedLabel,
    sizes,
    span,
    stageLabel,
    tag,
    tierLabel,
    tierNote,
    TOTAL_ORDER,
    totalLabel,
  } from "#lib/downloads.js";
  import { count, date } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { moment, REPOSITORY } from "#lib/site.js";
  import { cn } from "#lib/utils.js";
  import Builder from "./builder.svelte";
  import Changes from "./changes.svelte";
  import Countries from "./countries.svelte";
  import Gaps from "./gaps.svelte";
  import Tables from "./tables.svelte";

  const {
    origin,
    releases,
    release,
    isIndex,
  }: {
    origin: string;
    releases: Array<ReleaseRow>;
    release: Release | null;
    isIndex: boolean;
  } = $props();

  const path = $derived(
    isIndex || release == null ? "/downloads" : `/downloads/${release.calver}`,
  );
  const canonical = $derived(`${origin}${path}`);
  const title = $derived(
    release == null
      ? m.downloads_title()
      : m.downloads_release_title({ version: release.calver }),
  );
  const description = $derived(
    release == null ? m.downloads_lede() : describe(release),
  );
  const summary = $derived(release?.summary ?? null);
  const previous = $derived(release?.previous ?? null);
  const end = $derived(
    Number(summary?.span.last?.slice(0, 4) ?? new Date().getUTCFullYear()),
  );
  const jsonld = $derived(
    release == null
      ? null
      : JSON.stringify(
          dataset({ origin, url: canonical, release, isSeries: isIndex }),
        )
          .replaceAll("<", String.raw`\u003c`)
          .replaceAll("&", String.raw`\u0026`),
  );
  const totals = $derived(
    summary == null
      ? []
      : TOTAL_ORDER.flatMap((key) => {
          const value = summary.totals[key];
          if (value == null) {
            return [];
          }
          const before = previous?.totals?.[key];
          return [
            { key, value, delta: before == null ? null : value - before },
          ];
        }),
  );
  const overview = $derived(
    (
      [
        ["results", ["results", "result_sets", "reporting_units"]],
        ["elections", ["elections", "contests", "candidacies", "tenures"]],
        ["people", ["people", "parties"]],
        ["geography", ["polities", "shapes"]],
        ["provenance", ["sources", "changesets"]],
      ] as const
    ).flatMap(([section, keys]) => {
      const rows = keys.flatMap((key) =>
        totals.filter((total) => total.key === key),
      );
      return rows.length === 0 ? [] : [{ section, rows }];
    }),
  );
  const strip = $derived.by(() => {
    const rows = (summary?.countries ?? [])
      .filter((country) => country.results > 0)
      .toSorted((a, b) => b.results - a.results);
    let all = 0;
    for (const row of rows) {
      all += row.results;
    }
    const shown = rows.slice(0, 9);
    let rest = all;
    for (const row of shown) {
      rest -= row.results;
    }
    return {
      all,
      others: rows.length - shown.length,
      rest,
      rows: shown.map((row) => ({
        code: row.code,
        label: countryName(row.code, row.name),
        results: row.results,
        share: all === 0 ? 0 : row.results / all,
      })),
    };
  });
  const breakdowns = $derived(
    summary == null
      ? []
      : [
          {
            key: "contest-kinds",
            title: m.downloads_contest_kinds(),
            rows: summary.contest_kinds.map((row) => ({
              key: row.kind,
              label: contestLabel(row.kind),
              value: row.count,
            })),
          },
          {
            key: "election-kinds",
            title: m.downloads_election_kinds(),
            rows: summary.election_kinds.map((row) => ({
              key: row.kind,
              label: electionLabel(row.kind),
              value: row.count,
            })),
          },
          {
            key: "formulas",
            title: m.downloads_formulas(),
            rows: summary.formulas.map((row) => ({
              key: row.formula,
              label: formulaLabel(row.formula),
              value: row.contests,
            })),
          },
          {
            key: "questions",
            title: m.downloads_questions(),
            rows: summary.ballot_questions.map((row) => ({
              key: row.type,
              label: questionLabel(row.type),
              value: row.count,
            })),
          },
          {
            key: "stages",
            title: m.downloads_stages(),
            rows: summary.stages.map((row) => ({
              key: row.stage,
              label: stageLabel(row.stage),
              value: row.count,
            })),
          },
          {
            key: "measures",
            title: m.downloads_measures(),
            rows: summary.measures.map((row) => ({
              key: row.code,
              label: measureLabel(row.code),
              value: row.rows,
            })),
          },
          {
            key: "channels",
            title: m.downloads_channels(),
            rows: summary.channels
              .filter((row) => row.code !== "all")
              .map((row) => ({
                key: row.code,
                label: channelLabel(row.code),
                value: row.rows,
              })),
          },
        ].filter((panel) => panel.rows.length > 0),
  );
  const shapes = $derived.by(() => {
    const byCountry = new Map<
      string,
      {
        code: string;
        label: string;
        total: number;
        rows: NonNullable<typeof summary>["shapes"];
      }
    >();
    for (const shape of summary?.shapes ?? []) {
      const code = shape.country ?? "WORLD";
      const entry = byCountry.get(code) ?? {
        code,
        label: countryName(code),
        total: 0,
        rows: [],
      };
      entry.rows.push(shape);
      entry.total += shape.shapes;
      byCountry.set(code, entry);
    }
    return [...byCountry.values()]
      .map((entry) => ({
        ...entry,
        rows: entry.rows.toSorted((a, b) => b.shapes - a.shapes),
      }))
      .toSorted((a, b) => a.label.localeCompare(b.label));
  });
  const tierCounts = $derived.by(() => {
    const found = new Map<number, number>();
    const listed = new Set(
      (summary?.countries ?? []).map((country) => country.code),
    );
    for (const polity of release?.polities ?? []) {
      if (listed.has(polity.code.toUpperCase())) {
        found.set(polity.tier, (found.get(polity.tier) ?? 0) + 1);
      }
    }
    return [...found]
      .map(([tier, value]) => ({ tier, value }))
      .toSorted((a, b) => b.tier - a.tier);
  });
  const bundles = $derived(release == null ? null : sizes(release.files));
  const steps = $derived(release == null ? [] : quickstart(release.calver));
  const sample = $derived(
    release?.files.find((file) => file.file.endsWith(".parquet"))?.file ??
      "manifest.json",
  );
  const pipelines = $derived(
    (release?.manifestChanges?.pipelines ?? []).toSorted(
      (a, b) => b.result_sets - a.result_sets || b.changesets - a.changesets,
    ),
  );
  const sections = $derived(
    [
      {
        id: "overview",
        label: m.downloads_overview(),
        isShown: totals.length > 0,
      },
      { id: "build", label: m.downloads_build_title(), isShown: true },
      {
        id: "countries",
        label: m.downloads_countries(),
        isShown: (summary?.countries.length ?? 0) > 0,
      },
      {
        id: "levels",
        label: m.downloads_levels_title(),
        isShown: breakdowns.length > 0 || shapes.length > 0,
      },
      { id: "tables", label: m.downloads_dictionary(), isShown: true },
      {
        id: "gaps",
        label: m.downloads_gaps(),
        isShown: (release?.gaps?.rows ?? 0) > 0,
      },
      { id: "changes", label: m.downloads_changes(), isShown: true },
      { id: "use", label: m.downloads_quickstart(), isShown: true },
      { id: "licenses", label: m.downloads_licenses(), isShown: true },
      { id: "cite", label: m.downloads_cite(), isShown: true },
      {
        id: "releases",
        label: m.downloads_releases(),
        isShown: releases.length > 1,
      },
    ].filter((section) => section.isShown),
  );

  const chosen = new SvelteSet<string>();
  let language = $state<"duckdb" | "python" | "r">("duckdb");

  const snippets = $derived({
    python: `import duckdb\n\ncon = duckdb.connect()\ncon.execute(open("electionsarchive.sql").read())\ncon.sql("""\n  select r.measure, sum(r.value) as total\n  from results r\n  group by all\n  order by total desc\n""").show()`,
    r: `library(duckdb)\n\ncon <- dbConnect(duckdb())\ndbExecute(con, paste(readLines("electionsarchive.sql"), collapse = "\\n"))\ndbGetQuery(con, "select measure, count(*) from results group by all")`,
  });

  const signed = (value: number) =>
    `${value > 0 ? "+" : "−"}${count(Math.abs(value))}`;

  function copyText(text: string) {
    void copy(text).then(() => toast.success(m.downloads_copied()));
  }

  function pickCountry(code: string) {
    chosen.clear();
    chosen.add(code);
    document
      .getElementById("build")
      ?.scrollIntoView({
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto"
          : "smooth",
      });
  }

  function top(rows: Array<{ key: string; label: string; value: number }>) {
    const sorted = rows.toSorted((a, b) => b.value - a.value);
    if (sorted.length <= 8) {
      return sorted;
    }
    let other = 0;
    for (const row of sorted.slice(7)) {
      other += row.value;
    }
    return [
      ...sorted.slice(0, 7),
      { key: "__other", label: m.downloads_other(), value: other },
    ];
  }
</script>

<svelte:head>
  <title>{title} | {m.wordmark()}</title>
  <meta name="description" content={description} />
  <link rel="canonical" href={canonical} />
  <link rel="alternate" type="text/markdown" href="{canonical}.md" />
  <link rel="alternate" type="application/json" href="{canonical}.json" />
  <meta property="og:type" content="website" />
  <meta property="og:title" content={title} />
  <meta property="og:description" content={description} />
  <meta property="og:url" content={canonical} />
  <meta name="twitter:title" content={title} />
  <meta name="twitter:description" content={description} />
  {#if jsonld != null}
    <svelte:element this={"script"} type="application/ld+json"
      >{jsonld}</svelte:element
    >
  {/if}
</svelte:head>

<ShareImage
  src="{origin}/og{path}.png"
  alt={m.downloads_share_alt({ title })}
/>

{#snippet code(text: string, label: string)}
  <div
    class="grid grid-cols-[minmax(0,1fr)_auto] items-start rounded-sm border border-border bg-secondary"
  >
    <pre
      class="overflow-x-auto px-3 py-2.5 font-figures text-[0.8125rem] leading-relaxed">{text}</pre>
    <Button
      variant="ghost"
      size="sm"
      class="m-1"
      aria-label="{m.downloads_copy()}: {label}"
      onclick={() => copyText(text)}
    >
      <CopyIcon />{m.downloads_copy()}
    </Button>
  </div>
{/snippet}

{#snippet delta(value: number | null)}
  {#if value != null && value !== 0 && previous != null}
    <span
      class="font-figures text-[0.75rem] text-muted-foreground tabular-nums"
      title={m.downloads_delta_title({ version: previous.calver })}
      >{signed(value)}<span class="sr-only">
        {m.downloads_delta_title({ version: previous.calver })}</span
      ></span
    >
  {/if}
{/snippet}

{#snippet heading(id: string, text: string, lede: string | null)}
  <div class="grid gap-2">
    <h2 id="{id}-title" class="heading">{text}</h2>
    {#if lede != null}
      <p
        class="font-serif text-[0.9375rem] leading-relaxed text-pretty text-muted-foreground max-inline-[64ch]"
      >
        {lede}
      </p>
    {/if}
  </div>
{/snippet}

<main class="mx-auto grid gap-10 px-4 pbs-6 pbe-24 max-inline-6xl max-sm:px-3">
  <header class="grid gap-8 border-be-2 border-foreground pbe-8">
    <div
      class="grid gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]"
    >
      <div class="grid content-start gap-4">
        {#if release != null}
          <p class="flex flex-wrap items-center gap-2 text-[0.8125rem]">
            <span
              class={cn("rounded-[2px] px-1.5 py-0.5 font-semibold", {
                "bg-marker text-[#15171a]": release.build.kind === "rc",
                "bg-foreground text-background": release.build.kind !== "rc",
              })}
              >{release.build.kind === "rc"
                ? m.downloads_kind_rc()
                : m.downloads_kind_stable()}</span
            >
            {#if release.isLatest}
              <span class="text-muted-foreground"
                >{m.downloads_latest_badge()}</span
              >
            {/if}
          </p>
        {/if}
        <h1 class="title max-inline-[18ch]">{title}</h1>
        <p class="font-serif text-lg/relaxed text-pretty max-inline-[60ch]">
          {description}
        </p>
        {#if release != null}
          <div class="grid gap-3 pbs-1">
            <div class="flex flex-wrap gap-2 max-sm:grid max-sm:grid-cols-2">
              <Button href="#build">{m.downloads_get()}</Button>
              <Button
                variant="outline"
                href={tag(release.calver)}
                rel="external">{m.downloads_github()}</Button
              >
            </div>
            <p class="flex flex-wrap gap-x-5 gap-y-1 text-[0.8125rem]">
              <a
                href="{path}.md"
                data-sveltekit-reload
                class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                >{m.downloads_markdown()}</a
              >
              <a
                href="{path}.json"
                data-sveltekit-reload
                class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                >JSON</a
              >
            </p>
          </div>
          {#if !release.isLatest}
            <p class="border-s-[3px] border-marker ps-3 text-sm text-pretty">
              {m.downloads_not_latest({ version: release.latest })}
              <a
                href="/downloads/{release.latest}"
                class="font-semibold underline underline-offset-4"
                >{m.downloads_not_latest_link({ version: release.latest })}</a
              >
            </p>
          {/if}
        {/if}
      </div>

      {#if release != null}
        <dl
          class="grid content-start gap-x-6 text-[0.8125rem] max-lg:sm:grid-cols-2 [&_dd]:truncate [&_dd]:font-figures [&_dd]:tabular-nums [&_dd]:min-inline-0 [&_dt]:text-muted-foreground [&>div]:grid [&>div]:grid-cols-[7.5rem_minmax(0,1fr)] [&>div]:gap-x-3 [&>div]:border-be [&>div]:py-1.5"
        >
          <div>
            <dt>{m.downloads_version()}</dt>
            <dd class="font-semibold">{release.calver}</dd>
          </div>
          <div>
            <dt>{m.downloads_published_label()}</dt>
            <dd>{date(release.created_at.slice(0, 10))}</dd>
          </div>
          <div>
            <dt>{m.downloads_as_of_label()}</dt>
            <dd>{moment(release.upto)}</dd>
          </div>
          <div>
            <dt>{m.downloads_size_label()}</dt>
            <dd>
              {bytes(release.bytes)}
              <span class="text-muted-foreground"
                >{m.downloads_file_count({ count: release.files.length })}</span
              >
            </dd>
          </div>
          {#if previous != null}
            <div>
              <dt>{m.downloads_previous()}</dt>
              <dd>
                <a
                  href="/downloads/{previous.calver}"
                  class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                  >{previous.calver}</a
                >
              </dd>
            </div>
          {/if}
          {#if release.build.format != null}
            <div>
              <dt>{m.downloads_format_version()}</dt>
              <dd>{release.build.format}</dd>
            </div>
          {/if}
          {#if release.build.commit != null}
            <div>
              <dt>{m.downloads_commit()}</dt>
              <dd>
                <a
                  href="{REPOSITORY}/commit/{release.build.commit}"
                  rel="external"
                  class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                  >{release.build.commit.slice(0, 10)}</a
                >
              </dd>
            </div>
          {/if}
          {#if release.build.watermark != null}
            <div>
              <dt>{m.downloads_watermark()}</dt>
              <dd class="truncate" title={release.build.watermark}>
                {release.build.watermark.slice(0, 13)}
              </dd>
            </div>
          {/if}
          {#if release.doi != null}
            <div>
              <dt>DOI</dt>
              <dd>
                <a
                  href="https://doi.org/{release.doi}"
                  rel="external"
                  class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                  >{release.doi}</a
                >
              </dd>
            </div>
          {/if}
        </dl>
      {/if}
    </div>

    {#if strip.rows.length > 0}
      <figure class="grid gap-2">
        <figcaption
          class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 text-[0.8125rem]"
        >
          <span class="font-semibold"
            >{m.downloads_strip_title({ count: count(strip.all) })}</span
          >
          <span class="text-muted-foreground">{m.downloads_strip_hint()}</span>
        </figcaption>
        <ul
          class="flex overflow-hidden rounded-[2px] block-12 max-sm:block-10"
          aria-label={m.downloads_strip_title({ count: count(strip.all) })}
        >
          {#each strip.rows as row, index (row.code)}
            <li
              class="grid min-inline-0"
              style:flex-grow={row.share}
              style:flex-basis="0"
            >
              <button
                type="button"
                class={cn(
                  "group relative grid items-end overflow-hidden border-e border-background px-1.5 pbe-1 text-start text-[0.75rem] leading-none text-background transition-[filter] min-inline-0 hover:brightness-125 focus-visible:z-10 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-marker motion-reduce:transition-none",
                  {
                    "bg-foreground": index % 2 === 0,
                    "bg-foreground/85": index % 2 === 1,
                  },
                )}
                title="{row.label}: {count(row.results)}"
                aria-label={m.downloads_strip_pick({
                  country: row.label,
                  count: count(row.results),
                })}
                onclick={() => pickCountry(row.code)}
              >
                {#if row.share > 0.045}
                  <span
                    class={cn("grid gap-0.5 min-inline-0", {
                      "max-sm:hidden": row.share < 0.12,
                    })}
                  >
                    <span class="truncate font-semibold">{row.label}</span>
                    <span class="truncate font-figures tabular-nums opacity-75"
                      >{compact(row.results)}</span
                    >
                  </span>
                {/if}
              </button>
            </li>
          {/each}
          {#if strip.rest > 0}
            <li
              class="grid place-items-end bg-border px-1.5 pbe-1 text-[0.75rem] leading-none text-muted-foreground"
              style:flex-grow={strip.rest / strip.all}
              style:flex-basis="0"
              title={m.downloads_strip_rest({ count: strip.others })}
            >
              {#if strip.rest / strip.all > 0.06}
                <span class="truncate"
                  >{m.downloads_strip_rest({ count: strip.others })}</span
                >
              {/if}
            </li>
          {/if}
        </ul>
      </figure>
    {/if}
  </header>

  {#if release == null}
    <section class="grid gap-3 max-inline-[62ch]" aria-labelledby="empty">
      <h2 id="empty" class="heading">{m.downloads_empty_title()}</h2>
      <p class="text-[0.9375rem] text-pretty text-muted-foreground">
        {m.downloads_empty()}
      </p>
      <p class="flex flex-wrap gap-x-6 gap-y-1 text-sm">
        <a
          href="/api/v1/openapi.json"
          class="font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
          >{m.footer_api()}</a
        >
        <a
          href="/agents"
          class="font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
          >{m.agents_title()}</a
        >
      </p>
    </section>
  {:else}
    <div class="grid gap-x-12 gap-y-6 lg:grid-cols-[10.5rem_minmax(0,1fr)]">
      <nav
        aria-label={m.downloads_contents_nav()}
        class="z-20 -mx-4 overflow-x-auto border-be bg-background/95 px-4 backdrop-blur-sm lg:sticky lg:inset-bs-6 lg:mx-0 lg:self-start lg:overflow-visible lg:border-0 lg:bg-transparent lg:px-0 lg:backdrop-blur-none max-sm:-mx-3 max-sm:px-3 max-lg:sticky max-lg:inset-bs-0"
      >
        <ol
          class="flex gap-4 py-2 text-[0.8125rem] whitespace-nowrap lg:grid lg:gap-1 lg:py-0 lg:whitespace-normal"
        >
          {#each sections as section (section.id)}
            <li>
              <a
                href="#{section.id}"
                class="text-muted-foreground hover:text-foreground hover:underline hover:underline-offset-4"
                >{section.label}</a
              >
            </li>
          {/each}
        </ol>
      </nav>

      <div class="grid gap-16 min-inline-0">
        {#if totals.length > 0}
          <section
            id="overview"
            class="grid scroll-mbs-16 gap-5"
            aria-labelledby="overview-title"
          >
            <div
              class="flex flex-wrap items-end justify-between gap-x-6 gap-y-1"
            >
              {@render heading("overview", m.downloads_overview(), null)}
              {#if summary?.span.first != null && summary.span.last != null}
                <p class="text-[0.8125rem] text-muted-foreground">
                  {m.downloads_span_line({
                    first: summary.span.first.slice(0, 4),
                    last: summary.span.last.slice(0, 4),
                  })}
                  {#if previous != null}
                    <span class="font-figures">+/−</span>
                    {m.downloads_delta_title({ version: previous.calver })}
                  {/if}
                </p>
              {/if}
            </div>
            <div
              class="grid grid-cols-2 gap-x-6 border-bs-2 border-foreground sm:grid-cols-3 lg:grid-cols-5"
            >
              {#each overview as group (group.section)}
                <section
                  class="grid content-start gap-0 pbs-3"
                  aria-labelledby="overview-{group.section}"
                >
                  <h3
                    id="overview-{group.section}"
                    class="pbe-1 text-[0.8125rem] font-semibold"
                  >
                    {sectionLabel(group.section)}
                  </h3>
                  <dl class="grid">
                    {#each group.rows as total (total.key)}
                      <div class="grid content-start border-be py-2">
                        <dt class="text-[0.75rem] text-muted-foreground">
                          {totalLabel(total.key)}
                        </dt>
                        <dd
                          class="font-figures text-[1.375rem] leading-tight font-[760] tracking-[-0.015em] tabular-nums"
                        >
                          {count(total.value)}
                        </dd>
                        <dd>{@render delta(total.delta)}</dd>
                      </div>
                    {/each}
                  </dl>
                </section>
              {/each}
            </div>
            {#if tierCounts.length > 0}
              <div class="grid gap-2 pbs-2">
                <h3 class="text-[0.9375rem] font-semibold">
                  {m.downloads_tiers_title()}
                </h3>
                <p
                  class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
                >
                  {m.downloads_tiers_lede()}
                </p>
                <dl class="grid border-bs text-[0.8125rem]">
                  {#each tierCounts as row (row.tier)}
                    <div
                      class="grid grid-cols-[2.5rem_minmax(0,10rem)_minmax(0,1fr)_3rem] items-baseline gap-x-3 border-be py-1.5 max-sm:grid-cols-[2.5rem_minmax(0,1fr)_3rem]"
                    >
                      <dt class="contents">
                        <span class="font-figures font-semibold"
                          >{row.tier < 0 ? "–" : `T${String(row.tier)}`}</span
                        >
                        <span class="font-semibold">{tierLabel(row.tier)}</span>
                      </dt>
                      <dd
                        class="text-pretty text-muted-foreground max-sm:col-span-full max-sm:col-start-2 max-sm:row-start-2"
                      >
                        {tierNote(row.tier)}
                      </dd>
                      <dd
                        class="text-end font-figures tabular-nums max-sm:col-start-3 max-sm:row-start-1"
                      >
                        {count(row.value)}
                      </dd>
                    </div>
                  {/each}
                </dl>
              </div>
            {/if}
          </section>
        {/if}

        <section
          id="build"
          class="grid scroll-mbs-16 gap-5"
          aria-labelledby="build-title"
        >
          {@render heading(
            "build",
            m.downloads_build_title(),
            m.downloads_build_lede(),
          )}
          {#key release.calver}
            <Builder
              {origin}
              calver={release.calver}
              files={release.files}
              shared={release.shared}
              bundles={release.bundles}
              countries={chosen}
            />
          {/key}
        </section>

        {#if summary != null && summary.countries.length > 0}
          <section
            id="countries"
            class="grid scroll-mbs-16 gap-5"
            aria-labelledby="countries-title"
          >
            {@render heading(
              "countries",
              m.downloads_countries(),
              m.downloads_countries_lede(),
            )}
            <Countries
              countries={summary.countries}
              polities={release.polities}
              gaps={release.gaps?.polities ?? {}}
              {end}
              onDownload={pickCountry}
            />
          </section>
        {/if}

        {#if breakdowns.length > 0 || shapes.length > 0}
          <section
            id="levels"
            class="grid scroll-mbs-16 gap-8"
            aria-labelledby="levels-title"
          >
            {@render heading(
              "levels",
              m.downloads_levels_title(),
              m.downloads_levels_lede(),
            )}
            {#if breakdowns.length > 0}
              <div class="grid gap-x-10 gap-y-8 sm:grid-cols-2 xl:grid-cols-3">
                {#each breakdowns as panel (panel.key)}
                  {const rows = $derived(top(panel.rows))}
                  {const most = $derived(
                    Math.max(1, ...rows.map((row) => row.value)),
                  )}
                  <div class="grid content-start gap-2">
                    <h3 class="text-[0.8125rem] font-semibold">
                      {panel.title}
                    </h3>
                    <ul class="grid border-bs text-[0.8125rem]">
                      {#each rows as row (row.key)}
                        <li
                          class="grid grid-cols-[minmax(0,1fr)_auto] gap-x-3 gap-y-1 border-be py-1.5"
                        >
                          <span
                            class="truncate"
                            class:text-muted-foreground={row.key === "__other"}
                            >{row.label}</span
                          >
                          <span class="font-figures tabular-nums"
                            >{count(row.value)}</span
                          >
                          <span
                            aria-hidden="true"
                            class={cn("col-span-full rounded-e-[1px] block-1", {
                              "bg-foreground": row.key !== "__other",
                              "bg-muted-foreground": row.key === "__other",
                            })}
                            style:inline-size="{Math.max(
                              0.5,
                              (row.value / most) * 100,
                            )}%"
                          ></span>
                        </li>
                      {/each}
                    </ul>
                  </div>
                {/each}
              </div>
            {/if}
            {#if shapes.length > 0}
              <div class="grid gap-2">
                <h3 class="text-[0.9375rem] font-semibold">
                  {m.downloads_shapes()}
                </h3>
                <p
                  class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
                >
                  {m.downloads_shapes_lede()}
                </p>
                <div class="grid border-bs-2 border-foreground">
                  {#each shapes as group (group.code)}
                    <details class="group border-be">
                      <summary
                        class="grid cursor-pointer list-none grid-cols-[minmax(0,1fr)_auto_auto] items-baseline gap-x-4 py-1.5 text-sm hover:bg-secondary/60 focus-visible:outline-2 focus-visible:outline-ring [&::-webkit-details-marker]:hidden"
                      >
                        <span class="truncate font-semibold">{group.label}</span
                        >
                        <span
                          class="font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
                          >{m.downloads_shape_sets({
                            count: group.rows.length,
                          })}</span
                        >
                        <span class="text-end font-figures tabular-nums"
                          >{count(group.total)}</span
                        >
                      </summary>
                      <div class="overflow-x-auto pbe-2">
                        <table
                          class="text-[0.8125rem] inline-full min-inline-md"
                        >
                          <thead>
                            <tr class="text-[0.75rem] text-muted-foreground">
                              <th
                                scope="col"
                                class="py-1 ps-4 text-start font-semibold"
                                >{m.downloads_col_boundaries()}</th
                              >
                              <th
                                scope="col"
                                class="py-1 text-end font-semibold"
                                >{m.downloads_col_shapes()}</th
                              >
                              <th
                                scope="col"
                                class="py-1 text-end font-semibold"
                                >{m.downloads_col_areas()}</th
                              >
                              <th
                                scope="col"
                                class="py-1 text-end font-semibold"
                                >{m.downloads_col_years()}</th
                              >
                            </tr>
                          </thead>
                          <tbody>
                            {#each group.rows as shape, index (`${shape.scheme}|${index}`)}
                              <tr class="border-bs">
                                <th
                                  scope="row"
                                  class="py-1 ps-4 text-start font-normal"
                                >
                                  {shape.noun ?? shape.scheme}
                                  <span
                                    class="ms-1.5 font-figures text-[0.75rem] text-muted-foreground"
                                    >{shape.scheme}</span
                                  >
                                </th>
                                <td
                                  class="py-1 text-end font-figures tabular-nums"
                                  >{count(shape.shapes)}</td
                                >
                                <td
                                  class="py-1 text-end font-figures text-muted-foreground tabular-nums"
                                  >{count(shape.areas)}</td
                                >
                                <td
                                  class="py-1 text-end font-figures text-muted-foreground tabular-nums"
                                  >{span(shape.first, shape.last)}</td
                                >
                              </tr>
                            {/each}
                          </tbody>
                        </table>
                      </div>
                    </details>
                  {/each}
                </div>
              </div>
            {/if}
          </section>
        {/if}

        <section
          id="tables"
          class="grid scroll-mbs-16 gap-5"
          aria-labelledby="tables-title"
        >
          {@render heading(
            "tables",
            m.downloads_dictionary(),
            m.downloads_dictionary_lede(),
          )}
          <Tables files={release.files} />
        </section>

        {#if release.gaps != null && release.gaps.rows > 0}
          <section
            id="gaps"
            class="grid scroll-mbs-16 gap-5"
            aria-labelledby="gaps-title"
          >
            {@render heading(
              "gaps",
              m.downloads_gaps(),
              m.downloads_gaps_lede(),
            )}
            <Gaps calver={release.calver} gaps={release.gaps} />
          </section>
        {/if}

        <section
          id="changes"
          class="grid scroll-mbs-16 gap-5"
          aria-labelledby="changes-title"
        >
          {@render heading(
            "changes",
            m.downloads_changes(),
            release.since == null
              ? m.downloads_changes_first({
                  count: release.changes,
                  until: date(release.upto.slice(0, 10)),
                })
              : m.downloads_changes_window({
                  count: release.changes,
                  since: date(release.since.slice(0, 10)),
                  until: date(release.upto.slice(0, 10)),
                }),
          )}
          {#if release.manifestChanges != null}
            {const changed = $derived(release.manifestChanges)}
            <div
              class="grid gap-x-10 gap-y-6 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]"
            >
              <dl
                class="grid content-start border-bs-2 border-foreground text-[0.8125rem]"
              >
                <div
                  class="grid grid-cols-[minmax(0,1fr)_auto] border-be py-1.5"
                >
                  <dt>{m.downloads_changes_changesets()}</dt>
                  <dd class="font-figures font-semibold tabular-nums">
                    {count(changed.changesets)}
                  </dd>
                </div>
                <div
                  class="grid grid-cols-[minmax(0,1fr)_auto] border-be py-1.5"
                >
                  <dt>{m.downloads_changes_result_sets()}</dt>
                  <dd class="font-figures font-semibold tabular-nums">
                    {count(changed.result_sets)}
                  </dd>
                </div>
                {#if changed.superseding > 0}
                  <div
                    class="grid grid-cols-[minmax(0,1fr)_auto] border-be py-1.5"
                  >
                    <dt>{m.downloads_changes_superseding()}</dt>
                    <dd class="font-figures font-semibold tabular-nums">
                      {count(changed.superseding)}
                    </dd>
                  </div>
                {/if}
                {#each Object.entries(changed.kinds).toSorted((a, b) => b[1] - a[1]) as [kind, value] (kind)}
                  <div
                    class="grid grid-cols-[minmax(0,1fr)_auto] border-be py-1.5 ps-3 text-muted-foreground"
                  >
                    <dt>{changeLabel(kind)}</dt>
                    <dd class="font-figures tabular-nums">{count(value)}</dd>
                  </div>
                {/each}
              </dl>
              {#if pipelines.length > 0}
                <div class="grid content-start gap-2">
                  <h3 class="text-[0.8125rem] font-semibold">
                    {m.downloads_changes_busiest()}
                  </h3>
                  <table class="text-[0.8125rem] inline-full">
                    <thead>
                      <tr
                        class="border-be text-[0.75rem] text-muted-foreground"
                      >
                        <th scope="col" class="pbe-1 text-start font-semibold"
                          >{m.downloads_col_pipeline()}</th
                        >
                        <th scope="col" class="pbe-1 text-end font-semibold"
                          >{m.downloads_col_changes()}</th
                        >
                        <th scope="col" class="pbe-1 text-end font-semibold"
                          >{m.downloads_changes_result_sets()}</th
                        >
                      </tr>
                    </thead>
                    <tbody>
                      {#each pipelines.slice(0, 10) as row (row.pipeline)}
                        <tr class="border-be">
                          <th
                            scope="row"
                            class="py-1 text-start font-figures font-normal"
                            >{row.pipeline}</th
                          >
                          <td class="py-1 text-end font-figures tabular-nums"
                            >{count(row.changesets)}</td
                          >
                          <td class="py-1 text-end font-figures tabular-nums"
                            >{count(row.result_sets)}</td
                          >
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                  {#if pipelines.length > 10}
                    <p class="text-[0.75rem] text-muted-foreground">
                      {m.downloads_changes_pipelines({
                        count: pipelines.length,
                      })}
                    </p>
                  {/if}
                </div>
              {/if}
            </div>
            {#if changed.tiers.length > 0}
              <div class="grid gap-2">
                <h3 class="text-[0.8125rem] font-semibold">
                  {m.downloads_changes_tiers()}
                </h3>
                <ul class="flex flex-wrap gap-x-5 gap-y-1 text-[0.8125rem]">
                  {#each changed.tiers as move (move.code)}
                    <li>
                      <span class="font-semibold"
                        >{countryName(move.code.toUpperCase(), move.name)}</span
                      >
                      <span
                        class="font-figures text-muted-foreground tabular-nums"
                        >T{move.from} → T{move.to}</span
                      >
                    </li>
                  {/each}
                </ul>
              </div>
            {/if}
          {/if}
          {#key release.calver}
            <Changes
              calver={release.calver}
              groups={release.groups}
              initial={release.page}
            />
          {/key}
        </section>

        <section
          id="use"
          class="grid scroll-mbs-16 gap-5"
          aria-labelledby="use-title"
        >
          {@render heading(
            "use",
            m.downloads_quickstart(),
            m.downloads_quickstart_lede(),
          )}
          <ol class="grid gap-5">
            {#each steps as step, index (step.code)}
              <li class="grid grid-cols-[1.75rem_minmax(0,1fr)] gap-2">
                <span
                  class="font-figures text-[0.9375rem] font-semibold tabular-nums"
                  aria-hidden="true">{index + 1}</span
                >
                <p class="text-[0.9375rem] text-pretty">{step.text}</p>
                <div class="col-start-2 min-inline-0">
                  {@render code(step.code, step.text)}
                </div>
              </li>
            {/each}
          </ol>
          <div class="grid gap-2 pbs-2">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <h3 class="text-[0.9375rem] font-semibold">
                {m.downloads_from_code()}
              </h3>
              <Segmented
                options={[
                  { value: "duckdb", label: "DuckDB" },
                  { value: "python", label: "Python" },
                  { value: "r", label: "R" },
                ]}
                bind:value={language}
                label={m.downloads_from_code()}
                size="sm"
              />
            </div>
            {#if language === "duckdb"}
              {@render code(
                "select e.date_from, count(*) as results\nfrom results r\njoin result_set rs on rs.k = r.result_set_k\njoin contest c on c.id = rs.contest_id\njoin election e on e.id = c.election_id\ngroup by all\norder by 1 desc\nlimit 20;",
                "DuckDB",
              )}
            {:else if language === "python"}
              {@render code(snippets.python, "Python")}
            {:else}
              {@render code(snippets.r, "R")}
            {/if}
          </div>
          <div class="grid gap-2 pbs-2">
            <h3 class="text-[0.9375rem] font-semibold">
              {m.downloads_one_file()}
            </h3>
            {@render code(
              `curl -LO ${latestUrl(origin, sample)}`,
              m.downloads_one_file(),
            )}
          </div>
          <div class="grid gap-2 pbs-2">
            <h3 class="text-[0.9375rem] font-semibold">
              {m.downloads_stable()}
            </h3>
            <p
              class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
            >
              {m.downloads_stable_lede()}
            </p>
            <ul class="grid border-bs text-[0.8125rem]">
              {#each release.shared as file (file)}
                <li
                  class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 border-be py-1"
                >
                  <span class="grid min-inline-0">
                    <span class="truncate font-figures"
                      >{latestUrl(origin, file)}</span
                    >
                    <span class="text-[0.75rem] text-muted-foreground"
                      >{sharedLabel(file)}</span
                    >
                  </span>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label="{m.downloads_copy()}: {file}"
                    onclick={() => copyText(latestUrl(origin, file))}
                    ><CopyIcon /></Button
                  >
                </li>
              {/each}
            </ul>
          </div>
        </section>

        <section
          id="licenses"
          class="grid scroll-mbs-16 gap-5"
          aria-labelledby="licenses-title"
        >
          {@render heading(
            "licenses",
            m.downloads_licenses(),
            m.downloads_licenses_lede(),
          )}
          <dl class="grid border-bs-2 border-foreground text-sm">
            {#each bundles?.bundles ?? [] as name (name)}
              {const bundle = $derived(release.bundles[name])}
              {const size = $derived(bundles?.cell(name, "all"))}
              <div
                class="grid grid-cols-[6rem_minmax(0,1fr)_auto] gap-x-4 gap-y-1 border-be py-2.5 max-sm:grid-cols-[6rem_minmax(0,1fr)]"
              >
                <dt class="font-figures font-semibold">{name}</dt>
                <dd class="grid gap-0.5">
                  {#if bundle != null}
                    <a
                      href={bundle.license_url}
                      rel="external license"
                      class="justify-self-start font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
                      >{bundle.license}</a
                    >
                    <span class="text-pretty text-muted-foreground"
                      >{bundle.scope}</span
                    >
                  {/if}
                </dd>
                {#if size != null}
                  <dd
                    class="text-end font-figures text-muted-foreground tabular-nums max-sm:col-start-2 max-sm:text-start"
                  >
                    {bytes(size.bytes)}
                    {m.downloads_file_count({ count: size.files })}
                  </dd>
                {/if}
              </div>
            {/each}
          </dl>
          {#if release.held.length > 0}
            <div class="grid gap-2 pbs-2">
              <h3 class="text-[0.9375rem] font-semibold">
                {m.downloads_held()}
              </h3>
              <p
                class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
              >
                {m.downloads_held_lede()}
              </p>
              <ul class="grid gap-1 text-sm">
                {#each release.held as entry (entry)}
                  <li class="border-s-2 border-border ps-3 text-pretty">
                    {entry}
                  </li>
                {/each}
              </ul>
            </div>
          {/if}
        </section>

        <section
          id="cite"
          class="grid scroll-mbs-16 gap-5 max-inline-176"
          aria-labelledby="cite-title"
        >
          {@render heading("cite", m.downloads_cite(), null)}
          <CiteBody
            published={release.upto}
            release={{ calver: release.calver, doi: release.doi }}
          />
        </section>

        {#if releases.length > 1}
          <section
            id="releases"
            class="grid scroll-mbs-16 gap-5"
            aria-labelledby="releases-title"
          >
            {@render heading("releases", m.downloads_releases(), null)}
            <div class="overflow-x-auto">
              <table class="text-sm inline-full min-inline-136">
                <thead>
                  <tr
                    class="border-be-2 border-foreground text-[0.75rem] text-muted-foreground"
                  >
                    <th scope="col" class="pbe-1.5 text-start font-semibold"
                      >{m.downloads_version()}</th
                    >
                    <th scope="col" class="pbe-1.5 text-start font-semibold"
                      >{m.downloads_published_label()}</th
                    >
                    <th scope="col" class="pbe-1.5 text-end font-semibold"
                      >{m.downloads_col_results()}</th
                    >
                    <th scope="col" class="pbe-1.5 text-end font-semibold"
                      >{m.downloads_col_changes()}</th
                    >
                    <th scope="col" class="pbe-1.5 text-end font-semibold"
                      >{m.downloads_size_label()}</th
                    >
                  </tr>
                </thead>
                <tbody>
                  {#each releases as row, index (row.calver)}
                    <tr
                      class="border-be"
                      aria-current={row.calver === release.calver
                        ? "page"
                        : undefined}
                    >
                      <th scope="row" class="py-1.5 text-start">
                        {#if row.calver === release.calver}
                          <span class="font-figures font-semibold"
                            >{row.calver}</span
                          >
                        {:else}
                          <a
                            href="/downloads/{row.calver}"
                            class="font-figures font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
                            >{row.calver}</a
                          >
                        {/if}
                        {#if index === 0}
                          <span
                            class="ms-2 text-[0.75rem] font-normal text-muted-foreground"
                            >{m.downloads_latest_badge()}</span
                          >
                        {/if}
                      </th>
                      <td class="py-1.5 font-figures tabular-nums"
                        >{date(row.created_at.slice(0, 10))}</td
                      >
                      <td class="py-1.5 text-end font-figures tabular-nums"
                        >{row.totals?.results == null
                          ? "–"
                          : count(row.totals.results)}</td
                      >
                      <td class="py-1.5 text-end font-figures tabular-nums"
                        >{count(row.changes)}</td
                      >
                      <td class="py-1.5 text-end font-figures tabular-nums"
                        >{bytes(row.bytes)}</td
                      >
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </section>
        {/if}
      </div>
    </div>
  {/if}
</main>
