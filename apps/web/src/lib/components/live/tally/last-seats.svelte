<script lang="ts">
  import type { BoardDistrict, BoardLastSeat } from "#lib/live/tally.js";
  import { count, percent } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";

  const LIMIT = 10;

  const { districts }: { districts: Array<BoardDistrict> } = $props();

  let isOpen = $state(false);

  const rows = $derived(
    districts
      .flatMap((district) =>
        district.last == null ? [] : [{ district, last: district.last }],
      )
      .toSorted(
        (a, b) =>
          (a.last.share ?? Infinity) - (b.last.share ?? Infinity) ||
          a.last.needs - b.last.needs,
      ),
  );
  const shown = $derived(isOpen ? rows : rows.slice(0, LIMIT));
</script>

{#snippet side(entry: BoardLastSeat["holder"])}
  <span class="flex items-center gap-1.5 min-inline-0">
    <span
      aria-hidden="true"
      class="shrink-0 rounded-[1px] block-2.5 inline-2.5"
      style:background={entry.color ?? "var(--color-muted-foreground)"}
    ></span>
    <span class="truncate">
      <span class="font-semibold">{entry.short}</span>
      {#if entry.name != null}
        <span class="text-muted-foreground">{entry.name}</span>
      {/if}
    </span>
  </span>
{/snippet}

{#if rows.length === 0}
  <p class="text-sm text-muted-foreground">{m.tally_close_empty()}</p>
{:else}
  <div class="grid gap-2 overflow-x-auto">
    <table class="border-collapse text-sm tabular-nums inline-full">
      <thead class="text-xs text-muted-foreground">
        <tr class="border-be-2 border-foreground">
          <th class="pbe-1.5 text-start font-medium">{m.tally_district()}</th>
          <th class="ps-3 pbe-1.5 text-start font-medium"
            >{m.tally_close_holder()}</th
          >
          <th class="ps-3 pbe-1.5 text-start font-medium"
            >{m.tally_close_next()}</th
          >
          <th class="ps-3 pbe-1.5 text-end font-medium"
            >{m.tally_close_needs()}</th
          >
          <th class="ps-3 pbe-1.5 text-end font-medium max-sm:hidden"
            >{m.tally_close_share()}</th
          >
          <th class="ps-3 pbe-1.5 text-end font-medium max-md:hidden"
            >{m.tally_counted()}</th
          >
        </tr>
      </thead>
      <tbody>
        {#each shown as { district, last } (district.code)}
          <tr class="border-be border-border">
            <td class="pbs-1.5 pbe-1.5">
              <a
                href="#d-{district.code}"
                class="font-semibold underline-offset-2 hover:underline"
                >{district.name}</a
              >
            </td>
            <td class="ps-3 max-inline-56">{@render side(last.holder)}</td>
            <td class="ps-3 max-inline-56">{@render side(last.challenger)}</td>
            <td class="ps-3 text-end font-figures font-semibold"
              >{count(last.needs)}</td
            >
            <td class="ps-3 text-end font-figures max-sm:hidden"
              >{last.share == null ? "–" : percent(last.share / 100, 2)}</td
            >
            <td
              class="ps-3 text-end font-figures text-muted-foreground max-md:hidden"
              >{district.counted == null
                ? "–"
                : percent(district.counted / 100, 1)}</td
            >
          </tr>
        {/each}
      </tbody>
    </table>
    {#if rows.length > LIMIT}
      <button
        type="button"
        class="justify-self-start rounded-xs text-[0.8125rem] font-semibold underline underline-offset-2 hover:highlighter"
        aria-expanded={isOpen}
        onclick={() => (isOpen = !isOpen)}
      >
        {isOpen
          ? m.tally_close_fewer()
          : m.tally_close_more({ count: count(rows.length) })}
      </button>
    {/if}
  </div>
{/if}
