<script lang="ts">
  import Bars from "./Bars.svelte";
  import { number, percent, tint } from "./format";
  import midterms from "./midterms.json";

  type Option = [
    name: string,
    party: string | null,
    votes: number,
    won: number,
  ];
  const data = midterms as unknown as {
    races: Array<{
      p: string;
      n: string;
      s: string;
      j: string | null;
      k: string;
      b: string;
      o: Array<Option>;
    }>;
  };
  const GRID = [
    "AK..................ME",
    "..................VTNH",
    "WAIDMTNDMNILWIMINYRIMA",
    "ORNVWYSDIAINOHPANJCT",
    "CAUTCONEMOKYWVVAMDDE",
    "..AZNMKSARTNNCSCDC",
    "......OKLAMSALGA",
    "HI....TX........FL",
    "MPGUAS............PRVI",
  ];
  const KINDS = {
    senate: "Senate",
    governor: "Governors",
    house: "House and delegates",
  } as const;
  type Kind = keyof typeof KINDS;
  const PARTY: Record<string, string> = {
    Democratic: "#2468c8",
    Republican: "#c9202c",
  };
  const color = (party: string | null | undefined) =>
    PARTY[party ?? ""] ?? "#7a6a9b";

  const races = data.races.map((race) => {
    const top = race.o.toSorted((a, b) => b[2] - a[2]);
    let total = 0;
    for (const option of top) {
      total += option[2];
    }
    const won = race.o.find((option) => option[3] === 1);
    return {
      ...race,
      kind: race.k as Kind,
      top,
      total,
      won,
      lead: won ?? top[0],
    };
  });
  const tiles = GRID.flatMap((line, row) =>
    (line.match(/../gu) ?? []).flatMap((code, column) =>
      code === ".."
        ? []
        : [
            {
              code,
              row,
              column,
              senate: races.filter(
                (race) => race.s === code && race.kind === "senate",
              ),
              governor: races.filter(
                (race) => race.s === code && race.kind === "governor",
              ),
            },
          ],
    ),
  );
  const tally = (Object.keys(KINDS) as Array<Kind>).map((kind) => {
    const count = new Map<string, number>();
    for (const race of races) {
      if (race.kind === kind && race.lead != null) {
        const party =
          race.lead[1] === "Democratic" || race.lead[1] === "Republican"
            ? race.lead[1]
            : "Other";
        count.set(party, (count.get(party) ?? 0) + 1);
      }
    }
    return {
      kind,
      count: ["Democratic", "Other", "Republican"].flatMap((party) =>
        count.has(party) ? [{ party, seats: count.get(party) ?? 0 }] : [],
      ),
    };
  });

  let region = $state<string | null>(null);
  let kind = $state<Kind>("senate");
  let open = $state<string | null>(null);
  const list = $derived(
    region == null
      ? races.filter((race) => race.kind === kind)
      : races.filter((race) => race.s === region),
  );
</script>

<h1>2026 United States midterms</h1>
<p>
  A state-by-state preview of every Senate, House, and governor’s race on
  November 3, 2026, all on one page.
</p>

<div class="board">
  <aside>
    {#each tally as row (row.kind)}
      <div>
        <h2>{KINDS[row.kind]}</h2>
        <div class="stack">
          {#each row.count as part (part.party)}
            <span
              style:flex-grow={part.seats}
              style:background={color(part.party)}
            >
              {part.seats}
            </span>
          {/each}
        </div>
        <p class="quiet">
          {row.count.map((part) => `${part.party} ${part.seats}`).join(", ")}
        </p>
      </div>
    {/each}
    <p class="quiet">
      Counts include races where the leader had not yet been declared the
      winner.
    </p>
  </aside>
  <div class="stage">
    <h2>Pick a state or territory</h2>
    <div class="grid">
      {#each tiles as tile (tile.code)}
        <button
          style:grid-row={tile.row + 1}
          style:grid-column={tile.column + 1}
          aria-pressed={region === tile.code}
          onclick={() => {
            region = region === tile.code ? null : tile.code;
            open = null;
          }}
        >
          {tile.code}
          <span>
            {#each [...tile.senate, ...tile.governor] as race (race.p)}
              <i style:background={color(race.lead?.[1])}>
                {race.kind === "senate" ? "S" : "G"}
              </i>
            {/each}
          </span>
        </button>
      {/each}
    </div>
    <p class="quiet">
      S marks the Senate race, and G marks the governor’s race.
    </p>
  </div>
</div>

<section class="split">
  <div class="rail">
    {#if region == null}
      <h2>Every race</h2>
      <div class="tabs">
        {#each Object.entries(KINDS) as [key, name] (key)}
          <button
            aria-pressed={kind === key}
            onclick={() => {
              kind = key as Kind;
              open = null;
            }}
          >
            {name}
          </button>
        {/each}
      </div>
    {:else}
      <h2>{list[0]?.j ?? region}</h2>
      <p><button onclick={() => (region = null)}>Show every state</button></p>
    {/if}
  </div>

  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th>Race</th>
          <th>Winner or leader</th>
          <th class="n">Votes</th>
          <th class="n">Share</th>
          <th class="n">Lead</th>
        </tr>
      </thead>
      <tbody>
        {#each list as race (race.p)}
          {const share = $derived((race.lead?.[2] ?? 0) / (race.total || 1))}
          <tr>
            <td>
              <button
                class="race"
                aria-expanded={open === race.p}
                onclick={() => (open = open === race.p ? null : race.p)}
              >
                {race.n}
              </button>
            </td>
            <td>
              <span class="chip" style:background={color(race.lead?.[1])}></span
              ><span class={{ won: race.won != null }}>
                {race.lead?.[0]}
              </span>&ensp;<span class="quiet">{race.lead?.[1] ?? ""}</span>
            </td>
            <td class="n">{race.total === 0 ? "" : number(race.lead?.[2])}</td>
            <td class="n">{race.total === 0 ? "" : percent(share)}</td>
            <td class="n">
              {race.total === 0
                ? ""
                : percent(
                    ((race.top[0]?.[2] ?? 0) - (race.top[1]?.[2] ?? 0)) /
                      race.total,
                  )}
            </td>
          </tr>
          {#if open === race.p}
            <tr>
              <td colspan="5">
                <Bars
                  rows={race.top.map((option, i) => ({
                    name: option[0],
                    party: option[1],
                    color:
                      option[1] == null ? tint(null, i + 5) : color(option[1]),
                    votes: option[2],
                    share: race.total === 0 ? null : option[2] / race.total,
                    seats: null,
                    isWinner: option[3] === 1,
                  }))}
                />
                <p class="quiet">Source: {race.b}</p>
              </td>
            </tr>
          {/if}
        {/each}
      </tbody>
    </table>
  </div>
</section>

<style>
  aside h2 {
    font-size: 1.2rem;
    margin: 1rem 0 0.5rem;
  }
  aside p {
    margin: 0.35rem 0;
  }
  .stage h2 {
    margin: 0.25rem 0 0.75rem;
    font-size: 1.2rem;
  }
  .stack {
    display: flex;
    gap: 2px;
  }
  .stack span {
    color: #fff;
    font-weight: 700;
    padding: 0.35rem 0.5rem;
    min-width: 2.2rem;
  }
  .stack span:last-child {
    text-align: right;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(11, minmax(0, 1fr));
    gap: 0.3rem;
  }
  .grid button {
    padding: 0.25rem 0.35rem;
    min-height: 3.4rem;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: start;
    line-height: 1.2;
  }
  .grid span {
    display: flex;
    flex-wrap: wrap;
    gap: 2px;
  }
  i {
    font-style: normal;
    font-weight: 700;
    color: #fff;
    padding: 0 0.3em;
    border-radius: 0.15em;
    font-size: 0.85em;
  }
  .race {
    border: 0;
    padding: 0;
    text-align: left;
    border-radius: 0;
    text-decoration: underline;
    text-decoration-color: var(--line);
    text-underline-offset: 0.2em;
  }
  @media (max-width: 40rem) {
    .grid button {
      padding: 0.15rem;
      min-height: 3rem;
      font-size: 0.85rem;
    }
    i {
      padding: 0 0.15em;
    }
  }
</style>
