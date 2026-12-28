<script lang="ts">
  import { refreshAll } from "$app/navigation";
  import { page } from "$app/state";
  import { onMount } from "svelte";
  import Full from "#lib/components/live/full/full.svelte";
  import { localize } from "#lib/live/prefs.svelte.js";
  import { m } from "#lib/paraglide/messages.js";
  import { orpc } from "#lib/rpc.js";
  import type { PageProps } from "./$types";

  const { data }: PageProps = $props();

  let clock = $state(Date.now());
  let isOffline = $state(false);

  const election = $derived(data.election);
  const heading = $derived(m.livemap_title({ title: election.title }));
  const description = $derived(
    m.livemap_description({ title: election.title }),
  );
  const canonical = $derived(`${page.url.origin}${page.url.pathname}`);
  const image = $derived(
    `${page.url.origin}/og/live/${election.slug}.png${election.newest == null ? "" : `?v=${encodeURIComponent(election.newest)}`}`,
  );
  const alt = $derived(m.night_og_nation_alt({ title: election.title }));

  const check = async () => {
    const { stamp } = data;
    try {
      const probe = await orpc.live.stamp.call({ path: stamp.path });
      isOffline = false;
      if (
        probe.newest !== stamp.newest ||
        probe.isCertified !== stamp.isCertified
      ) {
        await refreshAll();
      }
    } catch {
      isOffline = true;
    }
  };

  onMount(() => {
    void check();
    const timer = setInterval(() => {
      clock = Date.now();
      void check();
    }, 30_000);
    return () => clearInterval(timer);
  });

  $effect(localize);
</script>

<svelte:head>
  <title>{heading} | {m.wordmark()}</title>
  <meta name="description" content={description} />
  <link rel="canonical" href={canonical} />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content={m.wordmark()} />
  <meta property="og:locale" content="en_US" />
  <meta property="og:title" content={heading} />
  <meta property="og:description" content={description} />
  <meta property="og:url" content={canonical} />
  <meta property="og:image" content={image} />
  <meta property="og:image:secure_url" content={image} />
  <meta property="og:image:type" content="image/png" />
  <meta property="og:image:width" content="2400" />
  <meta property="og:image:height" content="1260" />
  <meta property="og:image:alt" content={alt} />
  {#if election.newest != null}
    <meta property="og:updated_time" content={election.newest} />
  {/if}
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content={heading} />
  <meta name="twitter:description" content={description} />
  <meta name="twitter:image" content={image} />
  <meta name="twitter:image:alt" content={alt} />
</svelte:head>

<Full
  {election}
  estimates={data.estimates}
  nation={data.nation}
  control={data.control}
  districts={data.districts}
  geography={data.geography}
  legislature={data.legislature}
  around={data.around}
  nationPath={data.nationPath}
  names={data.names}
  frame={data.frame}
  boxes={data.boxes}
  {clock}
  {isOffline}
  forecasts={data.shown.forecasts}
/>
