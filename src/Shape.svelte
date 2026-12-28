<script lang="ts">
  import { frame, type Shapes } from "./data";

  let {
    shapes,
    fill,
    name,
    pick,
    picked = null,
    label,
    credits = [],
  }: {
    shapes: Shapes;
    fill: (area: number) => { color: string; opacity: number } | null;
    name: (area: number) => string | null;
    pick: (area: number) => void;
    picked?: number | null;
    label: string;
    credits?: Array<string>;
  } = $props();

  let box = $state.raw<[number, number, number, number] | null>(null);
  let hover = $state<number | null>(null);
  let drag: {
    x: number;
    y: number;
    box: [number, number, number, number];
  } | null = null;
  let isMoved = false;
  const start = $derived(frame(shapes));
  const view = $derived<[number, number, number, number]>(box ?? start.near);

  function zoom(by: number, element: Element, x?: number, y?: number) {
    const rect = element.getBoundingClientRect();
    const [left, top, width, height] = view;
    const fx = x == null ? 0.5 : (x - rect.left) / rect.width;
    const fy = y == null ? 0.5 : (y - rect.top) / rect.height;
    const next = Math.min(
      start.full[2],
      Math.max(start.near[2] / 60, width * by),
    );
    const scale = next / width;
    box =
      next >= start.full[2]
        ? start.full
        : [
            left + width * fx * (1 - scale),
            top + height * fy * (1 - scale),
            next,
            height * scale,
          ];
  }
  let svg: SVGSVGElement;
</script>

<figure>
  <svg
    bind:this={svg}
    viewBox={view.join(" ")}
    role="group"
    aria-label={label}
    style:touch-action={box == null ? "pan-y" : "none"}
    onpointerdown={(event) => {
      drag = { x: event.clientX, y: event.clientY, box: [...view] };
      isMoved = false;
    }}
    onpointermove={(event) => {
      if (drag == null || box == null) return;
      const scale = drag.box[2] / svg.getBoundingClientRect().width;
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      isMoved ||= Math.hypot(dx, dy) > 4;
      box = [
        drag.box[0] - dx * scale,
        drag.box[1] - dy * scale,
        drag.box[2],
        drag.box[3],
      ];
    }}
    onpointerup={() => (drag = null)}
    onpointerleave={() => {
      drag = null;
      hover = null;
    }}
    ondblclick={(event) => zoom(0.5, svg, event.clientX, event.clientY)}
  >
    {#each shapes.k as area, i (area)}
      {const paint = $derived(fill(area))}
      <!-- svelte-ignore a11y_click_events_have_key_events -->
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <path
        d={shapes.p[i]}
        style:fill={paint?.color ?? "var(--raised)"}
        fill-opacity={paint?.opacity ?? 1}
        class={{ picked: picked === area, open: paint != null }}
        onpointerenter={() => (hover = area)}
        onclick={() => !isMoved && paint != null && pick(area)}
      />
    {/each}
  </svg>
  <figcaption class="quiet">
    <span aria-live="polite">
      {(hover == null ? null : name(hover)) ??
        (start.far > 0 && box == null
          ? `Zoom out to see ${start.far} ${start.far === 1 ? "place" : "places"} farther away.`
          : "Point to a place for its name, or select it for details.")}
    </span>
    <span class="tools">
      <button aria-label="Zoom in" onclick={() => zoom(0.6, svg)}>
        +
      </button><button aria-label="Zoom out" onclick={() => zoom(1 / 0.6, svg)}>
        −
      </button>
    </span>
  </figcaption>
</figure>
{#if credits.length > 0}
  <details>
    <summary>Boundary sources</summary>
    <ul>
      {#each credits as credit (credit)}<li>{credit}</li>{/each}
    </ul>
  </details>
{/if}

<style>
  figure {
    margin: 0;
  }
  svg {
    border: 1px solid var(--line);
  }
  svg {
    display: block;
    width: 100%;
    max-height: 75vh;
    cursor: grab;
  }
  path {
    stroke: var(--paper);
    stroke-width: 0.6px;
    vector-effect: non-scaling-stroke;
  }
  .open {
    cursor: pointer;
  }
  .open:hover,
  .picked {
    stroke: var(--ink);
    stroke-width: 1.75px;
    paint-order: stroke;
  }
  figcaption {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 1rem;
    min-height: 3rem;
  }
  details {
    font-size: 0.875rem;
    color: var(--quiet);
  }
  summary {
    cursor: pointer;
    width: fit-content;
  }
  ul {
    margin: 0.35rem 0;
    padding-left: 1.1rem;
  }
  .tools {
    display: flex;
    gap: 0.35rem;
  }
</style>
