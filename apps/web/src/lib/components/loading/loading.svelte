<script lang="ts">
  import type { Attachment } from "svelte/attachments";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";
  import GhostMap from "./ghost-map.svelte";
  import GhostSeats from "./ghost-seats.svelte";
  import GhostTable from "./ghost-table.svelte";
  import GhostTrend from "./ghost-trend.svelte";

  const {
    shape,
    rows = 8,
    reserve,
    isInset = false,
    class: className,
    onnear,
  }: {
    shape: "lines" | "map" | "page" | "seats" | "table" | "trend";
    rows?: number;
    reserve?: string;
    isInset?: boolean;
    class?: string;
    onnear?: Attachment;
  } = $props();

  const LABELS = {
    lines: m.loading_section,
    map: m.map_loading,
    page: m.loading_results,
    seats: m.loading_seats,
    table: m.loading_table,
    trend: m.loading_trend,
  };
</script>

<div
  class={cn("min-inline-0 print:hidden", className)}
  style:block-size={reserve}
  aria-busy="true"
  data-needs-script
  {@attach onnear}
>
  <span class="sr-only">{LABELS[shape]()}</span>
  <div
    class={cn("ghost-delayed col-span-full block-full", {
      "px-3.5 py-3": isInset,
    })}
    aria-hidden="true"
  >
    {#if shape === "map"}
      <GhostMap />
    {:else if shape === "table"}
      <GhostTable {rows} />
    {:else if shape === "seats"}
      <GhostSeats />
    {:else if shape === "trend"}
      <GhostTrend />
    {:else if shape === "page"}
      <div class="grid gap-px bg-border block-full lg:grid-cols-[5fr_7fr]">
        <div class="bg-card px-3.5 py-3"><GhostTable rows={7} /></div>
        <div class="grid bg-card px-3.5 py-6 max-lg:hidden"><GhostMap /></div>
      </div>
    {:else}
      <div class="flex flex-wrap content-start gap-x-3 gap-y-2">
        {#each ["38%", "24%", "17%", "45%", "30%"].slice(0, rows) as size (size)}
          <span class="rounded-xs bg-muted block-3" style:inline-size={size}
          ></span>
        {/each}
      </div>
    {/if}
  </div>
</div>

<style>
  .ghost-delayed {
    animation: surface 200ms ease-out 150ms backwards;
  }

  @keyframes surface {
    from {
      opacity: 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ghost-delayed {
      animation-duration: 1ms;
    }
  }

  @media (scripting: none) {
    .ghost-delayed {
      display: none;
    }
  }
</style>
