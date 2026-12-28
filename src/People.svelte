<script lang="ts">
  import { fold, scan } from "./data";

  let { name }: { name: string } = $props();

  async function look(asked: string) {
    const folded = fold(asked);
    const found = await scan<
      [string, Array<[string, string | null, string | null]>]
    >("people", `${folded.split(" ").at(-1)} ${folded}\t`, 200);
    return found
      .map(([, runs]) =>
        runs
          .map(([path, party, won]) => ({
            path,
            party,
            won,
            year: /\/(\d{4})-/u.exec(path)?.[1] ?? "",
            place: path.split("/"),
          }))
          .toSorted((a, b) => a.year.localeCompare(b.year)),
      )
      .toSorted((a, b) => b.length - a.length);
  }
  const words = (text: string) =>
    text.replaceAll("-", " ").replace(/^./u, (first) => first.toUpperCase());
</script>

{#await look(name)}
  <h1>{name}</h1>
  <p class="quiet wait">Loading…</p>
{:then people}
  <section class="split">
    <div class="rail">
      <h1>{name}</h1>
      {#if people.length > 1}
        <p class="quiet">
          {people.length} records share this name. They may refer to the same
          person.
        </p>
      {/if}
    </div>
    <div>
      {#each people as runs, i (i)}
        <div class="scroll">
          <table>
            <thead>
              <tr>
                <th>Year</th>
                <th>Contest</th>
                <th>Party</th>
              </tr>
            </thead>
            <tbody>
              {#each runs as run (run.path)}
                <tr>
                  <td>{run.year}</td>
                  <td>
                    <a href="/{run.path}">
                      <span class={{ won: run.won != null }}>
                        {words(run.place.at(-1) ?? "")}
                      </span>
                    </a>
                    <span class="quiet">
                      {run.place
                        .slice(0, -2)
                        .map((part) =>
                          part.length <= 3 ? part.toUpperCase() : words(part),
                        )
                        .join(", ")}
                    </span>
                  </td>
                  <td>{run.party ?? ""}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <br />
      {:else}
        <p>Nobody by this name is in the archive.</p>
      {/each}
    </div>
  </section>
{:catch}
  <h1>{name}</h1>
  <p>These records didn’t load. Check your connection, then reload the page.</p>
{/await}
