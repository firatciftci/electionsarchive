<script lang="ts">
  const MERIDIANS = [0, 1, 2, 3, 4, 5];
  const PARALLELS = [-60, -30, 0, 30, 60].map((degrees) => {
    const angle = (degrees * Math.PI) / 180;
    return { y: 100 - 96 * Math.sin(angle), half: 96 * Math.cos(angle) };
  });
</script>

<svg
  class="m-auto block-full inline-full max-block-80"
  viewBox="0 0 200 200"
  fill="none"
>
  <circle class="fill-muted/60 stroke-border" cx="100" cy="100" r="96" />
  <g class="stroke-border" stroke-width="0.75">
    {#each PARALLELS as { y, half } (y)}
      <line x1={100 - half} x2={100 + half} y1={y} y2={y} />
    {/each}
    {#each MERIDIANS as index (index)}
      <ellipse
        class="ghost-meridian"
        cx="100"
        cy="100"
        rx="96"
        ry="96"
        vector-effect="non-scaling-stroke"
        style:--at={index / MERIDIANS.length}
      />
    {/each}
  </g>
</svg>

<style>
  .ghost-meridian {
    transform: scaleX(calc(cos(var(--at) * 180deg)));
    transform-origin: 100px 100px;
    animation: turn 18s cubic-bezier(0.37, 0, 0.63, 1) infinite alternate;
    animation-delay: calc(var(--at) * -18s);
  }

  @keyframes turn {
    from {
      transform: scaleX(1);
    }
    to {
      transform: scaleX(-1);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ghost-meridian {
      animation: none;
    }
  }
</style>
