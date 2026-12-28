<script lang="ts">
  import { tierLabel } from "#lib/downloads.js";
  import { cn } from "#lib/utils.js";

  const { tier, class: className }: { tier: number | null; class?: string } =
    $props();
</script>

{#if tier != null}
  <span
    class={cn(
      "inline-grid place-items-center rounded-[2px] px-1 font-figures text-[0.75rem] font-semibold tabular-nums block-5 min-inline-7",
      {
        "border border-dashed border-muted-foreground/60 text-muted-foreground":
          tier < 0,
        "bg-secondary text-foreground ring-1 ring-border ring-inset":
          tier === 0,
        "bg-(--done-half)": tier === 1,
        "bg-(--done-most)": tier === 2,
        "bg-(--yes)": tier >= 3,
      },
      { "text-white dark:text-[#15171a]": tier >= 1 },
      className,
    )}
    title={tierLabel(tier)}>{tier < 0 ? "–" : `T${String(tier)}`}</span
  >
{/if}
