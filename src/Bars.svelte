<script lang="ts">
  import { number, percent, title, tint } from "./format";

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

  let isOpen = $state(false);
  const most = $derived(Math.max(...rows.map((row) => row.share ?? 0), 0.0001));
  const hasSeats = $derived(rows.some((row) => (row.seats ?? 0) > 0));
  const hasVotes = $derived(rows.some((row) => row.votes != null));
</script>

<div class="scroll">
  <table>
    <thead>
      <tr>
        <th>Candidate or party</th>
        {#if hasVotes}
          <th class="n">{title(unit)}</th>
          <th class="n">Share</th>
          <th class="bar"></th>
        {/if}
        {#if hasSeats}<th class="n">Seats</th>{/if}
      </tr>
    </thead>
    <tbody>
      {#each isOpen ? rows : rows.slice(0, 12) as row, i (i)}
        <tr>
          <td>
            <span class={{ won: row.isWinner }}>
              {row.name ?? "Not recorded"}
            </span>{#if
              row.party != null && !(row.name ?? "").startsWith(row.party)
            }
              &ensp;<span class="quiet">{row.party}</span>
            {/if}{#if row.note}&ensp;<span class="quiet">{row.note}</span>{/if}
          </td>
          {#if hasVotes}
            <td class="n">{number(row.votes)}</td>
            <td class="n">{percent(row.share)}</td>
            <td class="bar">
              <div
                style:width="{((row.share ?? 0) / most) * 100}%"
                style:background={tint(row.color, i)}
              ></div>
            </td>
          {/if}
          {#if hasSeats}<td class="n">{number(row.seats)}</td>{/if}
        </tr>
      {/each}
    </tbody>
  </table>
</div>
{#if rows.length > 12 && !isOpen}
  <p>
    <button onclick={() => (isOpen = true)}>
      Show all {number(rows.length)}
    </button>
  </p>
{/if}

<style>
  .bar {
    width: 34%;
    min-width: 5rem;
  }
  .bar div {
    height: 0.85rem;
    border-radius: 0 0.15rem 0.15rem 0;
    min-width: 1px;
  }
</style>
