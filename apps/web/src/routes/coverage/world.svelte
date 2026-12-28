<script lang="ts">
  import { resolve } from "$app/paths";
  import { Tooltip as TooltipPrimitive } from "bits-ui";
  import TierBadge from "#lib/components/tier-badge.svelte";
  import * as Tooltip from "#lib/components/ui/tooltip/index.js";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import { TIER_LABELS } from "#lib/coverage.js";
  import { tierLabel, tierTone } from "#lib/downloads.js";
  import { count, percent } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { getLocale } from "#lib/paraglide/runtime.js";
  import { cn } from "#lib/utils.js";
  import type { Row } from "./rows.js";

  const {
    rows,
    hasTiers,
    only,
  }: { rows: Array<Row>; hasTiers: boolean; only: number | null } = $props();

  let chosen = $state<"tier" | "kinds" | null>(null);
  const mode = $derived(chosen ?? (hasTiers ? "tier" : "kinds"));
  const tether = TooltipPrimitive.createTether<Row>();

  const ordered = $derived(
    rows.toSorted(
      (a, b) =>
        (mode === "tier" ? (b.tier ?? -1) - (a.tier ?? -1) : 0) ||
        Number(b.surveyed) - Number(a.surveyed) ||
        (b.held ?? -1) - (a.held ?? -1) ||
        b.queued - a.queued ||
        b.contests - a.contests ||
        a.name.localeCompare(b.name, getLocale()),
    ),
  );
  const steps = $derived(
    [-1, 0, 1, 2, 3, 4, 5].map((tier) => ({
      tier,
      count: rows.filter((row) => row.tier === tier).length,
    })),
  );
  const fill = (row: Row) =>
    mode === "tier"
      ? `color-mix(in oklab, ${tierTone(row.tier ?? -1)} ${(row.tier ?? -1) <= 0 ? 100 : 42}%, var(--card))`
      : `linear-gradient(90deg, color-mix(in oklab, var(--yes) 42%, var(--card)) 0 ${String((row.held ?? 0) * 100)}%, color-mix(in oklab, var(--done-half) 30%, var(--card)) 0 ${String(((row.held ?? 0) + row.queued) * 100)}%, var(--card) 0)`;
</script>

<div class="grid gap-3">
  <div class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
    {#if mode === "tier"}
      <ul
        class="flex flex-wrap gap-x-3.5 gap-y-1 text-[0.75rem] text-muted-foreground"
      >
        {#each steps as step (step.tier)}
          {#if step.count > 0}
            <li class="flex items-center gap-1.5">
              <span
                aria-hidden="true"
                class={cn("rounded-[1px] border block-2.5 inline-3.5", {
                  "border-dashed border-muted-foreground/60": step.tier < 0,
                  "border-border": step.tier >= 0,
                })}
                style:background={`color-mix(in oklab, ${tierTone(step.tier)} ${step.tier <= 0 ? 100 : 42}%, var(--card))`}
              ></span>
              {tierLabel(step.tier)}
              <span
                class="font-figures font-semibold text-foreground tabular-nums"
                >{count(step.count)}</span
              >
            </li>
          {/if}
        {/each}
      </ul>
    {:else}
      <ul
        class="flex flex-wrap gap-x-3.5 gap-y-1 text-[0.75rem] text-muted-foreground"
      >
        <li class="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            class="rounded-[1px] border border-border bg-[color-mix(in_oklab,var(--yes)_42%,var(--card))] block-2.5 inline-3.5"
          ></span>{m.coverage_world_held()}
        </li>
        <li class="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            class="rounded-[1px] border border-border bg-[color-mix(in_oklab,var(--done-half)_30%,var(--card))] block-2.5 inline-3.5"
          ></span>{m.coverage_world_queued()}
        </li>
        <li class="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            class="rounded-[1px] border border-border bg-card block-2.5 inline-3.5"
          ></span>{m.coverage_world_missing()}
        </li>
      </ul>
    {/if}
    {#if hasTiers}
      <Segmented
        options={[
          { value: "tier", label: m.coverage_world_by_tier() },
          { value: "kinds", label: m.coverage_world_by_kinds() },
        ]}
        bind:value={() => mode, (value) => (chosen = value)}
        label={m.coverage_world_color()}
        size="sm"
      />
    {/if}
  </div>

  <ol
    class="grid grid-cols-[repeat(auto-fill,minmax(2.625rem,1fr))] gap-0.5"
    aria-label={m.coverage_world_label()}
  >
    {#each ordered as row (row.polity)}
      <li>
        <Tooltip.Trigger {tether} payload={row}>
          {#snippet child({ props })}
            <a
              {...props}
              type={undefined}
              href={resolve("/coverage/[cc]", { cc: row.polity })}
              aria-label={row.tier == null
                ? row.name
                : m.coverage_world_tile({
                    name: row.name,
                    tier: tierLabel(row.tier),
                  })}
              style:background={fill(row)}
              class={cn(
                "grid place-items-center rounded-[2px] border font-figures text-[0.75rem] font-[760] uppercase no-underline block-7 hover:outline-2 hover:outline-offset-1 hover:outline-foreground focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-ring",
                {
                  "border-dashed border-muted-foreground/50 text-muted-foreground":
                    !row.surveyed,
                  "border-border text-foreground": row.surveyed,
                },
                { "opacity-20": only != null && row.tier !== only },
              )}>{row.polity}</a
            >
          {/snippet}
        </Tooltip.Trigger>
      </li>
    {/each}
  </ol>
</div>

<Tooltip.Root {tether} delayDuration={60}>
  {#snippet children({ payload }: { payload: Row | null })}
    {#if payload != null}
      <Tooltip.Content
        side="top"
        collisionPadding={8}
        class="grid gap-2 px-3 py-2.5 text-[0.8125rem] leading-snug inline-68"
      >
        <p class="flex items-baseline justify-between gap-3">
          <span class="text-[0.9375rem] font-bold">{payload.name}</span>
          <span
            class="font-figures font-semibold text-muted-foreground uppercase"
            >{payload.polity}</span
          >
        </p>
        {#if payload.tier != null}
          <p class="flex items-center gap-2">
            <TierBadge tier={payload.tier} />
            <span class="font-semibold">{tierLabel(payload.tier)}</span>
          </p>
        {/if}
        <dl
          class="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-0.5 border-bs pbs-2"
        >
          {#if payload.kinds.scoped > 0}
            <dt class="text-muted-foreground">{m.coverage_classes()}</dt>
            <dd class="text-end font-figures font-semibold tabular-nums">
              {m.coverage_kinds_held({
                held: count(payload.kinds.held),
                total: count(payload.kinds.scoped),
              })}
            </dd>
          {/if}
          <dt class="text-muted-foreground">{m.coverage_col_elections()}</dt>
          <dd class="text-end font-figures font-semibold tabular-nums">
            {count(payload.elections)}
          </dd>
          {#if payload.first != null && payload.last != null}
            <dt class="text-muted-foreground">
              {m.coverage_overview_column_span()}
            </dt>
            <dd class="text-end font-figures font-semibold tabular-nums">
              {payload.first}–{payload.last}
            </dd>
          {/if}
        </dl>
        {#if payload.surveyed}
          <ul class="grid gap-1 border-bs pbs-2">
            {#each payload.columns as column (column.column)}
              {#if column.share != null}
                <li
                  class="grid grid-cols-[minmax(0,8rem)_minmax(0,1fr)_2.75rem] items-center gap-x-2"
                >
                  <span class="truncate">{TIER_LABELS[column.column]()}</span>
                  <span
                    aria-hidden="true"
                    class="relative overflow-hidden rounded-[1px] bg-secondary block-1.5"
                    ><span
                      class="absolute inset-y-0 start-0 bg-(--yes)"
                      style:inline-size="{column.share * 100}%"
                    ></span></span
                  >
                  <span class="text-end font-figures tabular-nums"
                    >{percent(column.share, 0)}</span
                  >
                </li>
              {/if}
            {/each}
          </ul>
        {:else}
          <p class="text-muted-foreground">{m.coverage_world_unsurveyed()}</p>
        {/if}
      </Tooltip.Content>
    {/if}
  {/snippet}
</Tooltip.Root>
