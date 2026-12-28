<script lang="ts">
  import { fold, scan } from "./data";
  import { title } from "./format";
  import { router } from "./router.svelte";

  type Place = [name: string, path: string, kind: string, up: string | null];
  type Person = [
    name: string,
    runs: Array<[path: string, party: string | null, won: string | null]>,
  ];

  let { isLarge = false }: { isLarge?: boolean } = $props();

  let query = $state("");
  let isOpen = $state(false);
  let picked = $state(0);
  let field: HTMLInputElement;

  async function search(text: string) {
    const words = fold(text).split(" ");
    const last = words.at(-1) ?? "";
    if (last.length < 2) {
      return [];
    }
    await new Promise((done) => setTimeout(done, 120));
    const has = (name: string) => {
      const folded = ` ${fold(name)}`;
      return words.every((word) => folded.includes(` ${word}`));
    };
    const [places, named, near] = await Promise.all([
      scan<Place>("places", last, 1500),
      words.length > 1
        ? scan<Person>("people", `${last} ${words.join(" ")}`, 300)
        : [],
      scan<Person>("people", last, 3000),
    ]);
    const people = [
      ...new Map(
        [...named, ...near].map((person) => [JSON.stringify(person), person]),
      ).values(),
    ];
    const seen = new Map<
      string,
      { name: string; wins: number; runs: number }
    >();
    for (const [name, runs] of people) {
      if (has(name)) {
        const key = fold(name);
        const held = seen.get(key) ?? { name, wins: 0, runs: 0 };
        seen.set(key, {
          name: held.name,
          wins: held.wins + runs.filter((run) => run[2] != null).length,
          runs: held.runs + runs.length,
        });
      }
    }
    return [
      ...places
        .filter(([name]) => has(name))
        .toSorted(
          (a, b) =>
            Number(fold(b[0]) === words.join(" ")) -
              Number(fold(a[0]) === words.join(" ")) ||
            a[1].split("/").length - b[1].split("/").length ||
            a[0].length - b[0].length,
        )
        .slice(0, 6)
        .map(([name, path, kind, up]) => ({
          to: `/${path}`,
          name,
          note: up || title(kind),
        })),
      ...[...seen.values()]
        .toSorted((a, b) => b.wins * 3 + b.runs - a.wins * 3 - a.runs)
        .slice(0, 6)
        .map(({ name, runs }) => ({
          to: `/people?name=${encodeURIComponent(name)}`,
          name,
          note: `Ran in ${runs} ${runs === 1 ? "contest" : "contests"}`,
        })),
    ];
  }

  const results = $derived(search(query));

  function open(to: string) {
    isOpen = false;
    query = "";
    field.blur();
    router.go(to);
  }
</script>

<svelte:window
  onkeydown={(event) => {
    if (event.key === "k" && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      field.focus();
    }
  }}
/>

<search
  class={{ large: isLarge }}
  onfocusout={(event) => {
    if (!(
      event.relatedTarget instanceof Node &&
      event.currentTarget.contains(event.relatedTarget)
    ))
      isOpen = false;
  }}
>
  <input
    bind:this={field}
    bind:value={query}
    type="search"
    placeholder="Search places and people"
    aria-label="Search places and people"
    autocomplete="off"
    onfocus={() => (isOpen = true)}
    oninput={() => {
      isOpen = true;
      picked = 0;
    }}
    onkeydown={async (event) => {
      if (event.key === "Escape") isOpen = false;
      if (
        event.key !== "ArrowDown" &&
        event.key !== "ArrowUp" &&
        event.key !== "Enter"
      )
        return;
      event.preventDefault();
      const { key } = event;
      const list = await results.catch(() => []);
      if (key === "Enter") {
        const hit = list[picked];
        if (hit != null) open(hit.to);
      } else
        picked = Math.min(
          list.length - 1,
          Math.max(0, picked + (key === "ArrowDown" ? 1 : -1)),
        );
    }}
  />
  {#if isOpen && fold(query).length > 1}
    <div class="panel">
      {#await results}
        <p class="quiet">Searching…</p>
      {:then list}
        {#each list as hit, i (hit.to)}
          <a
            href={hit.to}
            class={{ picked: i === picked }}
            onclick={(event) => {
              event.preventDefault();
              open(hit.to);
            }}
          >
            <span>{hit.name}</span><span class="quiet">{hit.note}</span>
          </a>
        {:else}
          <p class="quiet">Nothing found. Try a last name or a place name.</p>
        {/each}
      {:catch}
        <p class="quiet">
          Search didn’t load. Check your connection and try again.
        </p>
      {/await}
    </div>
  {/if}
</search>

<style>
  search {
    position: relative;
    flex: 1 1 16rem;
    max-width: 30rem;
  }
  .panel {
    position: absolute;
    z-index: 5;
    inset: calc(100% + 0.35rem) 0 auto;
    background: var(--paper);
    border: 1px solid var(--line);
    border-radius: 0.125rem;
    box-shadow: 0 0.75rem 2rem rgb(0 0 0 / 18%);
    padding: 0.35rem;
  }
  .panel a {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
    padding: 0.5rem 0.6rem;
    text-decoration: none;
  }
  .large input {
    font-size: 1.15rem;
    padding: 0.75rem 1rem;
    border-color: var(--ink);
  }
  .large {
    max-width: 40rem;
  }
  .panel a span + span {
    text-align: right;
  }
  .panel a:hover,
  .picked {
    background: var(--raised);
  }
  .panel p {
    margin: 0.5rem 0.6rem;
  }
</style>
