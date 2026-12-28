<script lang="ts">
  import type { ContestRow, Election, ElectionRow } from "./data";
  import { date, number, percent, tint } from "./format";
  import Pager from "./Pager.svelte";
  import Trail from "./Trail.svelte";
  import Winners, { type Gathered } from "./Winners.svelte";

  let {
    path,
    election,
    held,
  }: { path: string; election: Election; held: Gathered | null } = $props();

  const isBeside = $derived(
    held != null &&
      held.single == null &&
      held.races.length === 0 &&
      held.layers.length > 0,
  );

  $effect(() => {
    document.title = `${election.n}, Elections Archive`;
  });
</script>

<Trail up={election.up} />
{#snippet intro()}
  <h1>{election.n}</h1>
  <p class="quiet">
    {date(election.d, election.q)}{#if
      election.d2 != null && election.d2 !== election.d
    }
      &nbsp;to {date(election.d2)}
    {/if}{#if election.v?.voters != null && election.v.registered}
      . Turnout {percent(election.v.voters / election.v.registered)}:
      {number(election.v.voters)} of {number(election.v.registered)} registered
      voters.
    {/if}
  </p>
{/snippet}

{#if !isBeside}{@render intro()}{/if}

{#if held != null}
  {#key path}<Winners {held} intro={isBeside ? intro : undefined} />{/key}
{/if}

{#if election.c != null && held?.single == null}
  {#key path}
    <Pager
      name="Contests"
      {path}
      tag="c"
      first={election.c}
      total={election.cn ?? 0}
      noun="contests"
    >
      {#snippet head()}
        <tr>
          <th>Contest</th>
          <th>Most votes</th>
          <th class="n">Votes</th>
          <th class="n">Share</th>
        </tr>
      {/snippet}
      {#snippet row([
        to,
        name,
        ,
        leader,
        party,
        color,
        share,
        votes,
        won,
      ]: ContestRow)}
        <tr>
          <td><a href="/{to}">{name ?? to.split("/").at(-1)}</a></td>
          <td>
            {#if leader != null}
              <span class="chip" style:background={tint(color, 7)}></span
              ><span class={{ won: won === "1" }}>{leader}</span>{#if
                party != null && !leader.startsWith(party)
              }
                &ensp;<span class="quiet">{party}</span>
              {/if}
            {/if}
          </td>
          <td class="n">{number(votes)}</td>
          <td class="n">{share == null ? "" : `${share}%`}</td>
        </tr>
      {/snippet}
    </Pager>
  {/key}
{/if}

{#if election.s != null}
  {#key path}
    <Pager
      name="Held as part of this election"
      {path}
      tag="s"
      first={election.s}
      total={election.sn ?? 0}
      noun="elections"
    >
      {#snippet head()}
        <tr>
          <th>Election</th>
          <th class="n">Contests</th>
        </tr>
      {/snippet}
      {#snippet row([to, name, , contests]: ElectionRow)}
        <tr>
          <td><a href="/{to}">{name}</a></td>
          <td class="n">{contests === "0" ? "" : number(contests)}</td>
        </tr>
      {/snippet}
    </Pager>
  {/key}
{/if}
