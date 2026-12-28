<script lang="ts">
  import type { ReleaseFile } from "#lib/server/downloads.js";
  import {
    BUNDLE_ORDER,
    bytes,
    countryOf,
    groupFiles,
    sectionLabel,
    sectionOf,
    SECTIONS,
    tableNote,
  } from "#lib/downloads.js";
  import { count } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";

  const { files }: { files: Array<ReleaseFile> } = $props();

  const sections = $derived.by(() => {
    const groups = groupFiles(files).map((group) => {
      const places = new Set<string>();
      const bundles = new Set<string>();
      for (const item of group.items) {
        bundles.add(item.bundle);
        for (const file of [...item.parquet, ...item.csv]) {
          const code = countryOf(file);
          if (code != null) {
            places.add(code);
          }
        }
      }
      return {
        ...group,
        places: places.size,
        bundles: BUNDLE_ORDER.filter((bundle) => bundles.has(bundle)),
      };
    });
    return SECTIONS.flatMap((section) => {
      const rows = groups.filter((group) => sectionOf(group.table) === section);
      return rows.length === 0 ? [] : [{ section, rows }];
    });
  });
</script>

<div class="grid gap-8">
  {#each sections as group (group.section)}
    <section class="grid gap-2" aria-labelledby="dictionary-{group.section}">
      <h3
        id="dictionary-{group.section}"
        class="text-[0.9375rem] font-semibold"
      >
        {sectionLabel(group.section)}
      </h3>
      <dl class="grid border-bs-2 border-foreground">
        {#each group.rows as row (row.table)}
          {const note = $derived(tableNote(row.table))}
          <div
            class="grid grid-cols-[minmax(0,11rem)_minmax(0,1fr)_auto] gap-x-6 gap-y-1 border-be py-2.5 max-md:grid-cols-[minmax(0,1fr)_auto]"
          >
            <dt class="font-figures text-sm font-semibold break-all">
              {row.table}
            </dt>
            <dd
              class="grid gap-1 text-[0.8125rem] text-pretty max-md:col-span-full max-md:row-start-2"
            >
              {#if note != null}<span>{note}</span>{/if}
              <span class="text-[0.75rem] text-muted-foreground">
                {#if row.places > 0}
                  {m.downloads_dictionary_split({ count: row.places })}
                {:else if row.items.length > row.bundles.length}
                  {m.downloads_dictionary_parts({ count: row.items.length })}
                {/if}
                {row.bundles.join(", ")}
              </span>
            </dd>
            <dd
              class="grid content-start justify-items-end font-figures text-[0.8125rem] tabular-nums max-md:col-start-2 max-md:row-start-1"
            >
              <span class="font-semibold">{count(row.rows)}</span>
              <span class="text-[0.75rem] text-muted-foreground"
                >{bytes(row.bytes)}</span
              >
            </dd>
          </div>
        {/each}
      </dl>
    </section>
  {/each}
</div>
