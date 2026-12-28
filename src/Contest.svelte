<script lang="ts">
  import Bars from "./Bars.svelte";
  import { home, page, rest, type Contest, type ElectionRow } from "./data";
  import { date, flip, number, percent, title } from "./format";
  import Places from "./Places.svelte";
  import Slate from "./Slate.svelte";
  import Trail from "./Trail.svelte";

  let {
    path,
    contest,
    isInner = false,
    isCompact = false,
  }: {
    path: string;
    contest: Contest;
    isInner?: boolean;
    isCompact?: boolean;
  } = $props();

  const UNITS: Record<number, string> = {
    11: "Electoral votes",
    12: "Delegate equivalents",
    13: "Vote share",
    16: "Seats",
    26: "Quota",
    27: "Delegates",
    28: "Delegates",
    29: "Delegates",
    30: "Delegation votes",
  };
  const FACTS: Record<string, string> = {
    2: "Registered voters",
    3: "Ballots cast",
    4: "Valid votes",
    5: "Invalid ballots",
    6: "Blank ballots",
  };
  const options = $derived(contest.o ?? []);
  const total = $derived.by(() => {
    let sum = 0;
    for (const option of options) {
      sum += option[6] === "1" ? 0 : Number(option[3] ?? 0);
    }
    return sum;
  });
  async function parts() {
    const [above] = contest.up?.at(-1) ?? [];
    const election = above == null ? null : await page(above);
    if (above == null || election?.t !== "e") {
      return null;
    }
    const race = election.r?.find(
      (held) => held.path === path || held.path === `/${path}`,
    );
    const subs =
      election.s == null
        ? []
        : [
            ...election.s,
            ...(await rest<ElectionRow>(above, "s", election.sn ?? 0)),
          ];
    const slug = path.slice(above.length + 1);
    return {
      race,
      subs: subs
        .filter(([to]) => to.split("/").length === above.split("/").length + 1)
        .map(([to, name]) => ({ to: `${to}/${slug}`, name })),
    };
  }
  const isShare = $derived(contest.m === 13);
  const line = ([
    name,
    party,
    color,
    votes,
    seats,
    won,
    ,
    incumbent,
    kind,
  ]: (typeof options)[number]) => ({
    name: flip(name, kind),
    party,
    color,
    votes: votes == null ? null : Number(votes),
    share: votes == null || total === 0 ? null : Number(votes) / total,
    seats: seats == null || contest.g === 1 ? null : Number(seats),
    isWinner: won === "1",
    note: incumbent === "1" ? "Incumbent" : undefined,
  });
  const isLink = $derived(contest.bu != null && /^https?:/u.test(contest.bu));

  $effect(() => {
    if (isInner) {
      return;
    }
    document.title = `${contest.n}, Elections Archive`;
  });
</script>

{#if !isInner}
  <Trail up={contest.up} />
  <h1>{contest.n}</h1>
  <p class="quiet">
    {date(contest.d, contest.q)}{#if contest.g != null && contest.g > 1}
      . {number(contest.g)}
      {contest.k === "elector_slate" ? "electoral votes" : "seats"}
    {/if}{#if contest.w != null && contest.w > 1}. Round {contest.w}{/if}{#if
      contest.st === "preliminary"
    }
      . Preliminary count
    {/if}
  </p>
{/if}

{#snippet slate()}
  {#if options.length === 0}
    {#await parts()}
      <p class="quiet">Loading…</p>
    {:then found}
      {#if found?.race?.options != null}
        <Slate
          rows={found.race.options.map((option) => ({
            name: option.l,
            party: option.s,
            color: option.c,
            votes: option.v,
            share: option.p,
            seats: null,
            isWinner: (option.n ?? 0) > 0,
          }))}
        />
        {#if found.subs.length > 0}
          <h2>By state or region</h2>
          <ul>
            {#each found.subs as part (part.to)}
              <li><a href="/{part.to}">{part.name}</a></li>
            {/each}
          </ul>
        {/if}
      {:else}
        <p>The archive has no vote counts for this contest.</p>
      {/if}
    {/await}
  {:else}
    <Slate
      unit={contest.m == null ? "Votes" : (UNITS[contest.m] ?? "Votes")}
      rows={options.filter((option) => option[6] !== "1").map(line)}
    />
    {#if options.some((option) => option[6] === "1")}
      <h2>Candidates on the lists</h2>
      <Bars
        unit="Personal votes"
        rows={options
          .filter((option) => option[6] === "1")
          .map((option) => ({ ...line(option), share: null }))}
      />
    {/if}
  {/if}
{/snippet}

{#snippet facts()}
  {#if contest.a != null && !isShare}
    <dl>
      {#each Object.entries(contest.a) as [fact, value] (fact)}
        <div>
          <dt>{FACTS[fact]}</dt>
          <dd>{number(value)}</dd>
        </div>
      {/each}
      {#if contest.a[2] && contest.a[3]}
        <div>
          <dt>Turnout</dt>
          <dd>{percent(contest.a[3] / contest.a[2])}</dd>
        </div>
      {/if}
    </dl>
  {/if}

  {#if contest.b != null}
    <p class="quiet">
      Source:
      {#if isLink}
        <a href={contest.bu}>{contest.b}</a>
      {:else}
        {contest.b}
      {/if}{#if contest.bt != null && contest.bt !== contest.b}
        , {contest.bt}
      {/if}{#if contest.st != null}. {title(contest.st)} count{/if}.
    </p>
  {/if}
{/snippet}

{#if contest.l != null && contest.l.length > 0}
  {#await home() then site}
    {#key path}
      <Places {path} {contest} {site} {slate} {facts} {isCompact} />
    {/key}
  {/await}
{:else}
  <div class="split sheet">
    <div class="rail">{@render facts()}</div>
    <div>{@render slate()}</div>
  </div>
{/if}

<style>
  .sheet {
    display: flex;
    flex-direction: column-reverse;
  }
  @media (min-width: 64rem) {
    .sheet {
      display: grid;
      margin-top: 1rem;
    }
  }
  ul {
    list-style: none;
    padding: 0;
    columns: 18rem;
  }
  dl {
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem 2rem;
    margin: 1.25rem 0;
  }
  dt {
    color: var(--quiet);
  }
  dd {
    margin: 0;
    font-size: 1.25rem;
    font-weight: 650;
  }
</style>
