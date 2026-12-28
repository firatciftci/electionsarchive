<script lang="ts">
  import CircleCheckIcon from "@lucide/svelte/icons/circle-check";
  import type { BoardDistrict } from "#lib/live/tally.js";
  import { count, percent, points } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    districts,
    year,
    isLists,
  }: {
    districts: Array<BoardDistrict>;
    year: string | null;
    isLists: boolean;
  } = $props();

  const groups = $derived.by(() => {
    const found = new Map<string, Array<BoardDistrict>>();
    for (const district of districts) {
      const list = found.get(district.community) ?? [];
      list.push(district);
      found.set(district.community, list);
    }
    return [...found.entries()]
      .map(([community, list]) => ({
        community,
        districts: list.toSorted((a, b) => a.name.localeCompare(b.name, "es")),
      }))
      .toSorted((a, b) => a.community.localeCompare(b.community, "es"));
  });

  function seatsOf(district: BoardDistrict) {
    const boxes: Array<{ key: string; color: string | null; short: string }> =
      [];
    for (const party of district.parties.toSorted(
      (a, b) => b.seats - a.seats || b.votes - a.votes,
    )) {
      for (let seat = 0; seat < party.seats; seat += 1) {
        boxes.push({ key: party.key, color: party.color, short: party.short });
      }
    }
    while (boxes.length < district.magnitude) {
      boxes.push({ key: "", color: null, short: "" });
    }
    return boxes;
  }

  function share(value: number | null, digits = 1) {
    return value == null ? "–" : percent(value / 100, digits);
  }

  function seatChange(seats: number, before: number | null) {
    if (before == null) {
      return "–";
    }
    const delta = seats - before;
    return delta === 0
      ? "="
      : `${delta > 0 ? "+" : "−"}${count(Math.abs(delta))}`;
  }
</script>

<div class="grid gap-8">
  {#each groups as group (group.community)}
    <section class="grid gap-1" aria-labelledby="c-{group.community}">
      <h3
        id="c-{group.community}"
        class="border-be-2 border-foreground pbe-1 text-sm font-[740]"
      >
        {group.community}
      </h3>
      <ul class="grid">
        {#each group.districts as district (district.code)}
          {const boxes = $derived(seatsOf(district))}
          {const leader = $derived(district.parties[0])}
          <li
            id="d-{district.code}"
            class="scroll-mbs-20 border-be border-border"
          >
            <details class="group">
              <summary
                class="row grid cursor-pointer list-none items-center gap-x-4 gap-y-1 pbs-2 pbe-2 text-sm hover:bg-muted/50 [&::-webkit-details-marker]:hidden"
              >
                <span
                  class="flex items-baseline gap-2 [grid-area:name] min-inline-0"
                >
                  <span
                    class="truncate font-semibold underline-offset-2 group-open:underline"
                    >{district.name}</span
                  >
                  <span class="text-xs text-muted-foreground tabular-nums"
                    >{m.tally_district_seats({
                      seats: count(district.magnitude),
                    })}</span
                  >
                </span>
                <span
                  class="flex items-center gap-2 font-figures text-xs text-muted-foreground tabular-nums [grid-area:counted]"
                >
                  <span
                    aria-hidden="true"
                    class="overflow-hidden rounded-full bg-muted block-1 inline-12"
                  >
                    <span
                      class="block bg-foreground block-1"
                      style:inline-size="{Math.min(
                        100,
                        district.counted ?? 0,
                      )}%"
                    ></span>
                  </span>
                  {share(district.counted)}
                </span>
                <span
                  class="flex flex-wrap gap-px [grid-area:seats]"
                  role="img"
                  aria-label={boxes
                    .filter((box) => box.key !== "")
                    .map((box) => box.short)
                    .join(", ")}
                >
                  {#each boxes as box, index (index)}
                    <span
                      class="rounded-[1px] block-3 inline-3"
                      style:background={box.color ??
                        (box.key === ""
                          ? "var(--color-muted)"
                          : "var(--color-muted-foreground)")}
                      title={box.short}
                    ></span>
                  {/each}
                </span>
                <span
                  class="text-xs text-muted-foreground [grid-area:last] min-inline-0"
                >
                  {#if district.last != null}
                    <span class="truncate">
                      {m.tally_last_line({
                        holder: district.last.holder.short,
                        challenger: district.last.challenger.short,
                        votes: count(district.last.needs),
                      })}
                    </span>
                  {:else if leader != null && leader.votes > 0}
                    <span class="truncate"
                      >{m.tally_leads({
                        party: leader.short,
                        share: share(leader.share),
                      })}</span
                    >
                  {/if}
                </span>
              </summary>

              <div class="grid gap-3 ps-0 pbs-1 pbe-4 md:ps-4">
                <p class="text-xs text-muted-foreground tabular-nums">
                  {m.tally_district_turnout({
                    share: share(district.turnout, 2),
                  })}{#if district.previousTurnout != null && year != null}
                    {" "}{m.tally_district_turnout_before({
                      share: share(district.previousTurnout, 2),
                      year,
                    })}{/if}
                </p>
                {#if isLists}
                  <table
                    class="border-collapse text-[0.8125rem] tabular-nums inline-full max-inline-3xl"
                  >
                    <thead class="text-xs text-muted-foreground">
                      <tr class="border-be border-foreground/60">
                        <th class="pbe-1 text-start font-medium"
                          >{m.tally_party()}</th
                        >
                        <th
                          class="ps-3 pbe-1 text-end font-medium max-sm:hidden"
                          >{m.tally_votes()}</th
                        >
                        <th class="ps-3 pbe-1 text-end font-medium"
                          >{m.tally_share()}</th
                        >
                        {#if year != null}
                          <th
                            class="ps-3 pbe-1 text-end font-medium max-sm:hidden"
                            >{m.tally_share_change({ year })}</th
                          >
                        {/if}
                        <th class="ps-3 pbe-1 text-end font-medium"
                          >{m.tally_seats()}</th
                        >
                        {#if year != null}
                          <th class="ps-3 pbe-1 text-end font-medium"
                            >{m.tally_seat_change({ year })}</th
                          >
                        {/if}
                      </tr>
                    </thead>
                    <tbody>
                      {#each district.parties as party (party.key)}
                        <tr class="border-be border-border/60">
                          <td class="pbs-1 pbe-1">
                            <span class="flex items-center gap-1.5">
                              <span
                                aria-hidden="true"
                                class="shrink-0 rounded-[1px] block-2.5 inline-2.5"
                                style:background={party.color ??
                                  "var(--color-muted-foreground)"}
                              ></span>
                              <span class="font-semibold">{party.short}</span>
                            </span>
                          </td>
                          <td class="ps-3 text-end font-figures max-sm:hidden"
                            >{count(party.votes)}</td
                          >
                          <td class="ps-3 text-end font-figures"
                            >{share(party.share, 2)}</td
                          >
                          {#if year != null}
                            <td
                              class="ps-3 text-end font-figures text-muted-foreground max-sm:hidden"
                            >
                              {party.previousShare == null ||
                              party.share == null
                                ? "–"
                                : points(
                                    (party.share - party.previousShare) / 100,
                                    1,
                                  )}
                            </td>
                          {/if}
                          <td class="ps-3 text-end font-figures font-semibold"
                            >{count(party.seats)}</td
                          >
                          {#if year != null}
                            <td
                              class="ps-3 text-end font-figures text-muted-foreground"
                              >{seatChange(
                                party.seats,
                                party.previousSeats,
                              )}</td
                            >
                          {/if}
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                {:else}
                  <table
                    class="border-collapse text-[0.8125rem] tabular-nums inline-full max-inline-3xl"
                  >
                    <thead class="text-xs text-muted-foreground">
                      <tr class="border-be border-foreground/60">
                        <th class="pbe-1 text-start font-medium"
                          >{m.tally_candidate()}</th
                        >
                        <th
                          class="ps-3 pbe-1 text-start font-medium max-sm:hidden"
                          >{m.tally_party()}</th
                        >
                        <th class="ps-3 pbe-1 text-end font-medium"
                          >{m.tally_votes()}</th
                        >
                      </tr>
                    </thead>
                    <tbody>
                      {#each district.candidates as candidate, index (index)}
                        <tr class="border-be border-border/60">
                          <td class="pbs-1 pbe-1">
                            <span class="flex items-center gap-1.5">
                              <span
                                aria-hidden="true"
                                class="shrink-0 rounded-[1px] block-2.5 inline-2.5"
                                style:background={candidate.color ??
                                  "var(--color-muted-foreground)"}
                              ></span>
                              <span
                                class={cn({
                                  "font-semibold": candidate.isElected,
                                })}>{candidate.name}</span
                              >
                              {#if candidate.isElected}
                                <CircleCheckIcon
                                  class="shrink-0 block-3.5 inline-3.5"
                                  aria-label={m.tally_elected()}
                                />
                              {/if}
                              <span class="text-muted-foreground sm:hidden"
                                >{candidate.short}</span
                              >
                            </span>
                          </td>
                          <td class="ps-3 text-muted-foreground max-sm:hidden"
                            >{candidate.short}</td
                          >
                          <td class="ps-3 text-end font-figures"
                            >{count(candidate.votes)}</td
                          >
                        </tr>
                      {/each}
                    </tbody>
                  </table>
                {/if}
              </div>
            </details>
          </li>
        {/each}
      </ul>
    </section>
  {/each}
</div>

<style>
  .row {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      "name counted"
      "seats seats"
      "last last";
  }

  @media (min-width: 48rem) {
    .row {
      grid-template-columns: minmax(10rem, 14rem) 6rem minmax(0, 1fr) minmax(
          0,
          18rem
        );
      grid-template-areas: "name counted seats last";
    }
  }
</style>
