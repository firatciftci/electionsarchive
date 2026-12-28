<script lang="ts">
  import { tick, untrack } from "svelte";
  import { page, type Page } from "./data";
  import About from "./About.svelte";
  import Contest from "./Contest.svelte";
  import Election from "./Election.svelte";
  import Home from "./Home.svelte";
  import People from "./People.svelte";
  import Polity from "./Polity.svelte";
  import Search from "./Search.svelte";
  import { gather, type Gathered } from "./Winners.svelte";
  import { router } from "./router.svelte";

  const path = $derived(router.at.path);

  async function resolve(
    asked: string,
  ): Promise<{ path: string; page: Page; held: Gathered | null } | null> {
    let at = asked.replace(/\.(md|json)$/u, "");
    while (at !== "") {
      const found = await page(at);
      if (found != null) {
        if (at !== asked) {
          router.go(`/${at}`, true);
        }
        return {
          path: at,
          page: found,
          held: found.t === "e" ? await gather(at, found) : null,
        };
      }
      at = at.split("/").slice(0, -1).join("/");
    }
    return null;
  }

  const kind = $derived(
    path === "" || path === "live"
      ? "home"
      : path === "about" || path === "people"
        ? path
        : path === "midterms" || path.startsWith("live/us")
          ? "midterms"
          : "archive",
  );

  let shown = $state.raw<Awaited<ReturnType<typeof resolve>>>();
  let isBusy = $state(false);
  let isFailed = $state(false);

  function settle() {
    if (router.isFresh) {
      router.isFresh = false;
      scrollTo(0, 0);
    }
  }

  async function open(asked: string) {
    isBusy = true;
    isFailed = false;
    try {
      const found = await resolve(asked);
      if (router.at.path === asked || router.at.path === found?.path) {
        shown = found;
        await tick();
        settle();
      }
    } catch {
      isFailed = router.at.path === asked;
    } finally {
      isBusy =
        router.at.path !== asked && router.at.path !== shown?.path && isBusy;
    }
  }

  $effect(() => {
    if (kind === "archive") {
      if (path !== untrack(() => shown?.path)) {
        void open(path);
      }
    } else {
      isBusy = false;
      settle();
    }
  });

  function warm(event: Event) {
    const link =
      event.target instanceof Element ? event.target.closest("a") : null;
    if (
      link != null &&
      link.origin === location.origin &&
      link.pathname.length > 1
    ) {
      page(decodeURI(link.pathname).slice(1)).catch(() => null);
    }
  }

  $effect(() => {
    if (kind !== "archive") {
      document.title = {
        home: "Elections Archive",
        about: "About, Elections Archive",
        people: "People, Elections Archive",
        midterms: "2026 U.S. midterms preview, Elections Archive",
      }[kind];
    }
  });
</script>

<svelte:document onpointerover={warm} onfocusin={warm} />

<div
  class={{ busy: true, on: isBusy }}
  role="status"
  aria-label={isBusy ? "Loading" : undefined}
></div>
<header>
  <a class="brand" href="/">
    <img src="/favicon.svg" alt="" width="28" height="28" />Elections Archive
  </a>
  {#if kind !== "home"}<Search />{/if}
  <nav><a href="/midterms">Midterms preview</a><a href="/about">About</a></nav>
</header>

<main>
  {#if kind === "home"}
    <Home />
  {:else if kind === "about"}
    <About />
  {:else if kind === "people"}
    <People name={router.at.query.get("name") ?? ""} />
  {:else if kind === "midterms"}
    {#await import("./Preview.svelte") then { default: Preview }}
      <Preview />
    {/await}
  {:else}
    {#if isFailed}
      <h1>This page didn’t load</h1>
      <p>Check your connection, then reload the page.</p>
    {:else if shown === null}
      <h1>Page not found</h1>
      <p>
        Nothing in the archive has this address. Search for a place, or
        <a href="/">start from the map</a>.
      </p>
    {:else if shown?.page.t === "p"}
      <Polity path={shown.path} polity={shown.page} />
    {:else if shown?.page.t === "e"}
      <Election path={shown.path} election={shown.page} held={shown.held} />
    {:else if shown?.page.t === "c"}
      <Contest path={shown.path} contest={shown.page} />
    {/if}
  {/if}
</main>

<footer>
  <a href="/about">About</a>
  <a href="https://dataverse.harvard.edu/dataverse/electionsarchive">
    Download the data
  </a>
  <a href="https://github.com/firatciftci/electionsarchive">Source code</a>
</footer>

<style>
  .busy {
    position: fixed;
    z-index: 9;
    inset: 0 0 auto;
    height: 3px;
    background: var(--tally);
    transform: scaleX(0);
    transform-origin: left;
    opacity: 0;
  }
  .busy.on {
    opacity: 1;
    transform: scaleX(0.85);
    transition:
      transform 4s cubic-bezier(0.1, 0.7, 0.2, 1) 0.15s,
      opacity 0s 0.15s;
  }
</style>
