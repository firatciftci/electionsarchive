<script lang="ts">
  import { resolve } from "$app/paths";
  import ArrowDownIcon from "@lucide/svelte/icons/arrow-down";
  import ArrowUpIcon from "@lucide/svelte/icons/arrow-up";
  import XIcon from "@lucide/svelte/icons/x";
  import TierBadge from "#lib/components/tier-badge.svelte";
  import { Input } from "#lib/components/ui/input/index.js";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import type { CountryTier, Tier } from "#lib/coverage.js";
  import { COUNTRY_TIERS, headline, TIER_LABELS } from "#lib/coverage.js";
  import { tierLabel } from "#lib/downloads.js";
  import { count, fold } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { getLocale } from "#lib/paraglide/runtime.js";
  import { cn } from "#lib/utils.js";
  import Bar from "./bar.svelte";
  import { isStrict } from "./rows.js";
  import type { Row } from "./rows.js";
  import Share from "./share.svelte";

  let {
    rows,
    hasTiers,
    only = $bindable(),
  }: { rows: Array<Row>; hasTiers: boolean; only: number | null } = $props();

  type Key = "name" | "tier" | CountryTier | "kinds" | "elections" | "first";

  let query = $state("");
  let scope = $state<"all" | "surveyed" | "unsurveyed">("all");
  let chosen = $state<{ key: Key; up: boolean } | null>(null);
  const sort = $derived(
    chosen ??
      (hasTiers ? { key: "tier" as const, up: false } : null) ?? {
        key: "elections" as const,
        up: false,
      },
  );

  const surveyed = $derived(rows.filter((row) => row.surveyed).length);
  const needle = $derived(fold(query.trim()));

  const valueOf = (row: Row, key: Key): number | null => {
    switch (key) {
      case "name": {
        return null;
      }
      case "tier": {
        return row.tier ?? (row.surveyed ? -0.5 : -1);
      }
      case "kinds": {
        return row.held;
      }
      case "elections": {
        return row.elections;
      }
      case "first": {
        return row.first;
      }
      default: {
        return (
          row.columns.find((column) => column.column === key)?.share ?? null
        );
      }
    }
  };

  const shown = $derived(
    rows
      .filter(
        (row) =>
          (scope === "all" ||
            (scope === "surveyed" ? row.surveyed : !row.surveyed)) &&
          (only == null || row.tier === only) &&
          (needle === "" ||
            fold(row.name).includes(needle) ||
            row.polity.includes(needle)),
      )
      .toSorted((a, b) => {
        if (sort.key === "name") {
          return (sort.up ? 1 : -1) * a.name.localeCompare(b.name, getLocale());
        }
        const left = valueOf(a, sort.key);
        const right = valueOf(b, sort.key);
        if (left == null || right == null) {
          return (
            Number(left == null) - Number(right == null) ||
            b.contests - a.contests
          );
        }
        return (
          (sort.up ? 1 : -1) * (left - right) ||
          (sort.key === "tier" ? (b.held ?? -1) - (a.held ?? -1) : 0) ||
          b.contests - a.contests
        );
      }),
  );

  const order = (key: Key) => {
    chosen =
      sort.key === key
        ? { key, up: !sort.up }
        : { key, up: key === "name" || key === "first" };
  };

  const grid = $derived(
    hasTiers
      ? "lg:grid-cols-[minmax(8rem,11rem)_3rem_repeat(5,minmax(0,1fr))_5.5rem_4.75rem_6rem]"
      : "lg:grid-cols-[minmax(8rem,11rem)_repeat(5,minmax(0,1fr))_5.5rem_4.75rem_6rem]",
  );
  const columns = $derived<Array<{ key: Key; label: string; end?: boolean }>>([
    { key: "name", label: m.coverage_overview_column_country() },
    ...(hasTiers
      ? [{ key: "tier" as const, label: m.downloads_col_tier() }]
      : []),
    ...COUNTRY_TIERS.map((tier) => ({ key: tier, label: TIER_LABELS[tier]() })),
    { key: "kinds", label: m.coverage_col_kinds(), end: true },
    { key: "elections", label: m.coverage_col_elections(), end: true },
    { key: "first", label: m.coverage_overview_column_span(), end: true },
  ]);
</script>

<div class="grid gap-3">
  <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
    <Input
      type="search"
      bind:value={query}
      placeholder={m.coverage_find()}
      aria-label={m.coverage_find()}
      class="inline-full sm:inline-60"
    />
    <Segmented
      options={[
        { value: "all", label: m.coverage_scope_all(), count: rows.length },
        {
          value: "surveyed",
          label: m.coverage_scope_surveyed(),
          count: surveyed,
        },
        {
          value: "unsurveyed",
          label: m.coverage_unsurveyed(),
          count: rows.length - surveyed,
        },
      ]}
      bind:value={scope}
      label={m.coverage_scope_label()}
      size="sm"
    />
    {#if only != null}
      <button
        type="button"
        onclick={() => (only = null)}
        class="inline-flex items-center gap-1.5 rounded-[3px] bg-(--marker) px-2 py-0.5 text-[0.8125rem] font-semibold text-[#15171a] focus-visible:outline-2 focus-visible:outline-ring"
        ><TierBadge tier={only} class="block-4" />{tierLabel(only)}<XIcon
          class="block-3.5 inline-3.5"
          aria-label={m.coverage_tier_clear()}
        /></button
      >
    {/if}
    <span class="text-[0.8125rem] text-muted-foreground tabular-nums sm:ms-auto"
      >{m.coverage_showing({ count: shown.length })}</span
    >
  </div>

  <div class="grid text-sm">
    <div
      class={cn(
        "sticky inset-bs-(--header-height,0) z-10 grid items-end gap-x-4 border-be-2 border-foreground bg-card pbs-1.5 pbe-1.5 text-[0.75rem] font-semibold max-lg:hidden",
        grid,
      )}
    >
      {#each columns as column (column.key)}
        <button
          type="button"
          onclick={() => order(column.key)}
          aria-label={m.coverage_sort_by({ column: column.label })}
          class={cn(
            "flex items-end gap-1 text-start leading-tight text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring",
            { "justify-end text-end": column.end === true },
            { "text-foreground": sort.key === column.key },
          )}
        >
          {column.label}
          {#if sort.key === column.key}
            {#if sort.up}
              <ArrowUpIcon
                class="shrink-0 block-3 inline-3"
                aria-hidden="true"
              />
            {:else}
              <ArrowDownIcon
                class="shrink-0 block-3 inline-3"
                aria-hidden="true"
              />
            {/if}
          {/if}
        </button>
      {/each}
    </div>

    <ul class="grid">
      {#each shown as row (row.polity)}
        <li
          class={cn(
            "relative grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2 border-be py-2.5 hover:bg-secondary/50 lg:items-start lg:gap-y-0",
            grid,
          )}
        >
          <span class="flex items-baseline gap-2 min-inline-0">
            <a
              href={resolve("/coverage/[cc]", { cc: row.polity })}
              class="truncate text-[0.9375rem] font-semibold underline-offset-2 after:absolute after:inset-0 hover:underline focus-visible:outline-2 focus-visible:outline-ring"
              >{row.name}</a
            >
            <span
              class="font-figures text-[0.75rem] font-semibold text-muted-foreground uppercase"
              >{row.polity}</span
            >
          </span>
          {#if hasTiers}
            <span class="justify-self-end lg:justify-self-start"
              ><span class="sr-only">{m.downloads_col_tier()}: </span><TierBadge
                tier={row.tier}
              /></span
            >
          {/if}
          {#if row.surveyed}
            <ul
              class="col-span-full grid grid-cols-2 gap-x-4 gap-y-2.5 tabular-nums sm:grid-cols-3 md:grid-cols-5 lg:contents"
            >
              {#each row.columns as column (column.column)}
                {#if column.tiers.length === 0}
                  <li aria-hidden="true" class="max-lg:hidden">
                    <span class="text-[0.75rem] text-muted-foreground">–</span>
                  </li>
                {:else}
                  <li class="relative grid content-start gap-2">
                    {#each column.tiers as tier (tier.key)}
                      <div class="grid content-start gap-0.5">
                        <span
                          class={cn("text-[0.75rem] text-muted-foreground", {
                            "lg:sr-only": tier.key === column.column,
                          })}>{TIER_LABELS[tier.key as Tier]()}</span
                        >
                        {#if tier.cell == null || tier.cell.total === 0}
                          <span class="text-[0.75rem] text-muted-foreground"
                            >{m.coverage_cell_none()}</span
                          >
                        {:else}
                          <Share
                            counts={tier.cell}
                            goal={headline(row.polity, tier.key).goal}
                            polity={row.polity}
                            strict={isStrict(row.polity, tier.key)}
                            detail={m.coverage_cell_of}
                            class="font-figures font-semibold inline-fit"
                            detailClass="text-[0.75rem] text-muted-foreground inline-fit"
                          >
                            <Bar
                              counts={tier.cell}
                              goal={headline(row.polity, tier.key).goal}
                              polity={row.polity}
                              class="block-1 max-inline-28"
                            />
                          </Share>
                        {/if}
                      </div>
                    {/each}
                  </li>
                {/if}
              {/each}
            </ul>
          {:else}
            <p
              class="col-span-full text-[0.8125rem] text-muted-foreground lg:col-span-5"
            >
              {m.coverage_world_unsurveyed()}
            </p>
          {/if}
          <p
            class="col-span-full flex flex-wrap gap-x-4 gap-y-0.5 text-[0.8125rem] text-muted-foreground tabular-nums lg:contents lg:text-sm lg:text-foreground"
          >
            <span class="lg:text-end lg:font-figures">
              <span class="lg:sr-only">{m.coverage_col_kinds()}: </span>{row
                .kinds.scoped > 0
                ? m.coverage_kinds_held({
                    held: count(row.kinds.held),
                    total: count(row.kinds.scoped),
                  })
                : "–"}
            </span>
            <span class="lg:text-end lg:font-figures">
              <span class="lg:sr-only"
                >{m.coverage_col_elections()}:
              </span>{count(row.elections)}
            </span>
            <span class="lg:text-end lg:font-figures">
              <span class="lg:sr-only"
                >{m.coverage_overview_column_span()}:
              </span>{row.first == null || row.last == null
                ? "–"
                : `${String(row.first)}–${String(row.last)}`}
            </span>
          </p>
        </li>
      {:else}
        <li class="py-6 text-center text-muted-foreground">
          {m.coverage_none_match()}
        </li>
      {/each}
    </ul>
  </div>
  <p class="text-[0.75rem] text-pretty text-muted-foreground max-inline-[80ch]">
    {m.coverage_overview_note()}
  </p>
</div>
