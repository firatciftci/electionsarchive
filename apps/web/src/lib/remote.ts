import { browser, version } from "$app/env";
import { makeQueryClient } from "#lib/query-client.js";

const LIGHT = 4096;

const weights = new WeakMap<object, number>();

export class Remote<T> {
  readonly url: string;
  readonly value: T | null;

  constructor(url: string, value: T | null = null) {
    this.url = url;
    this.value = value;
  }
}

export function isHeavy(value: object) {
  const weight = weights.get(value) ?? JSON.stringify(value).length;
  weights.set(value, weight);
  return weight > LIGHT;
}

export function apart<T extends object>(url: string, value: T) {
  return isHeavy(value) ? new Remote(url, value) : value;
}

export function remote<T>(url: string) {
  return {
    queryKey: ["data", url],
    queryFn: async ({ signal }: { signal: AbortSignal }): Promise<T> => {
      const sent = new URL(url, location.origin);
      sent.searchParams.set("build", version);
      const response = await fetch(sent, { signal });
      if (!response.ok) {
        throw new Error(String(response.status));
      }
      const found: T = await response.json();
      return found;
    },
    retry: 1,
    meta: { quiet: true },
  };
}

export async function open<T extends object>(found: T | Remote<T>): Promise<T>;
export async function open<T extends object, W>(
  found: T | Remote<T>,
  read: (sent: W) => T,
): Promise<T>;
export async function open<T extends object, W>(
  found: T | Remote<T>,
  read?: (sent: W) => T,
): Promise<T> {
  if (!(found instanceof Remote)) {
    return found;
  }
  if (found.value != null) {
    return found.value;
  }
  if (!browser) {
    throw new Error(`${found.url} has no value on the server`);
  }
  const client = makeQueryClient();
  return read == null
    ? client.fetchQuery(remote<T>(found.url))
    : read(await client.fetchQuery(remote<W>(found.url)));
}
