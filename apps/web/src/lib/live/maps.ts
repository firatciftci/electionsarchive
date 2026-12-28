import esProvinces from "#lib/live/es-provinces.json";

export const MAPS: Record<
  string,
  { viewBox: string; paths: Record<string, string> }
> = { "es-provinces": esProvinces };
