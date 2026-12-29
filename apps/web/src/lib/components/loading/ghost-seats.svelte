<script lang="ts">
  const SEATS = [12, 16, 20, 24, 28].flatMap((seats, ring) => {
    const radius = 44 + ring * 12;
    return Array.from({ length: seats }, (_, index) => {
      const turn = index / (seats - 1);
      const angle = Math.PI * (1 - turn);
      return {
        x: 100 + radius * Math.cos(angle),
        y: 98 - radius * Math.sin(angle),
        turn,
      };
    });
  });
</script>

<svg class="m-auto block-full inline-full max-block-56" viewBox="0 0 200 104">
  {#each SEATS as { x, y, turn }, index (index)}
    <circle
      class="ghost-seat fill-border"
      cx={x.toFixed(1)}
      cy={y.toFixed(1)}
      r="4.2"
      style:--at="{Math.round(turn * 1400)}ms"
    />
  {/each}
</svg>

<style>
  .ghost-seat {
    opacity: 0.45;
    animation: seated 2.8s ease-in-out var(--at) infinite;
  }

  @keyframes seated {
    25% {
      opacity: 1;
    }
    60% {
      opacity: 0.45;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ghost-seat {
      animation: none;
    }
  }
</style>
