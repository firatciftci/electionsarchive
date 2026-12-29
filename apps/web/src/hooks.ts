import type { Reroute, Transport } from "@sveltejs/kit/hooks";
import { READ_ONLY } from "$app/env/public";
import { Remote } from "#lib/remote.js";

const CLOSED = /^\/workbench(?:\/|$|\.)/u;

export const reroute: Reroute = (request) => {
  const { pathname } = request.url;
  return READ_ONLY && CLOSED.test(pathname) ? "/closed" : pathname;
};

export const transport: Transport = {
  Remote: {
    encode: (value) => value instanceof Remote && [value.url],
    decode: ([url]: [string]) => new Remote(url),
  },
};
