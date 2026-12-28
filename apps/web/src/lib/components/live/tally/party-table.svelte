<script lang="ts">
  import type { BoardParty } from "#lib/live/tally.js";
  import { count, percent, points } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    parties,
    year,
    hasVotes,
  }: { parties: Array<BoardParty>; year: string | null; hasVotes: boolean } =
    $props();

  let isOpen = $state(false);

  const kept = $derived(
    parties.filter(
      (party) =>
        party.seats > 0 ||
        (party.previousSeats ?? 0) > 0 ||
        (party.share ?? 0) >= 1,
    ),
  );
  const hidden = $derived(parties.length - kept.length);
  const since = $derived(
    parties.some((party) => party.previousSeats != null) ? year : null,
  );
  const shown = $derived(isOpen ? parties : kept);
  const scale = $derived(
    Math.max(1, ...parties.map((party) => party.share ?? 0)),
  );

  function seatChange(party: BoardParty) {
    if (party.previousSeats == null) {
      return "–";
    }
    const delta = party.seats - party.previousSeats;
    return delta === 0
      ? "="
      : `${delta > 0 ? "+" : "−"}${count(Math.abs(delta))}`;
  }
</script>

<div class="grid gap-2 overflow-x-auto">
  <table class="border-collapse text-sm tabular-nums inline-full">
    <thead class="text-xs text-muted-foreground">
      <tr class="border-be-2 border-foreground">
        <th class="pbe-1.5 text-start font-medium">{m.tally_party()}</th>
        {#if hasVotes}
          <th class="ps-3 pbe-1.5 text-end font-medium max-sm:hidden"
            >{m.tally_votes()}</th
          >
          <th class="ps-3 pbe-1.5 text-end font-medium">{m.tally_share()}</th>
          {#if since != null}
            <th class="ps-3 pbe-1.5 text-end font-medium max-sm:hidden"
              >{m.tally_share_change({ year: since })}</th
            >
          {/if}
        {/if}
        <th class="ps-3 pbe-1.5 text-end font-medium">{m.tally_seats()}</th>
        {#if since != null}
          <th class="ps-3 pbe-1.5 text-end font-medium"
            >{m.tally_seat_change({ year: since })}</th
          >
        {/if}
      </tr>
    </thead>
    <tbody>
      {#each shown as party (party.key)}
        <tr class="border-be border-border">
          <td class="pbs-2 pbe-1.5 min-inline-0">
            <span class="flex items-center gap-2">
              <span
                aria-hidden="true"
                class="shrink-0 rounded-[1px] block-3 inline-3"
                style:background={party.color ??
                  "var(--color-muted-foreground)"}
              ></span>
              <span class="font-semibold sm:whitespace-nowrap"
                >{party.short}</span
              >
              {#if party.name.toLocaleLowerCase("es") !== party.short.toLocaleLowerCase("es")}
                <span
                  class="truncate text-xs text-muted-foreground max-md:hidden"
                  title={party.name}>{party.name}</span
                >
              {/if}
            </span>
            {#if hasVotes}
              <span
                aria-hidden="true"
                class="mbs-1.5 block overflow-hidden rounded-full bg-muted block-1"
              >
                <span
                  class="block rounded-full transition-[inline-size] duration-700 block-1 motion-reduce:transition-none"
                  style:inline-size="{((party.share ?? 0) / scale) * 100}%"
                  style:background={party.color ??
                    "var(--color-muted-foreground)"}
                ></span>
              </span>
            {/if}
          </td>
          {#if hasVotes}
            <td class="ps-3 text-end font-figures max-sm:hidden"
              >{count(party.votes)}</td
            >
            <td class="ps-3 text-end font-figures font-semibold"
              >{party.share == null ? "–" : percent(party.share / 100, 2)}</td
            >
            {#if since != null}
              <td
                class={cn("ps-3 text-end font-figures max-sm:hidden", {
                  "text-muted-foreground": party.previousShare == null,
                })}
              >
                {party.previousShare == null || party.share == null
                  ? "–"
                  : points((party.share - party.previousShare) / 100, 1)}
              </td>
            {/if}
          {/if}
          <td class="ps-3 text-end font-figures text-base font-[760]"
            >{count(party.seats)}</td
          >
          {#if since != null}
            <td class="ps-3 text-end font-figures text-muted-foreground"
              >{seatChange(party)}</td
            >
          {/if}
        </tr>
      {/each}
    </tbody>
  </table>
  {#if hidden > 0}
    <button
      type="button"
      class="justify-self-start rounded-xs text-[0.8125rem] font-semibold underline underline-offset-2 hover:highlighter"
      aria-expanded={isOpen}
      onclick={() => (isOpen = !isOpen)}
    >
      {isOpen
        ? m.tally_fewer_parties()
        : m.tally_more_parties({ count: count(hidden) })}
    </button>
  {/if}
</div>
