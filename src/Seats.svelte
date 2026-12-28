<script lang="ts">
  import type { Race } from "./data";
  import { number, tint } from "./format";
  import Slate from "./Slate.svelte";

  let { race }: { race: Race } = $props();

  const options = $derived(race.options ?? []);
  const seated = $derived(
    (race.size ?? 0) > 1
      ? options
          .filter((option) => (option.n ?? 0) > 0)
          .toSorted((a, b) => (b.n ?? 0) - (a.n ?? 0))
      : [],
  );
</script>

<section>
  <h2>
    {#if race.path != null}
      <a href="/{race.path}">{race.name}</a>
    {:else}
      {race.name}
    {/if}
  </h2>
  {#if seated.length > 1}
    <div class="pair">
      {#each seated.slice(0, 2) as option (option.l)}
        <p>
          <strong>{number(option.n)}</strong><span>
            <i style:background={tint(option.c, options.indexOf(option))}></i
            >{option.s ?? option.l}
          </span>
        </p>
      {/each}
    </div>
    <div
      class="stack"
      role="img"
      aria-label={seated.map((option) => `${option.l} ${option.n}`).join(", ")}
    >
      {#each
        seated.length > 2
          ? [seated[0], ...seated.slice(2), seated[1]]
          : seated as option (option?.l)
      }
        <span
          style:flex-grow={option?.n}
          style:background={
            option == null ? null : tint(option.c, options.indexOf(option))
          }
        ></span>
      {/each}
    </div>
  {/if}
  <Slate
    rows={options.map((option) => ({
      name: option.l,
      party: option.s === option.l ? null : option.s,
      color: option.c,
      votes: option.v,
      share: option.p,
      seats: race.size === 1 ? null : option.n,
      isWinner: race.size === 1 && (option.n ?? 0) > 0,
    }))}
  />
</section>

<style>
  section + :global(section) {
    margin-top: 1.75rem;
  }
  h2 {
    margin: 0 0 0.4rem;
    font-size: 1.2rem;
  }
  .pair {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
  }
  .pair p {
    margin: 0;
    display: grid;
    line-height: 1.2;
  }
  .pair p + p {
    text-align: right;
  }
  .pair strong {
    font-size: 1.9rem;
    line-height: 1.05;
  }
  i {
    display: inline-block;
    width: 0.65em;
    height: 0.65em;
    margin-right: 0.4em;
  }
  .stack {
    display: flex;
    gap: 1px;
    height: 0.75rem;
    margin: 0.4rem 0 0.75rem;
  }
  .stack span {
    min-width: 1px;
    flex-basis: 0;
  }
</style>
