<script lang="ts">
  import type { Snippet } from "svelte";
  import { Loading } from "#lib/components/loading/index.js";

  let {
    width = $bindable(0),
    reserve = null,
    class: className,
    children,
  }: {
    width?: number;
    reserve?: string | null;
    class?: string;
    children: Snippet;
  } = $props();
</script>

<div
  bind:clientWidth={width}
  class={className}
  style:block-size={width === 0 ? reserve : null}
>
  {#if width > 0}
    {@render children()}
  {:else if reserve != null}
    <Loading shape="trend" reserve="100%" />
  {/if}
</div>
