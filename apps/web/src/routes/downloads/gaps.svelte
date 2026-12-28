<script lang="ts">
  import DownloadIcon from "@lucide/svelte/icons/download";
  import { countryName, GAP_ORDER, gapLabel, gapNote } from "#lib/downloads.js";
  import { count } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    calver,
    gaps,
  }: {
    calver: string;
    gaps: {
      file: string;
      rows: number;
      categories: Record<string, number>;
      polities: Record<string, number>;
    };
  } = $props();

  const categories = $derived(
    Object.entries(gaps.categories)
      .map(([code, value]) => ({ code, value }))
      .toSorted(
        (a, b) =>
          (GAP_ORDER.indexOf(a.code) + 1 || 99) -
          (GAP_ORDER.indexOf(b.code) + 1 || 99),
      ),
  );
  const places = $derived(
    Object.entries(gaps.polities)
      .map(([code, value]) => ({
        code: code.toUpperCase(),
        label: countryName(code.toUpperCase()),
        value,
      }))
      .toSorted((a, b) => b.value - a.value || a.label.localeCompare(b.label)),
  );
  const most = $derived(Math.max(1, ...places.map((place) => place.value)));
</script>

<div class="grid gap-8">
  <div
    class="grid overflow-hidden rounded-[2px] block-3"
    style:grid-template-columns={categories
      .map((category) => `${String(category.value)}fr`)
      .join(" ")}
    aria-hidden="true"
  >
    {#each categories as category (category.code)}
      <span
        class={cn({
          "bg-foreground": category.code === "known_gap",
          "bg-muted-foreground bg-[repeating-linear-gradient(135deg,transparent_0_3px,var(--background)_3px_5px)]":
            category.code === "blocked",
          "bg-border": category.code === "not_applicable",
        })}
      ></span>
    {/each}
  </div>

  <dl class="grid gap-x-8 gap-y-5 sm:grid-cols-3">
    {#each categories as category (category.code)}
      <div class="grid content-start gap-1 border-bs pbs-2">
        <dt class="flex items-center gap-2 text-[0.8125rem] font-semibold">
          <span
            aria-hidden="true"
            class={cn("shrink-0 rounded-[1px] block-2.5 inline-2.5", {
              "bg-foreground": category.code === "known_gap",
              "bg-muted-foreground": category.code === "blocked",
              "bg-border": category.code === "not_applicable",
            })}
          ></span>
          {gapLabel(category.code)}
        </dt>
        <dd
          class="font-figures text-[1.75rem] leading-none font-[760] tabular-nums"
        >
          {count(category.value)}
        </dd>
        <dd class="text-[0.8125rem] text-pretty text-muted-foreground">
          {gapNote(category.code)}
        </dd>
      </div>
    {/each}
  </dl>

  <div class="grid gap-2">
    <h3 class="text-[0.9375rem] font-semibold">
      {m.downloads_gaps_by_country()}
    </h3>
    <ul class="grid gap-x-10 border-bs text-[0.8125rem] sm:grid-cols-2">
      {#each places as place (place.code)}
        <li
          class="grid grid-cols-[minmax(0,9rem)_minmax(0,1fr)_3.5rem] items-center gap-x-3 border-be py-1"
        >
          <a
            href="/coverage/{place.code.toLowerCase()}"
            class="truncate underline decoration-border underline-offset-4 hover:decoration-foreground"
            >{place.label}</a
          >
          <span aria-hidden="true" class="relative block-1.5">
            <span
              class="absolute inset-y-0 inset-s-0 rounded-e-[1px] bg-foreground"
              style:inline-size="{Math.max(
                1,
                Math.sqrt(place.value / most) * 100,
              )}%"
            ></span>
          </span>
          <span class="text-end font-figures tabular-nums"
            >{count(place.value)}</span
          >
        </li>
      {/each}
    </ul>
  </div>

  <p class="flex flex-wrap items-center gap-x-6 gap-y-2 text-[0.8125rem]">
    <a
      href="/downloads/{calver}/{gaps.file}"
      class="inline-flex items-center gap-1.5 font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
      ><DownloadIcon
        class="text-muted-foreground block-3.5 inline-3.5"
        aria-hidden="true"
      />{gaps.file}</a
    >
    <span class="text-muted-foreground"
      >{m.downloads_gaps_file({ count: gaps.rows })}</span
    >
    <a
      href="/coverage"
      class="underline decoration-border underline-offset-4 hover:decoration-foreground"
      >{m.downloads_gaps_coverage()}</a
    >
  </p>
</div>
