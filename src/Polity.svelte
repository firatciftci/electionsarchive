<script lang="ts">
  import type { ElectionRow, PlaceRow, Polity } from "./data";
  import { date, number, title } from "./format";
  import Pager from "./Pager.svelte";
  import Timeline from "./Timeline.svelte";
  import Trail from "./Trail.svelte";

  let { path, polity }: { path: string; polity: Polity } = $props();

  $effect(() => {
    document.title = `${polity.n} elections, Elections Archive`;
  });
</script>

<Trail up={polity.up} />
{#snippet intro()}
  <h1>{polity.n}</h1>
  {#if polity.e != null}
    <p class="quiet">
      {number(polity.en)} {polity.en === 1 ? "election" : "elections"}.{#if
        polity.sn != null
      }
        {" "}The
        {polity.sn === 1 ? "place" : `${number(polity.sn)} places`} below
        {polity.sn === 1
          ? "has its own election page"
          : "have their own election pages"}.
      {/if}
    </p>
  {/if}
{/snippet}

{#if polity.h != null}
  {#key path}<Timeline past={polity.h} {intro} />{/key}
{:else}
  {@render intro()}
{/if}

{#if polity.e != null}
  {#key path}
    <Pager
      name="Elections"
      {path}
      tag="e"
      first={polity.e}
      total={polity.en ?? 0}
      noun="elections"
    >
      {#snippet head()}
        <tr>
          <th>Date</th>
          <th>Election</th>
          <th class="n">Contests</th>
        </tr>
      {/snippet}
      {#snippet row([to, name, day, contests]: ElectionRow)}
        <tr>
          <td class="day">{date(day)}</td>
          <td><a href="/{to}">{name}</a></td>
          <td class="n">{contests === "0" ? "" : number(contests)}</td>
        </tr>
      {/snippet}
    </Pager>
  {/key}
{/if}

{#if polity.s != null}
  {#key path}
    <Pager
      name="Places in {polity.n}"
      {path}
      tag="s"
      first={polity.s}
      total={polity.sn ?? 0}
      noun="places"
    >
      {#snippet head()}
        <tr>
          <th>Place</th>
          <th>Type</th>
          <th class="n">Elections</th>
        </tr>
      {/snippet}
      {#snippet row([to, name, kind, elections]: PlaceRow)}
        <tr>
          <td><a href="/{to}">{name}</a></td>
          <td class="quiet">{title(kind)}</td>
          <td class="n">{number(elections)}</td>
        </tr>
      {/snippet}
    </Pager>
  {/key}
{/if}

<style>
  .day {
    white-space: nowrap;
    color: var(--quiet);
    width: 11rem;
  }
</style>
