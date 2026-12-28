<script lang="ts" module>
  import {
    crop,
    find,
    home,
    page,
    shapes,
    type Contest as Single,
    type Election,
    type Layer,
  } from "./data";

  export async function gather(path: string, given?: Election) {
    const election = given ?? (await page(path));
    if (election?.t !== "e") {
      return null;
    }
    const races = (election.r ?? []).filter(
      (race) => (race.options?.length ?? 0) > 0,
    );
    const only =
      election.cn === 1 && races.length === 0
        ? election.c?.[0]?.[0]
        : undefined;
    const [site, found, single] = await Promise.all([
      home(),
      election.m == null ? null : find<Array<Layer>>("pages", `${path}\u0002m`),
      only == null ? null : page(only),
    ]);
    const layers = (found ?? []).map((layer) => ({
      ...layer,
      noun: site.schemes[layer.s] ?? "place",
      by: new Map(layer.r.map((row) => [Number(row[0]), row])),
    }));
    const seated =
      single?.t === "c"
        ? { path: only ?? "", contest: single satisfies Single }
        : null;
    return { path, election, races, layers, site, single: seated };
  }
  export type Gathered = NonNullable<Awaited<ReturnType<typeof gather>>>;
</script>

<script lang="ts">
  import Contest from "./Contest.svelte";
  import { number, percent, tint, title } from "./format";
  import { router } from "./router.svelte";
  import Seats from "./Seats.svelte";
  import Shape from "./Shape.svelte";

  let { held, isCompact = false }: { held: Gathered; isCompact?: boolean } =
    $props();

  let chosen = $state(0);
  const layer = $derived(held.layers[chosen] ?? held.layers[0]);

  async function draw(at: Gathered["layers"][number]) {
    const map = await shapes(held.site.maps, at.s, held.election.d);
    return map == null || !map.k.some((key) => at.by.has(key))
      ? null
      : crop(map, (key) => at.by.has(key));
  }
</script>

{#if held.single != null}
  <Contest
    path={held.single.path}
    contest={held.single.contest}
    isInner
    {isCompact}
  />
{:else if held.races.length > 0 || layer != null}
  <div class={{ board: layer != null, sheet: layer == null }}>
    {#if held.races.length > 0}
      <aside>
        {#each isCompact ? held.races.slice(0, 1) : held.races as race, i (i)}
          <Seats {race} />
        {/each}
      </aside>
    {/if}
    {#if layer != null}
      <div class={{ stage: true, wide: held.races.length === 0 }}>
        {#if held.layers.length > 1}
          <div class="tabs">
            {#each held.layers as option, i (i)}
              <button
                aria-pressed={option === layer}
                onclick={() => (chosen = i)}
              >
                {title((option.g ?? option.noun).replaceAll("-", " "))}
                <span>{number(option.r.length)}</span>
              </button>
            {/each}
          </div>
        {/if}
        {#await draw(layer)}
          <p class="quiet frame">Loading the map…</p>
        {:then map}
          {#if map != null}
            <Shape
              shapes={map}
              credits={held.site.credits?.[layer.s]}
              label="Map of winners by {layer.noun}"
              fill={(key) => {
                const row = layer.by.get(key);
                return row == null
                  ? null
                  : {
                      color: tint(row[1], 7),
                      opacity:
                        row[4] == null
                          ? 0.9
                          : Math.min(
                              1,
                              0.45 + Math.max(0, Number(row[4]) - 25) / 60,
                            ),
                    };
              }}
              name={(key) => {
                const row = layer.by.get(key);
                return row == null
                  ? null
                  : `${row[2]}${row[3] == null || row[2].startsWith(row[3]) ? "" : ` (${row[3]})`}${row[4] == null ? "" : `, ${percent(Number(row[4]) / 100)}`}`;
              }}
              pick={(key) => {
                const row = layer.by.get(key);
                if (row != null) router.go(`/${row[6]}`);
              }}
            />
          {:else}
            <p class="quiet frame">No map covers these places.</p>
          {/if}
        {:catch}
          <p class="quiet frame">
            The map didn’t load. Check your connection, then reload the page.
          </p>
        {/await}
      </div>
    {/if}
  </div>
{/if}

<style>
  .sheet {
    max-width: 44rem;
    border-top: 1px solid var(--line);
    margin: 1rem calc(-1 * var(--pad)) 0;
    padding: 0.75rem var(--pad);
  }
  .wide {
    grid-column: 1 / -1;
    border-left: 0;
  }
</style>
