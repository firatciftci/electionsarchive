<script lang="ts">
  import type { Trail } from "./data";

  let { up }: { up: Trail | null } = $props();
</script>

<nav class="trail" aria-label="Breadcrumb">
  <a href="/">World</a>{#each up ?? [] as [path, name] (path)}
    <a href="/{path}">{name ?? path}</a>
  {/each}
</nav>
