<script lang="ts">
  import CheckIcon from "@lucide/svelte/icons/check";
  import TierBadge from "#lib/components/tier-badge.svelte";
  import { goalLabel, tierLabel, tierNote } from "#lib/downloads.js";
  import { count, percent } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import type { Polity } from "#lib/server/downloads.js";
  import { cn } from "#lib/utils.js";

  const {
    name,
    calver,
    tiers,
    polity,
    target,
    targetVersion,
  }: {
    name: string;
    calver: string;
    tiers: Array<{ tier: number; key: string; goals: Array<string> }>;
    polity: Polity;
    target: { tier: number; reached: boolean } | null;
    targetVersion: string | null;
  } = $props();

  type Meter = {
    key: string;
    label: string;
    done: number;
    open: number;
    blocked: number;
    progress: number;
    met: boolean;
  };

  const steps = $derived(
    tiers
      .filter((step) => step.tier >= 0)
      .toSorted((a, b) => a.tier - b.tier)
      .map((step) => {
        const meters: Array<Meter> = [];
        if (step.tier === 1 && polity.latest != null) {
          meters.push({
            key: "latest",
            label: m.coverage_goal_latest(),
            ...polity.latest,
          });
        } else if (step.tier !== 1) {
          for (const goal of step.goals) {
            const found = polity.goals[goal];
            if (found != null && found.done + found.open > 0) {
              meters.push({ key: goal, label: goalLabel(goal), ...found });
            }
          }
        }
        return {
          ...step,
          meters,
          state:
            step.tier <= polity.tier
              ? ("reached" as const)
              : step.tier === polity.tier + 1
                ? ("next" as const)
                : ("later" as const),
        };
      }),
  );
  const next = $derived(polity.tier + 1);
  const blockers = $derived(
    polity.blockers.filter((blocker) => blocker.tier === next),
  );
</script>

<div class="grid gap-4">
  <hgroup class="grid gap-1">
    <h2
      id="coverage-standing"
      class="flex items-center gap-2.5 text-lg font-bold"
    >
      {m.coverage_standing_title()}
      <TierBadge tier={polity.tier} />
      <span class="text-[0.9375rem] font-semibold"
        >{tierLabel(polity.tier)}</span
      >
    </h2>
    <p class="text-sm text-pretty text-muted-foreground max-inline-[80ch]">
      {m.coverage_standing_lede({ country: name, version: calver })}
    </p>
  </hgroup>

  {#if polity.tier < 0}
    <p class="border-s-[3px] border-border ps-3 text-sm">
      {m.coverage_standing_none()}
    </p>
  {/if}

  <ol
    class="grid gap-px overflow-hidden rounded-[3px] border bg-border md:grid-cols-3 xl:grid-cols-6"
  >
    {#each steps as step (step.tier)}
      <li
        class={cn("relative grid content-start gap-2 px-3 pbs-2.5 pbe-3", {
          "bg-[color-mix(in_oklab,var(--yes)_9%,var(--card))]":
            step.state === "reached",
          "bg-card": step.state !== "reached",
        })}
      >
        {#if step.state === "next" || target?.tier === step.tier}
          <span
            aria-hidden="true"
            class={cn("absolute inset-x-0 inset-bs-0 block-[3px]", {
              "bg-(--marker)": target?.tier === step.tier,
              "bg-foreground": target?.tier !== step.tier,
            })}
          ></span>
        {/if}
        <p class="flex items-center gap-2">
          <TierBadge tier={step.tier} />
          <span class="text-[0.8125rem] font-semibold"
            >{tierLabel(step.tier)}</span
          >
          <span
            class={cn(
              "ms-auto inline-flex items-center gap-1 text-[0.75rem] font-semibold",
              {
                "text-(--yes)": step.state === "reached",
                "text-foreground": step.state === "next",
                "text-muted-foreground": step.state === "later",
              },
            )}
          >
            {#if step.state === "reached"}
              <CheckIcon class="block-3.5 inline-3.5" aria-hidden="true" />
              {m.coverage_standing_reached()}
            {:else if step.state === "next"}
              {m.coverage_standing_next()}
            {:else}
              {m.coverage_standing_later()}
            {/if}
          </span>
        </p>
        <p class="text-[0.75rem] text-pretty text-muted-foreground">
          {tierNote(step.tier)}
        </p>
        {#if target?.tier === step.tier && targetVersion != null}
          <p
            class="rounded-[2px] bg-(--marker) px-1.5 py-0.5 text-[0.75rem] font-semibold text-[#15171a] inline-fit"
          >
            {m.coverage_standing_target({ version: targetVersion })}
          </p>
        {/if}
        {#if step.meters.length > 0}
          <ul class="grid gap-2 border-bs pbs-2 text-[0.75rem]">
            {#each step.meters as meter (meter.key)}
              <li class="grid gap-1">
                <p class="flex items-baseline justify-between gap-2">
                  <span class="font-semibold">{meter.label}</span>
                  <span class="font-figures tabular-nums"
                    >{percent(meter.progress, 0)}</span
                  >
                </p>
                <span
                  role="meter"
                  aria-valuemin={0}
                  aria-valuemax={1}
                  aria-valuenow={meter.progress}
                  aria-label={meter.label}
                  class="flex overflow-hidden rounded-[1px] bg-secondary block-1.5"
                >
                  <span
                    class={cn({
                      "bg-(--yes)": meter.met,
                      "bg-foreground": !meter.met,
                    })}
                    style:inline-size="{meter.done + meter.open === 0
                      ? 0
                      : (meter.done / (meter.done + meter.open)) * 100}%"
                  ></span>
                  <span
                    class="bg-muted-foreground/60 bg-[repeating-linear-gradient(135deg,transparent_0_2px,var(--card)_2px_3.5px)]"
                    style:inline-size="{meter.done + meter.open === 0
                      ? 0
                      : (meter.blocked / (meter.done + meter.open)) * 100}%"
                  ></span>
                </span>
                <span class="font-figures text-muted-foreground tabular-nums"
                  >{m.coverage_goal_progress({
                    done: count(meter.done),
                    total: count(meter.done + meter.open),
                  })}</span
                >
              </li>
            {/each}
          </ul>
        {/if}
      </li>
    {/each}
  </ol>

  {#if blockers.length > 0}
    <div class="grid gap-1.5">
      <h3 class="text-sm font-bold">
        {m.coverage_standing_missing()}:
        {tierLabel(next)}
      </h3>
      <ul class="grid gap-1 text-[0.8125rem] text-pretty text-muted-foreground">
        {#each blockers as blocker, index (index)}
          <li class="border-s-2 border-border ps-2.5">
            <span class="font-semibold text-foreground"
              >{goalLabel(blocker.goal)}</span
            >
            {blocker.reason}
          </li>
        {/each}
      </ul>
    </div>
  {/if}
</div>
