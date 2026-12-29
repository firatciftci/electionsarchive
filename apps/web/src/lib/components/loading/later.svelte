<script lang="ts">
  import type { ComponentProps, Snippet } from "svelte";
  import { near } from "#lib/near.js";
  import Loading from "./loading.svelte";

  const {
    children,
    ...loading
  }: Omit<ComponentProps<typeof Loading>, "onnear"> & { children: Snippet } =
    $props();

  let isNear = $state(false);
</script>

{#if isNear}
  {@render children()}
{:else}
  <Loading {...loading} onnear={near(() => (isNear = true))} />
{/if}
