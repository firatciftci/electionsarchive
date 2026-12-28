<script lang="ts">
  import { untrack, type Snippet } from "svelte";
  import Slate from "./Slate.svelte";
  import {
    crop,
    rows,
    shapes,
    type Contest,
    type Home,
    type Level,
    type Row,
  } from "./data";
  import { flip, number, percent, tint, title } from "./format";
  import Shape from "./Shape.svelte";

  let {
    path,
    contest,
    site,
    slate,
    facts,
    isCompact = false,
  }: {
    path: string;
    contest: Contest;
    site: Home;
    slate: Snippet;
    facts: Snippet;
    isCompact?: boolean;
  } = $props();

  const PARTS = 12;
  const options = $derived(contest.o ?? []);
  const levels = $derived(contest.l ?? []);
  const counted = (option: number) => options[option]?.[6] !== "1";
  const finest = $derived(
    Math.max(
      0,
      levels.findLastIndex(
        (held) => held.n <= 6000 && site.maps[held.s] != null,
      ),
    ),
  );
  let chosen = $state<number>();
  let mapped = $state<number>();
  const level = $derived(chosen ?? mapped ?? finest);
  let area = $state<number | null>(null);
  let query = $state("");
  let shown = $state(60);
  let parts = $state(PARTS);

  const chunks = (held: Level) =>
    Array.from({ length: Math.ceil(held.n / held.z) }, (_, i) => i);

  async function open(at: number, limit: number) {
    const held = levels[at];
    if (held == null) {
      return null;
    }
    const { maps, schemes } = site;
    const all = await rows(
      path,
      at,
      chunks(held).slice(0, limit),
      options.length,
      counted,
    );
    const map = await shapes(maps, held.s, contest.d).catch(() => null);
    const by = new Map(
      all.flatMap((row) =>
        row.area == null ? [] : [[row.area, row] as const],
      ),
    );
    return {
      all,
      by,
      noun: schemes[held.s] ?? "place",
      map:
        map != null && map.k.some((key) => by.has(key))
          ? crop(map, (key) => by.has(key))
          : null,
    };
  }

  async function settle() {
    for (let at = finest; at >= 0; at--) {
      const held = await open(at, parts).catch(() => null);
      if (held?.map != null) {
        return at;
      }
    }
    return finest;
  }
  void untrack(settle).then((at) => (mapped = at));
  const results = $derived(
    chosen == null && mapped == null
      ? new Promise<null>(() => {})
      : open(level, parts),
  );

  async function within(parent: number) {
    const at = levels.findIndex(
      (held, i) => i > level && held.p.some((first) => first === parent),
    );
    const finer = at === -1 ? levels.length - 1 : at;
    const held = levels[finer];
    if (held == null || finer <= level) {
      return null;
    }
    const last = held.p.lastIndexOf(parent);
    const first = held.p.indexOf(parent);
    let wanted =
      first === -1 ? [] : chunks(held).slice(Math.max(0, first - 1), last + 1);
    if (first === -1) {
      wanted = held.n / held.z <= 6 ? chunks(held) : [];
    }
    const found = (
      await rows(path, finer, wanted, options.length, counted)
    ).filter((row) => row.parent === parent);
    const { schemes } = site;
    return found.length === 0
      ? null
      : { found, noun: schemes[held.s] ?? "place" };
  }

  const paint = (row: Row | undefined) =>
    row == null || row.total === 0
      ? null
      : row.lead === -1
        ? { color: "var(--quiet)", opacity: 0.5 }
        : {
            color: tint(options[row.lead]?.[2], row.lead),
            opacity: Math.min(1, 0.4 + row.margin * 1.4),
          };
  const called = (option: number) =>
    flip(options[option]?.[0] ?? null, options[option]?.[8] ?? "");
  const leader = (row: Row) =>
    row.lead === -1
      ? row.total > 0
        ? "Tied"
        : "No votes"
      : (called(row.lead) ?? "Not recorded");
  const lines = (row: Row) =>
    options
      .flatMap((option, i) =>
        counted(i) && (row.votes[i] ?? 0) > 0
          ? [
              {
                name: called(i),
                party: option[1],
                color: tint(option[2], i),
                votes: row.votes[i] ?? 0,
                share: row.total === 0 ? null : (row.votes[i] ?? 0) / row.total,
                seats: null,
                isWinner: false,
              },
            ]
          : [],
      )
      .toSorted((a, b) => b.votes - a.votes);
</script>

{#snippet table(list: Array<Row>, noun: string, isOpenable: boolean)}
  <div class="scroll">
    <table>
      <thead>
        <tr>
          <th>{title(noun)}</th>
          <th>Most votes</th>
          <th class="n">Votes</th>
          <th class="n">Share</th>
          <th class="n">Lead</th>
          <th class="n">Total</th>
        </tr>
      </thead>
      <tbody>
        {#each list as row, i (i)}
          <tr
            class={{
              held: isOpenable && row.area != null && row.area === area,
            }}
          >
            <td>
              {#if isOpenable && row.area != null}
                <button class="place" onclick={() => (area = row.area)}>
                  {row.name}
                </button>
              {:else}
                {row.name}
              {/if}
            </td>
            <td class="who">
              {#if row.lead !== -1}
                <span
                  class="chip"
                  style:background={tint(options[row.lead]?.[2], row.lead)}
                ></span>
              {/if}{leader(row)}
            </td>
            <td class="n">
              {row.lead === -1 ? "" : number(row.votes[row.lead])}
            </td>
            <td class="n">
              {row.lead === -1
                ? ""
                : percent((row.votes[row.lead] ?? 0) / row.total)}
            </td>
            <td class="n">{percent(row.margin)}</td>
            <td class="n">{number(row.total)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/snippet}

<div class="board">
  <aside>
    {#if area == null}
      {@render slate()}
      {@render facts()}
    {:else}
      {#await results then held}
        {const row = $derived(area == null ? undefined : held?.by.get(area))}
        {#if row != null}
          <section aria-live="polite">
            <h2>{row.name}</h2>
            <Slate rows={lines(row)} />
            {#if row.facts[2] && row.facts[3]}
              <p class="quiet">
                Turnout {percent(row.facts[3] / row.facts[2])}:
                {number(row.facts[3])} of {number(row.facts[2])} registered
                voters.
              </p>
            {/if}
            <p>
              <button onclick={() => (area = null)}>Close {row.name}</button>
            </p>
          </section>
        {/if}
      {/await}
    {/if}
  </aside>
  <div class="stage">
    {#if levels.length > 1}
      <div class="tabs">
        {#each levels as held, i (held.s)}
          <button
            aria-pressed={i === level}
            onclick={() => {
              chosen = i;
              area = null;
              shown = 60;
              parts = PARTS;
              query = "";
            }}
          >
            {title(site.schemes[held.s] ?? held.s)}
            <span>{number(held.n)}</span>
          </button>
        {/each}
      </div>
    {/if}
    {#await results}
      <p class="quiet frame">Loading results…</p>
    {:then held}
      {#if held?.map != null}
        <Shape
          shapes={held.map}
          credits={site.credits?.[levels[level]?.s ?? ""]}
          picked={area}
          label="Map of results by {held.noun}"
          fill={(key) => paint(held.by.get(key))}
          name={(key) => {
            const at = held.by.get(key);
            return at == null
              ? null
              : `${at.name}: ${leader(at)}${at.lead === -1 ? "" : `, ahead by ${percent(at.margin)}`}`;
          }}
          pick={(key) => (area = key)}
        />
      {:else}
        <p class="quiet frame">
          No map covers these places. Select a place in the table to see its
          vote count.
        </p>
      {/if}
    {:catch}
      <p class="quiet frame">The map didn’t load.</p>
    {/await}
  </div>
</div>

{#if !isCompact}
  {#await results}
    <p class="quiet wait">Loading results…</p>
  {:then held}
    {#if held != null}
      {const list = $derived(
        query === ""
          ? held.all
          : held.all.filter((row) =>
              row.name.toLowerCase().includes(query.toLowerCase()),
            ),
      )}
      {const row = $derived(area == null ? undefined : held.by.get(area))}
      {#if row != null && area != null}
        {#await within(area) then inner}
          {#if inner != null}
            <section class="split">
              <div class="rail"><h2>Inside {row.name}</h2></div>
              <div>
                {@render table(inner.found.slice(0, 400), inner.noun, false)}
                {#if inner.found.length > 400}
                  <p class="quiet">
                    First 400 of {number(inner.found.length)}.
                  </p>
                {/if}
              </div>
            </section>
          {/if}
        {/await}
      {/if}
      <section class="split">
        <div class="rail">
          <h2>Results by {held.noun}</h2>
          {#if held.all.length > 20}
            <input
              type="search"
              placeholder="Filter {number(held.all.length)} places"
              aria-label="Filter places"
              bind:value={query}
            />
          {/if}
        </div>
        <div>
          {@render table(list.slice(0, shown), held.noun, true)}
          {#if list.length > shown}
            <p>
              <button onclick={() => (shown += 200)}>Show more</button>
              <span class="quiet">
                {number(shown)} of {number(list.length)}
              </span>
            </p>
          {:else if (levels[level]?.n ?? 0) > held.all.length}
            <p>
              <button onclick={() => (parts += PARTS)}>Load more</button>
              <span class="quiet">
                {number(held.all.length)} of {number(levels[level]?.n)}
              </span>
            </p>
          {/if}
        </div>
      </section>
    {/if}
  {:catch}
    <p>
      These results didn’t load. Check your connection, then reload the page.
    </p>
  {/await}
{/if}

<style>
  .place {
    border: 0;
    padding: 0;
    border-radius: 0;
    text-align: left;
    text-decoration: underline;
    text-decoration-color: var(--line);
    text-underline-offset: 0.2em;
  }
  .held td {
    background: var(--raised);
  }
  .who {
    white-space: nowrap;
  }
</style>
