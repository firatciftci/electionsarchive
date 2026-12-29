<script lang="ts">
  import { m } from "#lib/paraglide/messages.js";
  import { cn } from "#lib/utils.js";

  const {
    reserve,
    class: className,
    onretry,
  }: { reserve?: string; class?: string; onretry: () => unknown } = $props();
</script>

<div
  class={cn(
    "flex flex-wrap place-content-center items-baseline gap-x-3 border border-dashed border-border px-4 py-3 text-sm text-muted-foreground",
    className,
  )}
  style:min-block-size={reserve}
  role="alert"
>
  <p>{m.loading_failed()}</p>
  <button
    class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
    type="button"
    onclick={() => void onretry()}>{m.contest_body_retry()}</button
  >
</div>
