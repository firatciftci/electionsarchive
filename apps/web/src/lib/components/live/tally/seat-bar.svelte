<script lang="ts">
  import { page } from "$app/state";
  import { untrack } from "svelte";
  import type { BoardParty } from "#lib/live/tally.js";
  import { count } from "#lib/format.js";
  import { keep } from "#lib/linked.js";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    parties,
    total,
    year,
    hasMajority,
  }: {
    parties: Array<BoardParty>;
    total: number;
    year: string | null;
    hasMajority: boolean;
  } = $props();

  let picked = $state<Array<string>>(
    untrack(() =>
      hasMajority
        ? (page.url.searchParams.get("coalition")?.split(",") ?? [])
        : [],
    ),
  );

  $effect(() => {
    if (hasMajority) {
      keep({ coalition: picked.length === 0 ? null : picked.join(",") });
    }
  });

  const majority = $derived(Math.floor(total / 2) + 1);
  const seated = $derived(parties.filter((party) => party.seats > 0));
  const allocated = $derived.by(() => {
    let sum = 0;
    for (const party of seated) {
      sum += party.seats;
    }
    return sum;
  });
  const chosen = $derived(seated.filter((party) => picked.includes(party.key)));
  const coalition = $derived.by(() => {
    let sum = 0;
    for (const party of chosen) {
      sum += party.seats;
    }
    return sum;
  });
  const bar = $derived(
    chosen.length === 0
      ? seated
      : [...chosen, ...seated.filter((party) => !picked.includes(party.key))],
  );
  const before = $derived(
    parties
      .filter((party) => (party.previousSeats ?? 0) > 0)
      .toSorted(
        (a, b) =>
          (b.previousSeats ?? 0) - (a.previousSeats ?? 0) ||
          a.key.localeCompare(b.key),
      ),
  );
  const tick = $derived((majority / total) * 100);
  const leaders = $derived(seated.slice(0, 4));
  const rest = $derived(seated.slice(4));

  function change(party: BoardParty) {
    if (party.previousSeats == null) {
      return null;
    }
    const delta = party.seats - party.previousSeats;
    return delta === 0
      ? "="
      : `${delta > 0 ? "+" : "−"}${count(Math.abs(delta))}`;
  }

  function toggle(key: string) {
    picked = picked.includes(key)
      ? picked.filter((entry) => entry !== key)
      : [...picked, key];
  }
</script>

{#snippet big(party: BoardParty)}
  {const delta = $derived(change(party))}
  <span
    class="font-figures text-[clamp(2.25rem,1.6rem+2.4vw,3.5rem)] leading-[0.9] font-[780] tracking-tight tabular-nums"
    style:color={party.color}>{count(party.seats)}</span
  >
  <span class="flex items-baseline gap-1.5 text-sm">
    <span class="font-semibold">{party.short}</span>
    {#if delta != null}
      <span class="font-figures text-muted-foreground tabular-nums"
        >{delta}</span
      >
    {/if}
  </span>
{/snippet}

{#snippet small(party: BoardParty)}
  {const delta = $derived(change(party))}
  <span
    aria-hidden="true"
    class="rounded-[1px] block-2.5 inline-2.5"
    style:background={party.color ?? "var(--color-muted-foreground)"}
  ></span>
  <span class="font-semibold whitespace-nowrap">{party.short}</span>
  <span class="font-figures">{count(party.seats)}</span>
  {#if delta != null && delta !== "="}
    <span class="font-figures text-muted-foreground">{delta}</span>
  {/if}
{/snippet}

<div class="grid gap-4">
  <figure class="grid gap-4">
    <ul class="flex flex-wrap items-end gap-x-8 gap-y-3">
      {#each leaders as party (party.key)}
        <li>
          {#if hasMajority}
            <button
              type="button"
              class={cn(
                "grid gap-0.5 rounded-xs text-start outline-offset-4 transition-opacity duration-150 motion-reduce:transition-none",
                {
                  "opacity-40 hover:opacity-70":
                    chosen.length > 0 && !picked.includes(party.key),
                },
              )}
              aria-pressed={picked.includes(party.key)}
              onclick={() => toggle(party.key)}
            >
              {@render big(party)}
            </button>
          {:else}
            <span class="grid gap-0.5">{@render big(party)}</span>
          {/if}
        </li>
      {/each}
      {#if rest.length > 0}
        <li class="flex-1 basis-80 pbe-1 min-inline-0">
          <ul class="flex flex-wrap gap-1 text-[0.8125rem] tabular-nums">
            {#each rest as party (party.key)}
              <li>
                {#if hasMajority}
                  <button
                    type="button"
                    class={cn(
                      "flex items-center gap-1 rounded-xs border border-transparent px-1.5  pbs-0.5 pbe-0.5 hover:border-border",
                      {
                        "border-foreground! bg-muted": picked.includes(
                          party.key,
                        ),
                      },
                      {
                        "opacity-40 hover:opacity-70":
                          chosen.length > 0 && !picked.includes(party.key),
                      },
                    )}
                    aria-pressed={picked.includes(party.key)}
                    onclick={() => toggle(party.key)}
                  >
                    {@render small(party)}
                  </button>
                {:else}
                  <span class="flex items-center gap-1 px-1.5"
                    >{@render small(party)}</span
                  >
                {/if}
              </li>
            {/each}
          </ul>
        </li>
      {/if}
    </ul>

    <div
      class={cn("relative grid gap-1", { "pbs-5": hasMajority })}
      aria-hidden="true"
    >
      {#if hasMajority}
        <span
          class="absolute inset-bs-0 -translate-x-1/2 text-xs whitespace-nowrap text-muted-foreground tabular-nums"
          style:inset-inline-start="{tick}%"
          >{m.tally_majority({ seats: count(majority) })}</span
        >
      {/if}
      <div class="flex overflow-hidden rounded-xs bg-muted block-10">
        {#each bar as party (party.key)}
          {const width = $derived((party.seats / total) * 100)}
          <span
            class={cn(
              "ink flex items-center overflow-hidden border-e border-background transition-[inline-size,opacity] duration-300 last:border-e-0 motion-reduce:transition-none",
              {
                "opacity-25": chosen.length > 0 && !picked.includes(party.key),
              },
            )}
            style:inline-size="{width}%"
            style:--party={party.color ?? "var(--muted-foreground)"}
          >
            {#if width >= 5}
              <span class="truncate ps-1.5 text-xs font-bold"
                >{party.short}</span
              >
            {/if}
          </span>
        {/each}
      </div>
      {#if year != null && before.length > 0}
        <div class="flex overflow-hidden rounded-xs bg-muted block-1.5">
          {#each before as party (party.key)}
            <span
              class="border-e border-background last:border-e-0"
              style:inline-size="{((party.previousSeats ?? 0) / total) * 100}%"
              style:background={party.color ?? "var(--color-muted-foreground)"}
            ></span>
          {/each}
        </div>
      {/if}
      {#if hasMajority}
        <span
          class="absolute inset-bs-4 -inset-be-1 -translate-x-1/2 bg-foreground inline-0.5"
          style:inset-inline-start="{tick}%"
        ></span>
      {/if}
    </div>
    <figcaption
      class="flex flex-wrap justify-between gap-x-6 gap-y-1 text-xs text-muted-foreground"
    >
      <span>
        {m.tally_seats_allocated({
          seats: count(allocated),
          total: count(total),
        })}
      </span>
      {#if year != null && before.length > 0}
        <span>{m.tally_seats_before({ year })}</span>
      {/if}
    </figcaption>
  </figure>
  {#if hasMajority && seated.length > 1}
    <div
      class="flex flex-wrap items-baseline gap-x-4 gap-y-1 text-[0.8125rem]"
      aria-live="polite"
    >
      <span class={cn({ "text-muted-foreground": chosen.length === 0 })}>
        {#if chosen.length === 0}
          {m.seats_coalition_hint()}
        {:else}
          <span class="font-semibold"
            >{chosen.map((party) => party.short).join(" + ")}:</span
          >
          <span class="font-figures font-semibold">{count(coalition)}</span>
          {coalition >= majority
            ? m.seats_coalition_over({ spare: count(coalition - majority) })
            : m.seats_coalition_under({ short: count(majority - coalition) })}
        {/if}
      </span>
      {#if chosen.length > 0}
        <button
          type="button"
          class="font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
          onclick={() => (picked = [])}>{m.seats_coalition_clear()}</button
        >
      {/if}
    </div>
  {/if}
</div>

<style>
  .ink {
    background: var(--party);
    color: oklch(from var(--party) clamp(0, (0.7 - l) * 1000, 1) 0 0);
  }
</style>
