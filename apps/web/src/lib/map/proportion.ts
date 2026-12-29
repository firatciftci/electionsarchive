import type { Box } from "./engine.svelte.js";

function northing(latitude: number) {
  return Math.log(Math.tan(Math.PI / 4 + (latitude * Math.PI) / 360));
}

export function proportion({ west, south, east, north }: Box) {
  const wide = ((east - west) * Math.PI) / 180;
  const tall = Math.max(northing(north) - northing(south), 0.0001);
  return Math.min(2, Math.max(0.8, (wide / tall) * 1.04));
}

const BOXED = 0.84;
const LENSED = 150;

export function reserved(
  map: {
    frame: Box;
    parted?: { inset?: { ks: Array<number> } | null } | null;
  } | null,
  places: number,
  chrome = 12.75,
) {
  const isBoxed = (map?.parted?.inset?.ks.length ?? 0) > 0;
  const ratio = map == null ? 1 : proportion(map.frame) * (isBoxed ? BOXED : 1);
  return `calc(min(38rem, 70svh, 100cqi / ${ratio}) + max(${chrome}rem, ${chrome + 23}rem - 53cqi) + ${places < LENSED ? 0 : 19.5}rem)`;
}
