<script lang="ts" generics="T">
  import type { QueryFunction, QueryKey } from "@tanstack/svelte-query";
  import type { ComponentProps, Snippet } from "svelte";
  import { createQuery } from "@tanstack/svelte-query";
  import { near } from "#lib/near.js";
  import { cn } from "#lib/utils.js";
  import { arrive } from "./arrive.js";
  import Failed from "./failed.svelte";
  import Loading from "./loading.svelte";

  const {
    query,
    shape,
    rows,
    reserve,
    isInset,
    class: className,
    children,
  }: {
    query: { queryKey: QueryKey; queryFn?: QueryFunction<T, never> | symbol };
    shape: ComponentProps<typeof Loading>["shape"];
    rows?: number;
    reserve?: string;
    isInset?: boolean;
    class?: string;
    children: Snippet<[T]>;
  } = $props();

  let isNear = $state(false);
  const found = createQuery(() => ({
    ...query,
    queryFn: query.queryFn as QueryFunction<T>,
    enabled: isNear,
    meta: { quiet: true },
  }));
</script>

{#if found.data !== undefined}
  <div class={cn("min-inline-0", className ?? "contents")} in:arrive>
    {@render children(found.data)}
  </div>
{:else if found.isError}
  <Failed {reserve} class={className} onretry={async () => found.refetch()} />
{:else}
  <Loading
    {shape}
    {rows}
    {reserve}
    {isInset}
    class={className}
    onnear={near(() => (isNear = true))}
  />
{/if}
