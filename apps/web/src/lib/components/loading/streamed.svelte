<script lang="ts" generics="T">
  import type { ComponentProps, Snippet } from "svelte";
  import { refreshAll } from "$app/navigation";
  import { cn } from "#lib/utils.js";
  import { arrive } from "./arrive.js";
  import Failed from "./failed.svelte";
  import Loading from "./loading.svelte";

  const {
    promise,
    shape,
    rows,
    reserve,
    isInset,
    class: className,
    children,
  }: {
    promise: T;
    shape?: ComponentProps<typeof Loading>["shape"];
    rows?: number;
    reserve?: string;
    isInset?: boolean;
    class?: string;
    children: Snippet<[Awaited<T>]>;
  } = $props();
</script>

{#await promise}
  {#if shape != null}
    <Loading {shape} {rows} {reserve} {isInset} class={className} />
  {/if}
{:then value}
  <div class={cn("min-inline-0", className ?? "contents")} in:arrive>
    {@render children(value)}
  </div>
{:catch}
  <Failed {reserve} class={className} onretry={refreshAll} />
{/await}
