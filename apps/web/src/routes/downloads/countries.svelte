<script lang="ts">
  import ChevronRightIcon from "@lucide/svelte/icons/chevron-right";
  import DownloadIcon from "@lucide/svelte/icons/download";
  import type { Country, Polity } from "#lib/server/downloads.js";
  import TierBadge from "#lib/components/tier-badge.svelte";
  import { Button } from "#lib/components/ui/button/index.js";
  import { Input } from "#lib/components/ui/input/index.js";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import {
    countryName,
    electionLabel,
    formulaLabel,
    GOAL_ORDER,
    goalLabel,
    levelLabel,
    questionLabel,
    span,
    tierLabel,
  } from "#lib/downloads.js";
  import { count, fold, percent } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    countries,
    polities,
    gaps,
    end,
    onDownload,
  }: {
    countries: Array<Country>;
    polities: Array<Polity>;
    gaps: Record<string, number>;
    end: number;
    onDownload: (code: string) => void;
  } = $props();

  let order = $state<"results" | "tier" | "earliest" | "name">("results");
  let query = $state("");

  const tiers = $derived(
    new Map(polities.map((polity) => [polity.code.toUpperCase(), polity])),
  );
  const hasTiers = $derived(polities.length > 0);
  const named = $derived(
    countries.map((country) => ({
      ...country,
      label: countryName(country.code, country.name),
      polity: tiers.get(country.code) ?? null,
      gaps: gaps[country.code] ?? 0,
    })),
  );
  const needle = $derived(fold(query.trim()));
  const sorted = $derived(
    named
      .filter(
        (country) =>
          needle === "" ||
          fold(country.label).includes(needle) ||
          fold(country.code).includes(needle),
      )
      .toSorted((a, b) => {
        if (order === "name") {
          return a.label.localeCompare(b.label);
        }
        if (order === "earliest") {
          return (a.first ?? end) - (b.first ?? end) || b.results - a.results;
        }
        if (order === "tier") {
          return (
            (b.polity?.tier ?? -2) - (a.polity?.tier ?? -2) ||
            b.results - a.results
          );
        }
        return b.results - a.results || b.contests - a.contests;
      }),
  );
  const start = $derived(
    Math.floor(
      Math.min(end - 10, ...countries.flatMap((row) => row.first ?? [])) / 10,
    ) * 10,
  );
  const step = $derived(end - start > 120 ? 100 : 50);
  const ticks = $derived(
    Array.from(
      { length: Math.floor((end - start) / step) + 1 },
      (_, index) => Math.ceil(start / step) * step + index * step,
    ).filter((tick) => tick > start && tick < end),
  );
  const at = (value: number) => ((value - start) / (end + 1 - start)) * 100;
  const grid = $derived(
    hasTiers
      ? "lg:grid-cols-[1rem_minmax(7rem,10rem)_4.5rem_5.25rem_minmax(0,1fr)_repeat(3,minmax(4.25rem,auto))_minmax(5rem,8rem)]"
      : "lg:grid-cols-[1rem_minmax(7rem,11rem)_5.25rem_minmax(0,1fr)_repeat(3,minmax(4.5rem,auto))_minmax(6rem,9rem)]",
  );
</script>

{#snippet facts(
  title: string,
  rows: Array<{ key: string; label: string; value: number; years: string }>,
)}
  {#if rows.length > 0}
    <div class="grid content-start gap-1.5">
      <h4 class="text-[0.8125rem] font-semibold">{title}</h4>
      <dl class="grid border-bs text-[0.8125rem]">
        {#each rows as row (row.key)}
          <div
            class="grid grid-cols-[minmax(0,1fr)_auto_4.75rem] gap-x-3 border-be py-1"
          >
            <dt class="truncate">{row.label}</dt>
            <dd class="text-end font-figures tabular-nums">
              {count(row.value)}
            </dd>
            <dd
              class="text-end font-figures text-muted-foreground tabular-nums"
            >
              {row.years}
            </dd>
          </div>
        {/each}
      </dl>
    </div>
  {/if}
{/snippet}

<div class="grid gap-3">
  <div class="flex flex-wrap items-end justify-between gap-3">
    <Input
      type="search"
      bind:value={query}
      placeholder={m.downloads_build_country_search()}
      aria-label={m.downloads_build_country_search()}
      class="inline-full sm:inline-64"
    />
    <Segmented
      options={[
        { value: "results", label: m.downloads_sort_results() },
        ...(hasTiers
          ? [{ value: "tier" as const, label: m.downloads_sort_tier() }]
          : []),
        { value: "earliest", label: m.downloads_sort_earliest() },
        { value: "name", label: m.downloads_sort_name() },
      ]}
      bind:value={order}
      label={m.downloads_sort_label()}
      size="sm"
    />
  </div>

  <div class="grid text-sm">
    <div
      aria-hidden="true"
      class={cn(
        "grid items-end gap-x-4 border-be-2 border-foreground pbe-1.5 text-[0.75rem] font-semibold text-muted-foreground max-lg:hidden",
        grid,
      )}
    >
      <span></span>
      <span>{m.downloads_col_country()}</span>
      {#if hasTiers}<span>{m.downloads_col_tier()}</span>{/if}
      <span>{m.downloads_col_years()}</span>
      <span class="relative block-4">
        {#each ticks as tick (tick)}
          <span
            class="absolute -translate-x-1/2 font-figures font-normal tabular-nums"
            style:inset-inline-start="{at(tick)}%">{tick}</span
          >
        {/each}
      </span>
      <span class="text-end">{m.downloads_col_elections()}</span>
      <span class="text-end">{m.downloads_col_contests()}</span>
      <span class="text-end">{m.downloads_col_results()}</span>
      <span>{m.downloads_col_finest()}</span>
    </div>

    {#each sorted as country (country.code)}
      {const finest = $derived(country.units.at(-1))}
      {const goals = $derived(
        country.polity == null
          ? []
          : GOAL_ORDER.flatMap((goal) => {
              const found = country.polity?.goals[goal];
              return found == null || found.done + found.open === 0
                ? []
                : [{ goal, ...found }];
            }),
      )}
      <details class="group border-be">
        <summary
          class={cn(
            "grid cursor-pointer list-none grid-cols-[1rem_minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 py-2 hover:bg-secondary/60 focus-visible:outline-2 focus-visible:outline-ring [&::-webkit-details-marker]:hidden",
            grid,
          )}
        >
          <ChevronRightIcon
            class="text-muted-foreground transition-transform block-3.5 inline-3.5 group-open:rotate-90 motion-reduce:transition-none"
            aria-hidden="true"
          />
          <span class="flex items-center gap-2 min-inline-0">
            <span class="truncate font-semibold">{country.label}</span>
            {#if hasTiers}
              <span class="lg:hidden"
                ><TierBadge tier={country.polity?.tier ?? null} /></span
              >
            {/if}
          </span>
          {#if hasTiers}
            <span class="max-lg:hidden"
              ><span class="sr-only">{m.downloads_col_tier()}: </span><TierBadge
                tier={country.polity?.tier ?? null}
              /></span
            >
          {/if}
          <span
            class="font-figures text-[0.8125rem] text-muted-foreground tabular-nums max-lg:col-start-2 max-lg:row-start-2"
            ><span class="sr-only">{m.downloads_col_years()}: </span>{span(
              country.first,
              country.last,
            )}</span
          >
          <span
            aria-hidden="true"
            class="relative block-5 max-lg:col-span-full max-lg:col-start-2 max-lg:row-start-3"
          >
            {#each ticks as tick (tick)}
              <span
                class="inset-block-0 absolute border-s border-border"
                style:inset-inline-start="{at(tick)}%"
              ></span>
            {/each}
            {#if country.first != null}
              <span
                class="absolute inset-bs-1/2 -translate-y-1/2 rounded-[1px] bg-foreground block-1.5"
                style:inset-inline-start="{at(country.first)}%"
                style:inline-size="max(3px, {at((country.last ?? end) + 1) -
                  at(country.first)}%)"
              ></span>
            {/if}
          </span>
          <span class="text-end font-figures tabular-nums max-lg:hidden"
            ><span class="sr-only">{m.downloads_col_elections()}: </span>{count(
              country.elections,
            )}</span
          >
          <span class="text-end font-figures tabular-nums max-lg:hidden"
            ><span class="sr-only">{m.downloads_col_contests()}: </span>{count(
              country.contests,
            )}</span
          >
          <span
            class="text-end font-figures font-semibold tabular-nums max-lg:col-start-3 max-lg:row-start-1"
            ><span class="sr-only">{m.downloads_col_results()}: </span>{count(
              country.results,
            )}</span
          >
          <span
            class="truncate text-muted-foreground max-lg:col-start-3 max-lg:row-start-2 max-lg:text-end max-lg:text-[0.8125rem]"
            >{#if finest?.noun != null}<span class="sr-only"
                >{m.downloads_col_finest()}:
              </span>{finest.noun}{/if}</span
          >
        </summary>
        <div class="grid gap-6 ps-8 pbs-2 pbe-6 max-sm:ps-0">
          {#if country.polity != null}
            <div
              class="grid gap-x-10 gap-y-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
            >
              <div class="grid content-start gap-2">
                <h4
                  class="flex items-center gap-2 text-[0.8125rem] font-semibold"
                >
                  <TierBadge tier={country.polity.tier} />
                  {tierLabel(country.polity.tier)}
                </h4>
                {#if goals.length > 0}
                  <ul class="grid gap-1.5 text-[0.8125rem]">
                    {#each goals as goal (goal.goal)}
                      <li
                        class="grid grid-cols-[minmax(0,8rem)_minmax(0,1fr)_3.5rem] items-center gap-x-3"
                      >
                        <span class="truncate">{goalLabel(goal.goal)}</span>
                        <span
                          class="relative overflow-hidden rounded-[1px] bg-secondary block-1.5"
                          role="img"
                          aria-label={m.downloads_goal_done({
                            done: count(goal.done),
                            total: count(goal.done + goal.open),
                          })}
                        >
                          <span
                            class={cn("absolute inset-y-0 inset-s-0", {
                              "bg-(--yes)": goal.met,
                              "bg-foreground": !goal.met,
                            })}
                            style:inline-size="{Math.max(
                              goal.progress > 0 ? 1 : 0,
                              goal.progress * 100,
                            )}%"
                          ></span>
                        </span>
                        <span class="text-end font-figures tabular-nums"
                          >{percent(goal.progress)}</span
                        >
                      </li>
                    {/each}
                  </ul>
                {/if}
              </div>
              {#if country.polity.blockers.length > 0}
                <div class="grid content-start gap-1.5">
                  <h4 class="text-[0.8125rem] font-semibold">
                    {m.downloads_tier_next({
                      tier: tierLabel(country.polity.blockers[0]?.tier ?? 0),
                    })}
                  </h4>
                  <ul
                    class="grid gap-1 text-[0.8125rem] text-pretty text-muted-foreground"
                  >
                    {#each country.polity.blockers as blocker, index (index)}
                      <li class="border-s-2 border-border ps-2.5">
                        <span class="font-semibold text-foreground"
                          >{goalLabel(blocker.goal)}</span
                        >
                        {blocker.reason}
                      </li>
                    {/each}
                  </ul>
                </div>
              {/if}
            </div>
          {/if}
          <div class="grid gap-x-8 gap-y-5 sm:grid-cols-2 xl:grid-cols-3">
            {@render facts(
              m.downloads_levels(),
              country.levels.map((level) => ({
                key: level.kind,
                label: levelLabel(level.kind),
                value: level.contests,
                years: span(level.first, level.last),
              })),
            )}
            {@render facts(
              m.downloads_units(),
              country.units
                .toReversed()
                .map((unit) => ({
                  key: unit.scheme,
                  label: unit.noun ?? unit.scheme,
                  value: unit.results,
                  years: span(unit.first, unit.last),
                })),
            )}
            {@render facts(
              m.downloads_election_kinds(),
              country.election_kinds.map((kind) => ({
                key: kind.kind,
                label: electionLabel(kind.kind),
                value: kind.count,
                years: span(kind.first, kind.last),
              })),
            )}
            {@render facts(
              m.downloads_questions(),
              country.ballot_questions.map((question) => ({
                key: question.type,
                label: questionLabel(question.type),
                value: question.count,
                years: span(question.first, null),
              })),
            )}
            {@render facts(
              m.downloads_formulas(),
              country.formulas.map((formula) => ({
                key: formula.formula,
                label: formulaLabel(formula.formula),
                value: formula.contests,
                years: "",
              })),
            )}
          </div>
          <div
            class="flex flex-wrap items-center gap-x-5 gap-y-2 text-[0.8125rem]"
          >
            <Button
              size="sm"
              variant="outline"
              onclick={() => onDownload(country.code)}
              ><DownloadIcon />{m.downloads_country_download({
                country: country.label,
              })}</Button
            >
            <a
              href="/{country.code.toLowerCase()}"
              class="font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
              >{m.downloads_country_open({ country: country.label })}</a
            >
            {#if country.gaps > 0}
              <a
                href="/coverage/{country.code.toLowerCase()}"
                class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                >{m.downloads_country_gaps({ count: country.gaps })}</a
              >
            {/if}
          </div>
        </div>
      </details>
    {:else}
      <p class="py-3 text-sm text-muted-foreground">
        {m.downloads_build_no_country()}
      </p>
    {/each}
  </div>
</div>
