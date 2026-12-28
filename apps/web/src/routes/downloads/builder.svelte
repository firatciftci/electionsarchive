<script lang="ts">
  import ChevronRightIcon from "@lucide/svelte/icons/chevron-right";
  import CopyIcon from "@lucide/svelte/icons/copy";
  import DownloadIcon from "@lucide/svelte/icons/download";
  import ListIcon from "@lucide/svelte/icons/list";
  import { toast } from "svelte-sonner";
  import { SvelteSet } from "svelte/reactivity";
  import type { SharedFile } from "#lib/downloads.js";
  import type { ReleaseFile } from "#lib/server/downloads.js";
  import { copy } from "#lib/clipboard.js";
  import { Button } from "#lib/components/ui/button/index.js";
  import { Input } from "#lib/components/ui/input/index.js";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import {
    BUNDLE_ORDER,
    bytes,
    countryName,
    countryOf,
    fileUrl,
    FORMAT_NAMES,
    formatOf,
    groupFiles,
    sectionLabel,
    sectionOf,
    SECTIONS,
    sharedLabel,
    tableRank,
  } from "#lib/downloads.js";
  import { count, fold } from "#lib/format.js";
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    origin,
    calver,
    files,
    shared,
    bundles,
    countries,
  }: {
    origin: string;
    calver: string;
    files: Array<ReleaseFile>;
    shared: Array<SharedFile>;
    bundles: Record<string, { license: string }>;
    countries: SvelteSet<string>;
  } = $props();

  const tables = $derived.by(() => {
    const found = new Map<string, { bytes: number; files: number }>();
    for (const file of files) {
      const entry = found.get(file.table) ?? { bytes: 0, files: 0 };
      entry.bytes += file.bytes;
      entry.files += 1;
      found.set(file.table, entry);
    }
    return [...found]
      .map(([table, entry]) => ({ table, ...entry }))
      .toSorted(
        (a, b) =>
          tableRank(a.table) - tableRank(b.table) ||
          a.table.localeCompare(b.table),
      );
  });
  const sections = $derived(
    SECTIONS.flatMap((section) => {
      const rows = tables.filter((row) => sectionOf(row.table) === section);
      return rows.length === 0 ? [] : [{ section, rows }];
    }),
  );
  const places = $derived.by(() => {
    const found = new Map<string, number>();
    for (const file of files) {
      const code = countryOf(file);
      if (code != null) {
        found.set(code, (found.get(code) ?? 0) + file.bytes);
      }
    }
    return [...found]
      .map(([code, size]) => ({ code, size, label: countryName(code) }))
      .toSorted((a, b) => a.label.localeCompare(b.label));
  });
  const licenses = $derived(
    BUNDLE_ORDER.filter((bundle) =>
      files.some((file) => file.bundle === bundle),
    ),
  );

  const picked = new SvelteSet<string>();
  const unbundled = new SvelteSet<string>();
  let format = $state<"parquet" | "csv" | "both">("parquet");
  let search = $state("");
  let isEverything = $state(true);

  const isPicked = (table: string) => isEverything || picked.has(table);

  function toggle(table: string) {
    if (isEverything) {
      isEverything = false;
      for (const row of tables) {
        picked.add(row.table);
      }
    }
    if (picked.has(table)) {
      picked.delete(table);
    } else {
      picked.add(table);
    }
  }

  function pickSection(rows: Array<{ table: string }>, isOn: boolean) {
    if (isEverything) {
      isEverything = false;
      for (const row of tables) {
        picked.add(row.table);
      }
    }
    for (const row of rows) {
      if (isOn) {
        picked.add(row.table);
      } else {
        picked.delete(row.table);
      }
    }
  }

  function pickAll(isOn: boolean) {
    picked.clear();
    isEverything = isOn;
  }

  function toggleCountry(code: string) {
    if (countries.has(code)) {
      countries.delete(code);
    } else {
      countries.add(code);
    }
  }

  function toggleBundle(bundle: string) {
    if (unbundled.has(bundle)) {
      unbundled.delete(bundle);
    } else {
      unbundled.add(bundle);
    }
  }

  function reset() {
    pickAll(true);
    countries.clear();
    unbundled.clear();
    format = "parquet";
    search = "";
  }

  const chosen = $derived(
    files.filter((file) => {
      if (!isPicked(file.table) || unbundled.has(file.bundle)) {
        return false;
      }
      const kind = formatOf(file);
      if (format === "parquet" && kind === "csv") {
        return false;
      }
      if (format === "csv" && kind !== "csv" && file.table !== "geometry") {
        return false;
      }
      const code = countryOf(file);
      return countries.size === 0 || code == null || countries.has(code);
    }),
  );
  const total = $derived.by(() => {
    let size = 0;
    for (const file of chosen) {
      size += file.bytes;
    }
    return size;
  });
  const rows = $derived.by(() => {
    let sum = 0;
    for (const group of groupFiles(chosen)) {
      sum += group.rows;
    }
    return sum;
  });
  const urls = $derived([
    ...shared.map((file) => fileUrl(origin, calver, file)),
    ...chosen.map((file) => fileUrl(origin, calver, file.file)),
  ]);
  const command = $derived(
    `curl -L --remote-name-all \\\n  ${urls.map((url) => `"${url}"`).join(" \\\n  ")}`,
  );
  const groups = $derived(groupFiles(chosen));
  const needle = $derived(fold(search.trim()));
  const matching = $derived(
    needle === ""
      ? places
      : places.filter(
          (place) =>
            fold(place.label).includes(needle) ||
            fold(place.code).includes(needle),
        ),
  );
  const isChanged = $derived(
    !isEverything ||
      countries.size > 0 ||
      unbundled.size > 0 ||
      format !== "parquet",
  );

  function save() {
    const blob = new Blob([`${urls.join("\n")}\n`], { type: "text/plain" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `electionsarchive-${calver}-urls.txt`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  function copyCommand() {
    void copy(command).then(() => toast.success(m.downloads_copied()));
  }
</script>

{#snippet check(isOn: boolean, isMixed: boolean)}
  <span
    aria-hidden="true"
    class={cn(
      "grid shrink-0 place-items-center rounded-[2px] border border-input block-3.5 inline-3.5",
      { "border-foreground bg-foreground text-background": isOn || isMixed },
    )}
  >
    {#if isOn}
      <svg viewBox="0 0 12 12" class="block-2.5 inline-2.5"
        ><path
          d="M2.5 6.2 5 8.6l4.5-5"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
        /></svg
      >
    {:else if isMixed}
      <span class="rounded-full bg-background block-0.5 inline-2"></span>
    {/if}
  </span>
{/snippet}

<div class="grid gap-x-10 gap-y-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,23rem)]">
  <div class="grid content-start gap-8">
    <fieldset class="grid gap-3">
      <div
        class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"
      >
        <legend class="float-start text-[0.9375rem] font-semibold"
          >{m.downloads_build_tables()}</legend
        >
        <span class="flex gap-1 text-[0.8125rem]">
          <Button variant="ghost" size="sm" onclick={() => pickAll(true)}
            >{m.downloads_build_all()}</Button
          >
          <Button variant="ghost" size="sm" onclick={() => pickAll(false)}
            >{m.downloads_build_none()}</Button
          >
        </span>
      </div>
      <div class="grid gap-x-8 border-bs sm:grid-cols-2">
        {#each sections as group (group.section)}
          {const on = $derived(
            group.rows.filter((row) => isPicked(row.table)).length,
          )}
          {const size = $derived.by(() => {
            let sum = 0;
            for (const row of group.rows) {
              if (isPicked(row.table)) {
                sum += row.bytes;
              }
            }
            return sum;
          })}
          <details
            class="group/section border-be"
            open={group.section === "results"}
          >
            <summary
              class="grid cursor-pointer list-none grid-cols-[auto_minmax(0,1fr)_auto_1rem] items-center gap-x-3 py-2 text-[0.8125rem] hover:bg-secondary/60 focus-visible:outline-2 focus-visible:outline-ring [&::-webkit-details-marker]:hidden"
            >
              <button
                type="button"
                class="grid place-items-center rounded-sm p-0.5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                aria-pressed={on === group.rows.length}
                aria-label={sectionLabel(group.section)}
                onclick={(event) => {
                  event.preventDefault();
                  pickSection(group.rows, on < group.rows.length);
                }}
              >
                {@render check(
                  on === group.rows.length,
                  on > 0 && on < group.rows.length,
                )}
              </button>
              <span class="grid min-inline-0">
                <span class="truncate font-semibold"
                  >{sectionLabel(group.section)}</span
                >
                <span
                  class="font-figures text-[0.75rem] text-muted-foreground tabular-nums"
                  >{on}/{group.rows.length}</span
                >
              </span>
              <span
                class="font-figures text-[0.75rem] text-muted-foreground tabular-nums"
                >{bytes(size)}</span
              >
              <ChevronRightIcon
                class="text-muted-foreground transition-transform block-3.5 inline-3.5 group-open/section:rotate-90 motion-reduce:transition-none"
                aria-hidden="true"
              />
            </summary>
            <ul class="grid gap-px ps-7 pbe-2">
              {#each group.rows as row (row.table)}
                <li>
                  <label
                    class="grid cursor-pointer grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-2 rounded-sm py-0.5 text-[0.8125rem] hover:bg-secondary/70 has-focus-visible:outline-2 has-focus-visible:outline-ring"
                  >
                    <input
                      type="checkbox"
                      class="sr-only"
                      checked={isPicked(row.table)}
                      onchange={() => toggle(row.table)}
                    />
                    {@render check(isPicked(row.table), false)}
                    <span
                      class={cn("truncate font-figures", {
                        "text-muted-foreground": !isPicked(row.table),
                      })}>{row.table}</span
                    >
                    <span
                      class="font-figures text-[0.75rem] text-muted-foreground tabular-nums"
                      >{bytes(row.bytes)}</span
                    >
                  </label>
                </li>
              {/each}
            </ul>
          </details>
        {/each}
      </div>
    </fieldset>

    {#if places.length > 0}
      <fieldset class="grid gap-3">
        <div
          class="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1"
        >
          <legend class="float-start text-[0.9375rem] font-semibold"
            >{m.downloads_build_countries()}</legend
          >
          {#if countries.size > 0}
            <Button variant="ghost" size="sm" onclick={() => countries.clear()}
              >{m.downloads_build_all_countries()}</Button
            >
          {/if}
        </div>
        <p class="text-[0.8125rem] text-pretty text-muted-foreground">
          {m.downloads_build_countries_note()}
        </p>
        {#if countries.size > 0}
          <ul
            class="flex flex-wrap gap-1.5"
            aria-label={m.downloads_build_chosen()}
          >
            {#each [...countries].toSorted() as code (code)}
              <li>
                <button
                  type="button"
                  class="inline-flex items-center gap-1.5 rounded-sm bg-foreground px-2 py-0.5 text-[0.8125rem] font-semibold text-background focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                  aria-label={m.downloads_build_remove({
                    country: countryName(code),
                  })}
                  onclick={() => countries.delete(code)}
                  >{countryName(code)}<span aria-hidden="true">×</span></button
                >
              </li>
            {/each}
          </ul>
        {/if}
        <div class="grid gap-2 border-bs pbs-3">
          <Input
            type="search"
            bind:value={search}
            placeholder={m.downloads_build_country_search()}
            aria-label={m.downloads_build_country_search()}
            class="inline-full sm:inline-72"
          />
          <ul
            class="grid grid-cols-1 gap-x-6 overflow-y-auto overscroll-contain pe-1 max-block-64 sm:grid-cols-2 xl:grid-cols-3"
          >
            {#each matching as place (place.code)}
              <li>
                <label
                  class="grid cursor-pointer grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-2 rounded-sm py-0.5 text-[0.8125rem] hover:bg-secondary/70 has-focus-visible:outline-2 has-focus-visible:outline-ring"
                >
                  <input
                    type="checkbox"
                    class="sr-only"
                    checked={countries.has(place.code)}
                    onchange={() => toggleCountry(place.code)}
                  />
                  {@render check(countries.has(place.code), false)}
                  <span class="truncate">{place.label}</span>
                  <span
                    class="font-figures text-[0.75rem] text-muted-foreground tabular-nums"
                    >{bytes(place.size)}</span
                  >
                </label>
              </li>
            {:else}
              <li class="py-1 text-[0.8125rem] text-muted-foreground">
                {m.downloads_build_no_country()}
              </li>
            {/each}
          </ul>
        </div>
      </fieldset>
    {/if}

    <div class="grid gap-6 sm:grid-cols-2">
      <div class="grid content-start gap-2">
        <span id="build-format" class="text-[0.9375rem] font-semibold"
          >{m.downloads_build_format()}</span
        >
        <Segmented
          options={[
            { value: "parquet", label: FORMAT_NAMES.parquet },
            { value: "csv", label: FORMAT_NAMES.csv },
            { value: "both", label: m.downloads_build_both() },
          ]}
          bind:value={format}
          label={m.downloads_build_format()}
          size="sm"
        />
        <p class="text-[0.75rem] text-pretty text-muted-foreground">
          {m.downloads_build_format_note()}
        </p>
      </div>
      {#if licenses.length > 1}
        <fieldset class="grid content-start gap-2">
          <legend class="float-start text-[0.9375rem] font-semibold"
            >{m.downloads_build_license()}</legend
          >
          <ul class="grid gap-px">
            {#each licenses as bundle (bundle)}
              <li>
                <label
                  class="flex cursor-pointer items-center gap-2 rounded-sm py-0.5 text-[0.8125rem] hover:bg-secondary/70 has-focus-visible:outline-2 has-focus-visible:outline-ring"
                >
                  <input
                    type="checkbox"
                    class="sr-only"
                    checked={!unbundled.has(bundle)}
                    onchange={() => toggleBundle(bundle)}
                  />
                  {@render check(!unbundled.has(bundle), false)}
                  <span class="font-figures font-semibold">{bundle}</span>
                  <span class="text-muted-foreground"
                    >{bundles[bundle]?.license ?? ""}</span
                  >
                </label>
              </li>
            {/each}
          </ul>
        </fieldset>
      {/if}
    </div>
  </div>

  <div
    class="sticky inset-be-0 z-10 -mx-4 flex items-center justify-between gap-3 border-bs border-border bg-background/95 px-4 py-2 backdrop-blur-sm lg:hidden max-sm:-mx-3 max-sm:px-3"
  >
    <span class="font-figures text-[0.8125rem] tabular-nums">
      <span class="bg-marker px-1 font-semibold text-[#15171a]"
        >{bytes(total)}</span
      >
      <span class="text-muted-foreground"
        >{m.downloads_build_files({
          count: chosen.length + shared.length,
        })}</span
      >
    </span>
    <Button size="sm" href="#build-selection">{m.downloads_build_copy()}</Button
    >
  </div>

  <aside
    class="grid scroll-mbs-16 content-start gap-4 self-start border-bs-2 border-foreground pbs-4 lg:sticky lg:inset-bs-16"
    aria-labelledby="build-selection"
  >
    <div class="grid gap-1">
      <h3 id="build-selection" class="text-[0.9375rem] font-semibold">
        {m.downloads_build_selection()}
      </h3>
      <p
        class="font-figures text-[2rem] leading-none font-[780] tracking-[-0.02em] tabular-nums"
        aria-live="polite"
      >
        <span class="bg-marker box-decoration-clone px-1 text-[#15171a]"
          >{bytes(total)}</span
        >
      </p>
      <p
        class="font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
      >
        {m.downloads_build_tally({
          files: count(chosen.length + shared.length),
          rows: count(rows),
        })}
      </p>
    </div>

    {#if chosen.length === 0}
      <p class="border-s-[3px] border-marker ps-3 text-[0.8125rem] text-pretty">
        {m.downloads_build_empty()}
      </p>
    {:else}
      <div class="grid gap-2">
        <pre
          class="overflow-auto rounded-sm border border-border bg-secondary px-3 py-2.5 font-figures text-xs/relaxed whitespace-pre max-block-56">{command}</pre>
        <div class="flex flex-wrap gap-2">
          <Button size="sm" onclick={copyCommand}
            ><CopyIcon />{m.downloads_build_copy()}</Button
          >
          <Button size="sm" variant="outline" onclick={save}
            ><ListIcon />{m.downloads_build_save()}</Button
          >
        </div>
        <p class="text-[0.75rem] text-pretty text-muted-foreground">
          {m.downloads_build_shared_note({ files: shared.join(", ") })}
        </p>
      </div>
    {/if}
    {#if isChanged}
      <Button
        variant="ghost"
        size="sm"
        class="justify-self-start"
        onclick={reset}>{m.downloads_build_reset()}</Button
      >
    {/if}
  </aside>
</div>

<div class="grid gap-3 pbs-4">
  <h3 class="text-[0.9375rem] font-semibold">
    {m.downloads_build_files({ count: chosen.length + shared.length })}
  </h3>
  <ul class="grid border-bs text-[0.8125rem]">
    {#each shared as file (file)}
      <li
        class="grid grid-cols-[minmax(0,12rem)_minmax(0,1fr)] gap-x-4 gap-y-0.5 border-be py-1.5 max-sm:grid-cols-1"
      >
        <a
          href="/downloads/{calver}/{file}"
          class="inline-flex items-center gap-1.5 justify-self-start font-figures font-semibold underline decoration-border underline-offset-4 hover:decoration-foreground"
          ><DownloadIcon
            class="shrink-0 text-muted-foreground block-3.5 inline-3.5"
            aria-hidden="true"
          />{file}</a
        >
        <span class="text-pretty text-muted-foreground"
          >{sharedLabel(file)}</span
        >
      </li>
    {/each}
  </ul>
  {#if groups.length > 0}
    <div class="grid">
      {#each groups as group (group.table)}
        <details class="group border-be">
          <summary
            class="grid cursor-pointer list-none grid-cols-[1rem_minmax(0,1fr)_auto_auto] items-baseline gap-x-4 py-2 text-sm hover:bg-secondary/60 focus-visible:outline-2 focus-visible:outline-ring max-sm:grid-cols-[1rem_minmax(0,1fr)_auto] [&::-webkit-details-marker]:hidden"
          >
            <ChevronRightIcon
              class="self-center text-muted-foreground transition-transform block-3.5 inline-3.5 group-open:rotate-90 motion-reduce:transition-none"
              aria-hidden="true"
            />
            <span class="truncate font-figures font-semibold"
              >{group.table}</span
            >
            <span
              class="text-end font-figures text-muted-foreground tabular-nums max-sm:hidden"
              >{m.downloads_rows({ count: group.rows })}</span
            >
            <span class="text-end font-figures tabular-nums"
              >{bytes(group.bytes)}</span
            >
          </summary>
          <ul class="grid ps-8 pbe-3 text-[0.8125rem]">
            {#each group.items as item (item.key)}
              {const first = $derived(item.parquet[0] ?? item.csv[0])}
              {const code = $derived(first == null ? null : countryOf(first))}
              <li
                class="grid grid-cols-[4.5rem_minmax(0,1fr)_auto] items-baseline gap-x-4 gap-y-1 border-bs py-1.5 first:border-bs-0 max-sm:grid-cols-[4.5rem_minmax(0,1fr)]"
              >
                <span class="font-figures text-muted-foreground"
                  >{item.bundle}</span
                >
                <span class="grid min-inline-0">
                  <span class="truncate font-figures"
                    >{item.part === ""
                      ? group.table
                      : item.part}{#if code != null}<span
                        class="ms-2 font-sans text-muted-foreground"
                        >{countryName(code)}</span
                      >{/if}</span
                  >
                  <span
                    class="font-figures text-[0.75rem] text-muted-foreground tabular-nums"
                    >{m.downloads_rows({ count: item.rows })}</span
                  >
                </span>
                <span
                  class="flex flex-wrap justify-end gap-x-4 gap-y-1 max-sm:col-span-full max-sm:col-start-2 max-sm:justify-start"
                >
                  {#each [...item.parquet, ...item.csv] as file, index (file.file)}
                    {const kind = $derived(formatOf(file))}
                    {const same = $derived(
                      kind === "csv" ? item.csv : item.parquet,
                    )}
                    <a
                      href="/downloads/{calver}/{file.file}"
                      title="{file.file}, SHA-256 {file.sha256}"
                      class="inline-flex items-baseline gap-1.5 underline decoration-border underline-offset-4 hover:decoration-foreground"
                      ><span class="font-semibold"
                        >{FORMAT_NAMES[kind]}{same.length > 1
                          ? ` ${(kind === "csv" ? index - item.parquet.length : index) + 1}/${same.length}`
                          : ""}</span
                      ><span
                        class="font-figures text-muted-foreground tabular-nums"
                        >{bytes(file.bytes)}</span
                      ></a
                    >
                  {/each}
                </span>
              </li>
            {/each}
          </ul>
        </details>
      {/each}
    </div>
  {/if}
</div>
