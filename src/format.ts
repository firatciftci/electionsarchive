const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const share = new Intl.NumberFormat("en-US", {
  style: "percent",
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});

export const number = (value: number | string | null | undefined) =>
  value == null ? "" : whole.format(Number(value));
export const percent = (value: number | null) =>
  value == null || !Number.isFinite(value)
    ? ""
    : value > 0 && value < 0.0005
      ? "<0.1%"
      : share.format(value);

export function date(value: string, precision = "day") {
  if (precision === "year") {
    return value.slice(0, 4);
  }
  return new Date(`${value}T12:00:00Z`).toLocaleDateString(
    "en-US",
    precision === "month"
      ? { month: "long", year: "numeric", timeZone: "UTC" }
      : { dateStyle: "long", timeZone: "UTC" },
  );
}

export const flip = (name: string | null, kind: string) =>
  name != null &&
  kind === "candidate" &&
  !/, (?:jr|sr|ii|iii|iv|v|md|m\.d|phd|ph\.d|esq|dds|cpa|rn)\.?$/iu.test(name)
    ? name.replace(/^([^,\d]+), ([^,\d]+)$/u, "$2 $1")
    : name;

const words = (text: string) => text.replaceAll("_", " ");
export const title = (text: string) =>
  words(text).replace(/^./u, (first) => first.toUpperCase());

const FALLBACK = [
  "#3f6f9f",
  "#b5573c",
  "#5a8a4e",
  "#8a5fa3",
  "#c08a2c",
  "#3b8c8c",
  "#a34d73",
  "#6b7280",
];
export function tint(color: string | null | undefined, index: number) {
  const base = color ?? FALLBACK[index % FALLBACK.length] ?? "#6b7280";
  return `light-dark(${base}, oklch(from ${base} max(l, 0.58) c h))`;
}

export function cn(...parts: Array<string | Record<string, boolean>>) {
  return parts
    .flatMap((part) =>
      typeof part === "string"
        ? [part]
        : Object.entries(part).flatMap(([name, on]) => (on ? [name] : [])),
    )
    .join(" ");
}
