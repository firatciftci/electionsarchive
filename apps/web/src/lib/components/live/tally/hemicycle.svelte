<script lang="ts">
  import { hemicycle } from "#lib/live/hemicycle.js";

  const {
    parties,
    total,
    label,
  }: {
    parties: Array<{
      key: string;
      short: string;
      color: string | null;
      seats: number;
    }>;
    total: number;
    label: string;
  } = $props();

  const layout = $derived(hemicycle(parties, total));
</script>

<svg
  viewBox="-1.05 -1.05 2.1 1.12"
  role="img"
  aria-label={label}
  class="inline-full"
>
  {#each layout.dots as dot, index (index)}
    <circle
      cx={dot.x}
      cy={dot.y}
      r={layout.size}
      fill={dot.party?.color ?? "var(--color-muted)"}
      opacity={dot.party == null ? 0.35 : 1}
    >
      {#if dot.party != null}<title>{dot.party.short}</title>{/if}
    </circle>
  {/each}
</svg>
