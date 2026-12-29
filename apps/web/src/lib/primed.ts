import type { QueryClient, QueryKey } from "@tanstack/svelte-query";
import { isHeavy, Remote } from "#lib/remote.js";
import { orpc } from "#lib/rpc.js";

export type Primed = Array<{ key: QueryKey; data: unknown }>;

export function pack(primed: Primed): Primed {
  return primed.flatMap(({ key, data }) => {
    if (typeof data !== "object" || data == null || !isHeavy(data)) {
      return [{ key, data }];
    }
    return procedure(key) == null ? [] : [{ key, data: new Remote("", data) }];
  });
}

export function prime(client: QueryClient, primed: Primed) {
  for (const { key, data } of primed) {
    const value = data instanceof Remote ? data.value : data;
    if (value != null && client.getQueryData(key) === undefined) {
      client.setQueryData(key, value);
    }
  }
}

export async function gather(client: QueryClient, primed: Primed) {
  prime(client, primed);
  await Promise.all(
    primed.map(async ({ key, data }) => {
      const read = data instanceof Remote ? procedure(key) : null;
      if (read != null) {
        await client.prefetchQuery({
          queryKey: key,
          queryFn: read,
          meta: { quiet: true },
        });
      }
    }),
  );
}

function procedure([path, options]: QueryKey) {
  if (!Array.isArray(path)) {
    return null;
  }
  let at: unknown = orpc;
  for (const step of path) {
    at = (at as Record<string, unknown>)[String(step)];
  }
  const { call } = at as { call: (input: unknown) => Promise<unknown> };
  return async () => call((options as { input: unknown }).input);
}
