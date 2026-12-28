<script lang="ts">
  import { number, percent, tint } from "./format";

  let {
    rows,
    unit = "Votes",
  }: {
    unit?: string;
    rows: Array<{
      name: string | null;
      party: string | null;
      color: string | null;
      votes: number | null;
      share: number | null;
      seats: number | null;
      isWinner: boolean;
      note?: string;
    }>;
  } = $props();

  const FIRST = 8;
  let isOpen = $state(false);
  const hasSeats = $derived(rows.some((row) => (row.seats ?? 0) > 0));
  const initials = (name: string | null) =>
    (name ?? "?")
      .replace(/,? (?:jr|sr|ii|iii|iv)\.?$/iu, "")
      .split(/\s+/u)
      .filter((word) => /^\p{L}/u.test(word))
      .map((word) => word.charAt(0))
      .filter((_, i, all) => i === 0 || i === all.length - 1)
      .join("")
      .toUpperCase();
</script>

<div class="head">
  <span>Candidate or party</span><span>{unit}{#if hasSeats}, seats{/if}</span>
</div>
<ol>
  {#each isOpen ? rows : rows.slice(0, FIRST) as row, i (i)}
    <li class={{ winner: row.isWinner }}>
      <span
        class="face"
        style:border-color={tint(row.color, i)}
        style:background="color-mix(in oklab, {tint(
          row.color,
          i,
        )} 22%, var(--paper))"
      >
        {initials(row.name)}
      </span>
      <span class="who">
        <strong>
          <span class={{ won: row.isWinner }}>
            {row.name ?? "Not recorded"}
          </span>
        </strong><small>
          {#if row.party != null && !(row.name ?? "").startsWith(row.party)}
            <i style:background={tint(row.color, i)}></i>{row.party}
          {/if}{#if row.note}&ensp;{row.note}{/if}
        </small>
      </span>
      <span class="count">
        <strong>
          {row.share == null ? number(row.votes) : percent(row.share)}
        </strong><small>
          {#if row.share != null}{number(row.votes)}{/if}{#if
            (row.seats ?? 0) > 0
          }
            &ensp;<b>{number(row.seats)}</b>
          {/if}
        </small>
      </span>
      <span class="bar">
        <span
          style:width="{(row.share ?? 0) * 100}%"
          style:background={tint(row.color, i)}
        ></span>
      </span>
    </li>
  {/each}
</ol>
{#if rows.length > FIRST && !isOpen}
  <p>
    <button onclick={() => (isOpen = true)}>
      Show all {number(rows.length)}
    </button>
  </p>
{/if}

<style>
  .head {
    display: flex;
    justify-content: space-between;
    font-size: 0.875rem;
    color: var(--quiet);
    padding: 0.4rem 0;
    border-bottom: 1px solid var(--edge);
  }
  ol {
    list-style: none;
    margin: 0;
    padding: 0;
  }
  li {
    display: grid;
    grid-template-columns: auto 1fr auto;
    gap: 0.35rem 0.7rem;
    align-items: center;
    padding: 0.6rem 0;
    border-bottom: 1px solid var(--line);
  }
  .face {
    width: 2.4rem;
    height: 2.4rem;
    display: grid;
    place-items: center;
    border: 2px solid;
    border-radius: 0.2rem;
    font-weight: 700;
    font-size: 0.9rem;
  }
  .who,
  .count {
    display: grid;
    line-height: 1.25;
  }
  .count {
    text-align: right;
  }
  strong {
    font-size: 1.1rem;
    font-weight: 650;
  }
  small {
    color: var(--quiet);
    font-size: 0.875rem;
    min-height: 1.1em;
  }
  small b {
    color: var(--ink);
  }
  i {
    display: inline-block;
    width: 0.6em;
    height: 0.6em;
    margin-right: 0.35em;
  }
  .bar {
    grid-column: 1 / -1;
    height: 4px;
    background: var(--raised);
  }
  .bar span {
    display: block;
    height: 100%;
  }
</style>
