<script lang="ts">
  import { home, shapes } from "./data";
  import { number } from "./format";
  import { router } from "./router.svelte";
  import Search from "./Search.svelte";
  import Shape from "./Shape.svelte";

  const STARTS = [
    {
      to: "/us/2000-11-07-general",
      name: "United States, 2000",
      note: "Decided by Florida",
    },
    {
      to: "/gb/1832-12-08-general",
      name: "Britain, 1832",
      note: "After the Great Reform Act",
    },
    {
      to: "/gb/2016-06-23-referendum",
      name: "EU referendum",
      note: "Brexit, 2016",
    },
    {
      to: "/de/1949-08-14-general",
      name: "Germany, 1949",
      note: "The first Bundestag",
    },
    {
      to: "/ca/2021-09-20-general",
      name: "Canada, 2021",
      note: "338 ridings on one map",
    },
    { to: "/ch", name: "Switzerland", note: "Four voting days a year" },
  ];
  const MIDTERMS = [
    { name: "House and delegates", democratic: 264, other: 1, republican: 175 },
    { name: "Senate", democratic: 22, other: 0, republican: 13 },
    { name: "Governors", democratic: 25, other: 0, republican: 14 },
  ];

  async function open() {
    const data = await home();
    return {
      data,
      map: await shapes(data.maps, "world.country", "2026-10-26"),
      by: new Map(
        data.countries.flatMap((country) =>
          country.k == null ? [] : [[country.k, country] as const],
        ),
      ),
    };
  }
  const sort = (text: string) => text.replace(/^The /u, "");
</script>

<div class="hero">
  <section>
    <h1>Every election in the world, down to the ballot box.</h1>
    <p class="lede">
      Official results for national, state, and local races, mapped place by
      place, with the source behind every number.
    </p>
    <Search isLarge />
    <p class="quiet">Not sure where to start? Try one of these</p>
    <ul class="starts">
      {#each STARTS as start (start.to)}
        <li>
          <a href={start.to}>
            <strong>{start.name}</strong><span>{start.note}</span>
          </a>
        </li>
      {/each}
    </ul>
  </section>
  <section class="side">
    <p class="kind">Preview</p>
    <h2><a href="/midterms">2026 U.S. midterms</a></h2>
    <p class="quiet">
      Every Senate, House, and governor’s race on one page, state by state.
    </p>
    {#each MIDTERMS as row (row.name)}
      <div class="row">
        <span>{row.name}</span>
        <div class="stack">
          <b style:flex-grow={row.democratic} style:background="#2468c8">
            {row.democratic}
          </b>{#if row.other > 0}
            <b class="other" style:flex-grow={row.other}></b>
          {/if}<b style:flex-grow={row.republican} style:background="#c9202c">
            {row.republican}
          </b>
        </div>
      </div>
    {/each}
    <p><a href="/midterms">Open the preview</a></p>
  </section>
</div>

<h2>Countries in the archive</h2>
{#await open()}
  <p class="quiet frame">Loading the map…</p>
{:then { data, map, by }}
  <p class="quiet">
    Published results are available for each shaded country. Point to one to see
    its name, or select it to view its elections.
  </p>
  {#if map != null}
    <Shape
      shapes={{ ...map, h: map.h * 0.9 }}
      credits={data.credits?.["world.country"]}
      label="Countries in the archive"
      name={(area) => {
        const country = by.get(area);
        return country == null
          ? null
          : `${country.name}, ${country.from} to ${country.to}, ${number(country.elections)} elections`;
      }}
      fill={(area) =>
        by.has(area) ? { color: "var(--ink)", opacity: 0.8 } : null
      }
      pick={(area) => {
        const country = by.get(area);
        if (country != null) router.go(`/${country.path}`);
      }}
    />
  {/if}
  <h2>Browse by place</h2>
  <ul class="places">
    {#each
      data.countries.toSorted((a, b) =>
        sort(a.name).localeCompare(sort(b.name)),
      ) as country (country.path)
    }
      <li>
        <a href="/{country.path}">{country.name}</a>
        <span class="quiet">since {country.from}</span>
      </li>
    {/each}
  </ul>
{:catch}
  <p>The map didn’t load. Check your connection, then reload the page.</p>
{/await}

<style>
  .hero {
    display: grid;
    margin: 0 calc(-1 * var(--pad));
    border-bottom: 1px solid var(--line);
  }
  .hero > section {
    padding: 2rem var(--pad);
    min-width: 0;
  }
  .side {
    border-top: 1px solid var(--line);
  }
  @media (min-width: 60rem) {
    .hero {
      grid-template-columns: 3fr 2fr;
    }
    .side {
      border-top: 0;
      border-left: 1px solid var(--line);
    }
  }
  h1 {
    font-size: clamp(2.4rem, 5.2vw, 4rem);
    max-width: 14ch;
    margin: 0;
    line-height: 1;
  }
  .lede {
    max-width: 48ch;
    margin: 1.25rem 0;
  }
  ul {
    list-style: none;
    padding: 0;
    margin: 0;
  }
  .starts {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
  }
  .starts a {
    display: grid;
    padding: 0.4rem 0.75rem;
    border: 1px solid var(--line);
    border-radius: 0.125rem;
    text-decoration: none;
    line-height: 1.35;
  }
  .starts a:hover {
    background: var(--raised);
  }
  .starts a:active:active {
    background: var(--line);
  }
  .starts strong {
    font-weight: 600;
  }
  .starts span {
    color: var(--quiet);
    font-size: 0.875rem;
  }
  .kind {
    margin: 0 0 0.5rem;
    font-weight: 600;
  }
  .side h2 {
    font-size: 2rem;
    margin: 0 0 0.4rem;
  }
  .side h2 a {
    text-decoration: none;
  }
  .side h2 a:hover {
    text-decoration: underline;
    text-decoration-thickness: 2px;
  }
  .row {
    border-top: 1px solid var(--line);
    padding: 0.75rem 0;
  }
  .stack {
    display: flex;
    gap: 2px;
    margin-top: 0.3rem;
  }
  .stack b {
    color: #fff;
    padding: 0.2rem 0.5rem;
  }
  .stack b:last-child {
    text-align: right;
  }
  .stack .other {
    padding: 0;
    min-width: 2px;
    background: var(--quiet);
  }
  .places {
    columns: 14rem;
    column-gap: 2rem;
  }
  .places li {
    padding: 0.2rem 0;
    break-inside: avoid;
  }
  .places a {
    text-decoration: none;
  }
  .places a:hover {
    text-decoration: underline;
  }
</style>
