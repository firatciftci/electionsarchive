<script lang="ts">
  import TierBadge from "#lib/components/tier-badge.svelte";
  import { tierLabel, tierNote, tierTone } from "#lib/downloads.js";
  import { count } from "#lib/format.js";
  import { cn } from "#lib/utils.js";
  import type { Row } from "./rows.js";

  let { rows, only = $bindable() }: { rows: Array<Row>; only: number | null } =
    $props();

  const steps = $derived(
    [-1, 0, 1, 2, 3, 4, 5].map((tier) => ({
      tier,
      count: rows.filter((row) => row.tier === tier).length,
    })),
  );
  const most = $derived(Math.max(1, ...steps.map((step) => step.count)));
</script>

<ol
  class="grid gap-px overflow-hidden rounded-[3px] border bg-border sm:grid-cols-2 lg:grid-cols-7"
>
  {#each steps as step (step.tier)}
    <li class="grid bg-card">
      <button
        type="button"
        aria-pressed={only === step.tier}
        disabled={step.count === 0}
        onclick={() => (only = only === step.tier ? null : step.tier)}
        class={cn(
          "group grid content-start gap-1.5 px-3 pbs-2.5 pbe-3 text-start hover:bg-secondary/60 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring disabled:cursor-default disabled:hover:bg-transparent max-lg:grid-cols-[auto_minmax(0,1fr)_auto] max-lg:items-center max-lg:gap-x-3",
          {
            "bg-secondary/80 shadow-[inset_0_-3px_0_var(--foreground)]":
              only === step.tier,
          },
        )}
      >
        <span class="flex items-center gap-2 max-lg:row-span-2">
          <TierBadge tier={step.tier} />
        </span>
        <span
          class={cn("text-[0.8125rem] font-semibold", {
            "text-muted-foreground": step.count === 0,
          })}>{tierLabel(step.tier)}</span
        >
        <span
          class={cn(
            "font-figures text-[1.75rem] leading-none font-[760] tabular-nums max-lg:col-start-3 max-lg:row-span-2 max-lg:row-start-1 max-lg:text-[1.375rem]",
            { "text-muted-foreground/60": step.count === 0 },
          )}>{count(step.count)}</span
        >
        <span
          class="text-[0.75rem] text-pretty text-muted-foreground max-lg:col-start-2"
          >{tierNote(step.tier)}</span
        >
        <span
          aria-hidden="true"
          class="relative overflow-hidden rounded-[1px] bg-secondary block-1 max-lg:hidden"
          ><span
            class={cn("absolute inset-y-0 start-0", {
              "border border-dashed border-muted-foreground/60": step.tier < 0,
            })}
            style:inline-size="{(step.count / most) * 100}%"
            style:background={tierTone(step.tier)}
          ></span></span
        >
      </button>
    </li>
  {/each}
</ol>
