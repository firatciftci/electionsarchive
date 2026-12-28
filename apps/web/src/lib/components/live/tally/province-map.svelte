<script lang="ts">
  import type { BoardDistrict } from "#lib/live/tally.js";
  import { count, percent } from "#lib/format.js";
  import { MAPS } from "#lib/live/maps.js";
  import { m } from "#lib/paraglide/messages.js";

  const {
    map,
    districts,
    label,
  }: { map: string; districts: Array<BoardDistrict>; label: string } = $props();

  const byCode = $derived(
    new Map(districts.map((district) => [district.code, district])),
  );
  const shapes = $derived(MAPS[map] ?? null);
  const paths = $derived(shapes == null ? [] : Object.entries(shapes.paths));
  const legend = $derived.by(() => {
    const found = new Map<
      string,
      { short: string; color: string | null; provinces: number }
    >();
    for (const district of districts) {
      const leader = district.leader;
      if (leader == null) {
        continue;
      }
      const entry = found.get(leader.key) ?? {
        short: leader.short,
        color: leader.color,
        provinces: 0,
      };
      entry.provinces += 1;
      found.set(leader.key, entry);
    }
    return [...found.entries()].toSorted(
      ([, a], [, b]) => b.provinces - a.provinces,
    );
  });

  const waiting = $derived(
    districts.filter((district) => district.leader == null).length,
  );

  function describe(code: string) {
    const district = byCode.get(code);
    if (district == null) {
      return code;
    }
    const leader = district.parties[0];
    return leader == null || leader.votes === 0
      ? district.name
      : `${district.name}: ${leader.short} ${percent((leader.share ?? 0) / 100, 1)}`;
  }
</script>

<figure class="grid gap-3">
  <svg
    viewBox={shapes?.viewBox}
    role="img"
    aria-label={label}
    class="inline-full"
  >
    {#each paths as [code, d] (code)}
      {const district = $derived(byCode.get(code))}
      <a href="#d-{code}" aria-label={describe(code)}>
        <path
          {d}
          class="cursor-pointer stroke-background transition-opacity duration-150 hover:opacity-80 motion-reduce:transition-none"
          fill={district?.leader?.color ?? "var(--color-muted)"}
          stroke-width="1.5"
        >
          <title>{describe(code)}</title>
        </path>
      </a>
    {/each}
  </svg>
  {#if legend.length > 0}
    <figcaption class="grid gap-1.5">
      <span class="text-xs text-muted-foreground">{m.tally_map_note()}</span>
      <ul class="flex flex-wrap gap-x-3 gap-y-1 text-xs tabular-nums">
        {#each legend as [key, entry] (key)}
          <li class="flex items-center gap-1">
            <span
              aria-hidden="true"
              class="rounded-[1px] block-2.5 inline-2.5"
              style:background={entry.color ?? "var(--color-muted-foreground)"}
            ></span>
            <span class="font-semibold">{entry.short}</span>
            <span class="font-figures text-muted-foreground"
              >{count(entry.provinces)}</span
            >
          </li>
        {/each}
        {#if waiting > 0}
          <li class="flex items-center gap-1">
            <span
              aria-hidden="true"
              class="rounded-[1px] bg-muted block-2.5 inline-2.5"
            ></span>
            <span>{m.tally_none_yet()}</span>
            <span class="font-figures text-muted-foreground"
              >{count(waiting)}</span
            >
          </li>
        {/if}
      </ul>
    </figcaption>
  {/if}
</figure>
