<script lang="ts">
  const LINES = [
    "M0 42 C40 38 62 52 100 46 S168 24 210 30 S272 44 320 26",
    "M0 62 C44 68 74 50 112 58 S176 76 216 66 S280 54 320 62",
    "M0 88 C52 84 82 94 128 90 S198 82 236 88 S290 96 320 90",
  ];
</script>

<svg
  class="block-full inline-full"
  viewBox="0 0 320 120"
  preserveAspectRatio="none"
  fill="none"
>
  <g class="stroke-border" stroke-width="1">
    <line
      x1="0"
      x2="320"
      y1="119"
      y2="119"
      vector-effect="non-scaling-stroke"
    />
    {#each [24, 72] as y (y)}
      <line
        x1="0"
        x2="320"
        y1={y}
        y2={y}
        stroke-dasharray="2 5"
        vector-effect="non-scaling-stroke"
      />
    {/each}
  </g>
  {#each LINES as line, index (line)}
    <path
      class="ghost-line stroke-border"
      d={line}
      pathLength="1"
      stroke-width="2.5"
      stroke-linecap="round"
      vector-effect="non-scaling-stroke"
      style:--at="{index * 260}ms"
    />
  {/each}
</svg>

<style>
  .ghost-line {
    animation: waver 2.4s ease-in-out var(--at) infinite alternate;
  }

  @keyframes waver {
    from {
      opacity: 0.9;
    }
    to {
      opacity: 0.3;
      transform: translateY(3px);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .ghost-line {
      animation: none;
    }
  }
</style>
