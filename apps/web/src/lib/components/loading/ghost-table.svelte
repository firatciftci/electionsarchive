<script lang="ts">
  const { rows }: { rows: number } = $props();

  const NAMES = [68, 46, 81, 57, 39, 73, 52, 62];
  const SHARES = [92, 71, 48, 33, 24, 17, 11, 7];
</script>

<div class="grid content-start overflow-hidden block-full">
  {#each { length: rows } as _, index (index)}
    <div
      class="grid grid-cols-[minmax(0,13rem)_minmax(0,1fr)_3.25rem] items-center gap-x-5 border-be border-border/60 block-9"
      style:--at="{(index % 8) * 90}ms"
    >
      <span
        class="rounded-xs bg-muted block-3"
        style:inline-size="{NAMES[index % 8]}%"
      ></span>
      <span class="overflow-hidden bg-muted/50 block-2">
        <span
          class="ghost-share block bg-border block-full"
          style:inline-size="{SHARES[index % 8]}%"
        ></span>
      </span>
      <span
        class="justify-self-end rounded-xs bg-muted block-3"
        style:inline-size={index % 3 === 0 ? "2.75rem" : "2rem"}
      ></span>
    </div>
  {/each}
</div>

<style>
  .ghost-share {
    transform-origin: left;
    animation: count 1.9s cubic-bezier(0.3, 0, 0.3, 1) var(--at) infinite
      alternate;
  }

  .ghost-share:dir(rtl) {
    transform-origin: right;
  }

  @keyframes count {
    from {
      transform: scaleX(0.72);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ghost-share {
      animation: none;
    }
  }
</style>
