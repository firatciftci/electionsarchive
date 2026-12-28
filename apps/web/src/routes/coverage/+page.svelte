<script lang="ts">
  import { invalidateAll } from "$app/navigation";
  import { page } from "$app/state";
  import { tierLabel } from "#lib/downloads.js";
  import { count } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { getLocale } from "#lib/paraglide/runtime.js";
  import { cn } from "#lib/utils.js";
  import type { PageData } from "./$types";
  import Classes from "./classes.svelte";
  import Countries from "./countries.svelte";
  import Ladder from "./ladder.svelte";
  import { rowsOf } from "./rows.js";
  import World from "./world.svelte";

  const { data }: { data: PageData } = $props();

  $effect(() => {
    if (!data.building) {
      return;
    }
    const timer = setInterval(() => void invalidateAll(), 5000);
    return () => clearInterval(timer);
  });

  let only = $state<number | null>(null);

  const rows = $derived(rowsOf(data.polities, data.standing.polities));
  const hasTiers = $derived(Object.keys(data.standing.polities).length > 0);
  const censused = $derived(
    rows
      .filter((row) => row.classes.length > 0)
      .toSorted((a, b) => a.name.localeCompare(b.name, getLocale())),
  );
  const surveyed = $derived(rows.filter((row) => row.surveyed).length);
  const kinds = $derived.by(() => {
    const total = {
      held: 0,
      queued: 0,
      open: 0,
      blocked: 0,
      scoped: 0,
      out: 0,
    };
    for (const row of rows) {
      for (const key of Object.keys(total) as Array<keyof typeof total>) {
        total[key] += row.kinds[key];
      }
    }
    return total;
  });
  const statuses = $derived(
    (
      [
        { key: "held", label: m.coverage_status_held(), value: kinds.held },
        {
          key: "queued",
          label: m.coverage_status_queued(),
          value: kinds.queued,
        },
        { key: "open", label: m.coverage_status_open(), value: kinds.open },
        {
          key: "blocked",
          label: m.coverage_status_blocked(),
          value: kinds.blocked,
        },
      ] as const
    ).map((status) => ({
      ...status,
      share: status.value / Math.max(1, kinds.scoped),
    })),
  );
  const names = $derived(new Map(rows.map((row) => [row.polity, row.name])));
  const aims = $derived.by(() => {
    const target = data.standing.target;
    if (target == null || target.met) {
      return [];
    }
    const grouped = new Map<number, Array<string>>();
    for (const item of target.items) {
      if (!item.reached) {
        grouped.set(item.tier, [
          ...(grouped.get(item.tier) ?? []),
          names.get(item.polity) ?? item.polity.toUpperCase(),
        ]);
      }
    }
    const list = new Intl.ListFormat(getLocale(), { type: "conjunction" });
    return [...grouped].map(([tier, places]) =>
      m.coverage_target({
        version: target.version ?? "",
        countries: list.format(places),
        tier: tierLabel(tier),
      }),
    );
  });

  const built = $derived(
    data.builtAt == null
      ? m.coverage_building()
      : new Intl.DateTimeFormat(getLocale(), {
          dateStyle: "medium",
          timeStyle: "short",
        }).format(new Date(data.builtAt)),
  );
</script>

<svelte:head>
  <title>{m.coverage_overview_title()} | {m.wordmark()}</title>
  <link rel="canonical" href="{page.url.origin}{page.url.pathname}" />
  <meta name="robots" content="noindex" />
</svelte:head>

{#snippet heading(id: string, text: string, lede: string | null)}
  <div class="grid gap-2">
    <h2 {id} class="heading">{text}</h2>
    {#if lede != null}
      <p
        class="font-serif text-[0.9375rem] leading-relaxed text-pretty text-muted-foreground max-inline-[64ch]"
      >
        {lede}
      </p>
    {/if}
  </div>
{/snippet}

<main class="mx-auto grid gap-14 px-4 pbs-6 pbe-24 max-inline-6xl max-sm:px-3">
  <header class="grid gap-8 border-be-2 border-foreground pbe-8">
    <div
      class="grid gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,20rem)]"
    >
      <div class="grid content-start gap-4">
        <h1 class="title">{m.coverage_overview_title()}</h1>
        <p
          class="font-serif text-[1.125rem] leading-relaxed text-pretty max-inline-[60ch]"
        >
          {m.coverage_overview_lede()}
        </p>
        <p
          class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[64ch]"
        >
          {m.coverage_upcoming_note()}
        </p>
        {#if data.stale}
          <p
            role="status"
            class="border-s-[3px] border-(--no) ps-3 text-sm font-semibold text-pretty"
          >
            {m.coverage_stale()}
          </p>
        {/if}
      </div>
      <dl
        class="grid grid-cols-2 content-start gap-x-6 text-[0.8125rem] lg:grid-cols-1 [&_dd]:truncate [&_dd]:font-figures [&_dd]:tabular-nums [&_dd]:min-inline-0 [&_dt]:text-muted-foreground [&>div]:grid [&>div]:grid-cols-1 [&>div]:gap-x-3 [&>div]:border-be [&>div]:py-1.5 sm:[&>div]:grid-cols-[8.5rem_minmax(0,1fr)]"
      >
        <div>
          <dt>{m.coverage_spec_countries()}</dt>
          <dd class="font-semibold">{count(rows.length)}</dd>
        </div>
        <div>
          <dt>{m.coverage_spec_surveyed()}</dt>
          <dd>{count(surveyed)}</dd>
        </div>
        <div>
          <dt>{m.coverage_col_elections()}</dt>
          <dd>{count(data.totals.elections)}</dd>
        </div>
        <div>
          <dt>{m.coverage_spec_contests()}</dt>
          <dd>{count(data.totals.contests)}</dd>
        </div>
        {#if data.totals.first != null && data.totals.last != null}
          <div>
            <dt>{m.coverage_overview_column_span()}</dt>
            <dd>{data.totals.first}–{data.totals.last}</dd>
          </div>
        {/if}
        <div>
          <dt>{m.coverage_classes()}</dt>
          <dd>{count(kinds.scoped)}</dd>
        </div>
        <div>
          <dt>{m.coverage_spec_updated()}</dt>
          <dd>{built}</dd>
        </div>
        {#if hasTiers && data.standing.calver != null}
          <div>
            <dt>{m.coverage_spec_release()}</dt>
            <dd>
              <a
                href="/downloads/{data.standing.calver}"
                class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                >{data.standing.calver}</a
              >
            </dd>
          </div>
        {/if}
      </dl>
    </div>

    {#if kinds.scoped > 0}
      <div class="grid gap-3">
        <p
          class="text-[1.375rem]/tight font-bold tracking-[-0.01em] text-balance max-inline-[48ch] sm:text-[1.625rem]/tight"
        >
          {m.coverage_headline({
            held: count(kinds.held),
            total: count(kinds.scoped),
            countries: count(censused.length),
          })}
        </p>
        <div
          aria-hidden="true"
          class="flex overflow-hidden rounded-[2px] bg-secondary block-4"
        >
          {#each statuses as status (status.key)}
            <span
              class={cn({
                "bg-(--yes)": status.key === "held",
                "bg-(--done-half)": status.key === "queued",
                "bg-secondary": status.key === "open",
                "bg-muted-foreground/70 bg-[repeating-linear-gradient(135deg,transparent_0_3px,var(--background)_3px_5px)]":
                  status.key === "blocked",
              })}
              style:inline-size="{status.share * 100}%"
            ></span>
          {/each}
        </div>
        <ul
          class="flex flex-wrap gap-x-6 gap-y-1.5 text-[0.8125rem] text-muted-foreground"
        >
          {#each statuses as status (status.key)}
            <li class="flex items-center gap-1.5">
              <span
                aria-hidden="true"
                class={cn("rounded-[1px] block-2.5 inline-3.5", {
                  "bg-(--yes)": status.key === "held",
                  "bg-(--done-half)": status.key === "queued",
                  "border border-border bg-secondary": status.key === "open",
                  "bg-muted-foreground/70 bg-[repeating-linear-gradient(135deg,transparent_0_2px,var(--background)_2px_3.5px)]":
                    status.key === "blocked",
                })}
              ></span>
              <span class="font-semibold text-foreground">{status.label}</span>
              <span class="font-figures tabular-nums"
                >{count(status.value)}</span
              >
            </li>
          {/each}
        </ul>
        <p
          class="text-[0.8125rem] text-pretty text-muted-foreground max-inline-[72ch]"
        >
          {m.coverage_headline_note({ count: kinds.out })}
        </p>
      </div>
    {/if}
  </header>

  {#if hasTiers}
    <section aria-labelledby="tiers" class="grid gap-5">
      {@render heading(
        "tiers",
        m.coverage_tiers_title(),
        m.downloads_tiers_lede(),
      )}
      <Ladder {rows} bind:only />
      <div
        class="grid gap-1 text-[0.8125rem] text-pretty text-muted-foreground"
      >
        {#if data.standing.calver != null}
          <p>
            {m.coverage_tiers_release({ version: data.standing.calver })}
            {m.coverage_tiers_filter()}
          </p>
        {/if}
        {#each aims as aim (aim)}
          <p class="border-s-[3px] border-marker ps-3 text-foreground">{aim}</p>
        {/each}
      </div>
    </section>
  {/if}

  <section aria-labelledby="world" class="grid gap-5">
    {@render heading(
      "world",
      m.coverage_world_title(),
      m.coverage_world_lede(),
    )}
    <World {rows} {hasTiers} {only} />
  </section>

  <section aria-labelledby="countries" class="grid gap-5">
    {@render heading(
      "countries",
      m.coverage_table_title(),
      `${m.coverage_overview_column_tiers()}.`,
    )}
    <Countries {rows} {hasTiers} bind:only />
  </section>

  {#if censused.length > 0}
    <section aria-labelledby="classes" class="grid gap-5">
      {@render heading(
        "classes",
        m.coverage_classes(),
        `${m.coverage_classes_overview_hint()} ${m.coverage_classes_legend()}`,
      )}
      <div class="grid border-bs">
        {#each censused as row (row.polity)}
          <details class="group border-be">
            <summary
              class="grid cursor-pointer list-none grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 py-2 hover:bg-secondary/50 focus-visible:outline-2 focus-visible:outline-ring sm:grid-cols-[minmax(0,14rem)_minmax(0,1fr)_auto] [&::-webkit-details-marker]:hidden"
            >
              <span class="truncate text-[0.9375rem] font-semibold"
                >{row.name}</span
              >
              <span
                aria-hidden="true"
                class="flex overflow-hidden rounded-[1px] bg-secondary block-1.5 max-sm:col-span-full max-sm:row-start-2"
              >
                <span
                  class="bg-(--yes)"
                  style:inline-size="{(row.kinds.held /
                    Math.max(1, row.kinds.scoped)) *
                    100}%"
                ></span>
                <span
                  class="bg-(--done-half)"
                  style:inline-size="{(row.kinds.queued /
                    Math.max(1, row.kinds.scoped)) *
                    100}%"
                ></span>
              </span>
              <span
                class="text-end font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
                >{m.coverage_kinds_held({
                  held: count(row.kinds.held),
                  total: count(row.kinds.scoped),
                })}</span
              >
            </summary>
            <div class="pbs-1 pbe-5">
              <Classes classes={row.classes} />
            </div>
          </details>
        {/each}
      </div>
    </section>
  {/if}

  <section aria-labelledby="done" class="grid gap-4">
    {@render heading("done", m.coverage_overview_done(), null)}
    <div
      class="grid gap-3 font-serif text-[0.9375rem] leading-relaxed text-pretty max-inline-[68ch]"
    >
      <p>{m.coverage_overview_done_body()}</p>
      <p>{m.coverage_overview_explain_count()}</p>
      <p>{m.coverage_overview_explain_gaps()}</p>
    </div>
  </section>
</main>
