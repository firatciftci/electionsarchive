<script lang="ts" generics="T extends ReadonlyArray<string | null | undefined>">
  import type { Snippet } from "svelte";
  import { rest } from "./data";
  import { number } from "./format";

  let {
    path,
    tag,
    name,
    first,
    total,
    noun,
    row,
    head,
  }: {
    path: string;
    tag: "s" | "e" | "c";
    name: string;
    first: Array<T>;
    total: number;
    noun: string;
    row: Snippet<[T]>;
    head: Snippet;
  } = $props();

  let more = $state.raw<Array<T>>([]);
  let query = $state("");
  let shown = $state(60);
  let isLoading = $state(false);
  const all = $derived([...first, ...more]);
  const found = $derived(
    query === ""
      ? all
      : all.filter((cells) =>
          cells.some(
            (cell, i) =>
              i > 0 && cell?.toLowerCase().includes(query.toLowerCase()),
          ),
        ),
  );

  async function fill() {
    if (more.length === 0 && total > first.length && !isLoading) {
      isLoading = true;
      try {
        more = await rest<T>(path, tag, total);
      } finally {
        isLoading = false;
      }
    }
  }
</script>

<section class="split">
  <div class="rail">
    <h2>{name}</h2>
    {#if total > 20}
      <input
        type="search"
        placeholder="Filter {number(total)} {noun}"
        aria-label="Filter {noun}"
        bind:value={query}
        onfocus={fill}
      />
    {/if}
  </div>
  <div>
    <div class="scroll">
      <table>
        <thead>
          {@render head()}
        </thead>
        <tbody>
          {#each found.slice(0, shown) as cells (cells[0])}
            {@render row(cells)}
          {/each}
        </tbody>
      </table>
    </div>
    {#if isLoading}<p class="quiet">Loading…</p>{/if}
    {#if found.length === 0}<p class="quiet">No {noun} match “{query}”.</p>{/if}
    {#if found.length > shown || (query === "" && total > all.length)}
      <p>
        <button
          onclick={async () => {
            await fill();
            shown += 200;
          }}
        >
          Show more
        </button>
        <span class="quiet">
          {number(Math.min(shown, found.length))} of
          {number(query === "" ? total : found.length)}
        </span>
      </p>
    {/if}
  </div>
</section>
