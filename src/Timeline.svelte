<script lang="ts">
  import { untrack, type Snippet } from "svelte";
  import type { Past } from "./data";
  import { date, tint } from "./format";
  import Winners, { gather, type Gathered } from "./Winners.svelte";

  let { past, intro }: { past: Array<Past>; intro: Snippet } = $props();

  const when = (day: string) => Date.parse(day);
  let at = $state(untrack(() => past.length - 1));
  let held = $state.raw<Gathered | null>(null);
  let track: HTMLElement;
  const first = $derived(when(past[0]?.[2] ?? ""));
  const span = $derived(Math.max(1, when(past.at(-1)?.[2] ?? "") - first));
  const left = (day: string) => ((when(day) - first) / span) * 100;
  const now = $derived(past[at]);

  function seek(event: PointerEvent) {
    const rect = track.getBoundingClientRect();
    const wanted = ((event.clientX - rect.left) / rect.width) * 100;
    let best = 0;
    for (const [i, row] of past.entries()) {
      if (
        Math.abs(left(row[2]) - wanted) <
        Math.abs(left(past[best]?.[2] ?? "") - wanted)
      ) {
        best = i;
      }
    }
    at = best;
  }

  $effect(() => {
    const path = now?.[0];
    if (path == null) {
      return;
    }
    let isStale = false;
    const timer = setTimeout(
      async () => {
        const found = await gather(path).catch(() => null);
        if (!isStale) {
          held = found;
        }
      },
      untrack(() => held) == null ? 0 : 90,
    );
    return () => {
      isStale = true;
      clearTimeout(timer);
    };
  });
</script>

<div class="split">
  <div class="rail">{@render intro()}</div>
  <div>
    <h2>Election by election</h2>
    <div
      class="track"
      role="presentation"
      bind:this={track}
      onpointerdown={(event) => {
        track.setPointerCapture(event.pointerId);
        seek(event);
      }}
      onpointermove={(event) => {
        if (event.buttons === 1) seek(event);
      }}
    >
      {#each past as [path, , day, color], i (path)}
        <i
          class={{ on: i === at }}
          style:left="{left(day)}%"
          style:background={tint(color, 7)}
        ></i>
      {/each}
      <input
        type="range"
        min="0"
        max={past.length - 1}
        bind:value={at}
        aria-label="Election"
        aria-valuetext={now?.[1]}
      />
    </div>
    <p class="ends">
      <span>{past[0]?.[2].slice(0, 4)}</span><span>
        {past.at(-1)?.[2].slice(0, 4)}
      </span>
    </p>
    {#if now != null}
      <p class="now">
        <strong>{now[2].slice(0, 4)}</strong><span>
          <a href="/{now[0]}">{now[1]}</a><br /><span class="quiet">
            {date(now[2])}. {now[4]} came first.
          </span>
        </span>
      </p>
    {/if}
  </div>
</div>
<div class="hold">
  {#if held != null}
    {#key held}<Winners {held} isCompact />{/key}
  {/if}
</div>

<style>
  .track {
    position: relative;
    height: 3rem;
    cursor: ew-resize;
    touch-action: pan-y;
    margin-inline: 3px;
  }
  .track::before {
    content: "";
    position: absolute;
    inset: 50% 0 auto;
    border-top: 1px solid var(--line);
  }
  i {
    position: absolute;
    top: 50%;
    width: 4px;
    height: 0.9rem;
    translate: -50% -50%;
    opacity: 0.75;
  }
  .on {
    height: 2.4rem;
    width: 5px;
    opacity: 1;
    outline: 2px solid var(--paper);
    z-index: 1;
  }
  input {
    position: absolute;
    inset: 0;
    opacity: 0;
    pointer-events: none;
  }
  .track:has(input:focus-visible) {
    outline: 2px solid var(--ink);
    outline-offset: 2px;
  }
  .ends {
    display: flex;
    justify-content: space-between;
    max-width: none;
    margin: 0;
    font-size: 0.875rem;
    color: var(--quiet);
  }
  .now {
    display: flex;
    align-items: center;
    gap: 1rem;
    margin: 0.75rem 0 0;
    max-width: none;
  }
  .now strong {
    font-size: clamp(2.6rem, 6vw, 4rem);
    line-height: 1;
    letter-spacing: -0.02em;
  }
  .hold {
    min-height: min(60vh, 40rem);
  }
  @media (min-width: 64rem) {
    .hold {
      display: grid;
    }
    .hold > :global(:is(.board, .sheet)) {
      margin: -1px calc(-1 * var(--pad)) 0;
    }
  }
</style>
