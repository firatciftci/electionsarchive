import { Resvg } from "@resvg/resvg-js";
import { Buffer } from "node:buffer";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import satori from "satori";
import { m } from "#lib/paraglide/messages.js";

export type Style = Record<string, string | number>;

export type Node = {
  type: string;
  props: Record<string, unknown> & { style?: Style; children?: unknown };
};

export type Status = "live" | "before" | "certified" | "paused";

export const INK = "#15171a";
export const MUTED = "#5b616a";
export const PAPER = "#ffffff";
export const FILL = "#f2f3f5";
export const RULE = "#dadde2";
export const MARKER = "#ffe03a";
export const ALERT = "#c2410c";
export const NEUTRALS = ["#8a9099", "#a9aeb6", "#c6cad0"];
export const OTHER = blend(MUTED, PAPER, 0.55);
export const WIDTH = 1200;
export const HEIGHT = 630;
export const INNER = 1096;
export const SANS = "Sofia latin, Sofia latin-ext";
export const SERIF = "Piazzolla latin, Piazzolla latin-ext";

const MONOGRAM = `data:image/svg+xml;utf8,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="3" fill="${MARKER}"/><path fill="none" stroke="${INK}" stroke-width="2.4" stroke-linecap="square" d="M9.5 7 V25 M13.75 7 V25 M18 7 V25 M22.25 7 V25 M5.5 21 L26.5 11"/></svg>`,
)}`;

const require = createRequire(import.meta.url);
const fonts = Promise.all(
  (
    [
      ["Piazzolla", "piazzolla", 400],
      ["Sofia", "sofia-sans-semi-condensed", 400],
      ["Sofia", "sofia-sans-semi-condensed", 600],
      ["Sofia", "sofia-sans-semi-condensed", 800],
    ] as const
  ).flatMap(([name, family, weight]) =>
    ["latin", "latin-ext"].map(async (subset) => ({
      name: `${name} ${subset}`,
      weight,
      style: "normal" as const,
      data: await readFile(
        require.resolve(
          `@fontsource/${family}/files/${family}-${subset}-${weight}-normal.woff`,
        ),
      ),
    })),
  ),
);

export const h = (style: Style, children?: unknown): Node => ({
  type: "div",
  props: { style, children },
});

export function line(text: string, style: Style) {
  return h(
    {
      display: "block",
      overflow: "hidden",
      whiteSpace: "nowrap",
      textOverflow: "ellipsis",
      ...style,
    },
    text,
  );
}

export function picture(svg: string, width: number, height: number): Node {
  return {
    type: "img",
    props: {
      src: `data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}`,
      width,
      height,
    },
  };
}

export function isHex(color: string | null | undefined): color is string {
  return color != null && /^#[\da-f]{6}$/iu.test(color);
}

function channels(color: string) {
  return [1, 3, 5].map((start) =>
    Number.parseInt(color.slice(start, start + 2), 16),
  );
}

export function blend(color: string, other: string, share: number) {
  const amount = Math.max(0, Math.min(1, share));
  const base = channels(other);
  return `#${channels(color)
    .map((value, index) =>
      Math.round(value * amount + (base[index] ?? 255) * (1 - amount))
        .toString(16)
        .padStart(2, "0"),
    )
    .join("")}`;
}

export function mix(color: string, share: number) {
  return blend(color, PAPER, share);
}

export function inkOn(fill: string) {
  const [red = 0, green = 0, blue = 0] = channels(fill).map((value) => {
    const unit = value / 255;
    return unit <= 0.04045 ? unit / 12.92 : ((unit + 0.055) / 1.055) ** 2.4;
  });
  const lightness = Math.cbrt(0.2126 * red + 0.7152 * green + 0.0722 * blue);
  return lightness < 0.7 ? PAPER : INK;
}

export function hatch(color: string, isFlipped: boolean) {
  const stripe = isFlipped ? blend(color, INK, 0.45) : mix(color, 0.68);
  return {
    fill: isFlipped ? blend(color, "#000000", 0.84) : mix(color, 0.34),
    stripe,
  };
}

function pill(status: Status) {
  const isLive = status === "live";
  return h(
    {
      display: "flex",
      alignItems: "center",
      gap: 9,
      padding: "4px 14px",
      borderRadius: 999,
      fontSize: 19,
      fontWeight: 600,
      color: isLive ? PAPER : INK,
      backgroundColor: isLive ? INK : PAPER,
      border: `2px solid ${isLive ? INK : RULE}`,
    },
    [
      ...(isLive
        ? [
            h({
              width: 9,
              height: 9,
              borderRadius: 999,
              backgroundColor: PAPER,
            }),
          ]
        : []),
      status === "live"
        ? m.night_status_live()
        : status === "certified"
          ? m.night_status_certified()
          : status === "paused"
            ? m.tally_paused_short()
            : m.night_status_before(),
    ],
  );
}

export function header(status: Status, parts: Array<string | null>) {
  return h(
    {
      display: "flex",
      alignItems: "center",
      justifyContent: "space-between",
      width: INNER,
    },
    [
      h(
        {
          display: "flex",
          alignItems: "center",
          gap: 16,
          fontSize: 20,
          color: MUTED,
        },
        [
          pill(status),
          ...parts
            .filter((part) => part != null && part !== "")
            .map((part) => line(part ?? "", { maxWidth: 430 })),
        ],
      ),
      h(
        {
          display: "flex",
          alignItems: "center",
          gap: 10,
          fontSize: 22,
          fontWeight: 800,
          letterSpacing: "-0.01em",
        },
        [
          { type: "img", props: { src: MONOGRAM, width: 28, height: 28 } },
          m.wordmark(),
        ],
      ),
    ],
  );
}

export async function render(top: Node, body: Node) {
  const svg = await satori(
    h(
      {
        display: "flex",
        flexDirection: "column",
        width: WIDTH,
        height: HEIGHT,
        boxSizing: "border-box",
        padding: "34px 52px 40px",
        backgroundColor: PAPER,
        fontFamily: SANS,
        color: INK,
      },
      [top, h({ display: "flex", flexGrow: 1, width: INNER }, [body])],
    ) as Parameters<typeof satori>[0],
    { width: WIDTH, height: HEIGHT, fonts: await fonts },
  );
  const png = new Resvg(svg, {
    fitTo: { mode: "width", value: WIDTH * 2 },
    font: { loadSystemFonts: false },
  })
    .render()
    .asPng();
  return new Uint8Array(png);
}

export function respond(png: Uint8Array, status: Status) {
  return new Response(new Uint8Array(png), {
    headers: {
      "content-type": "image/png",
      "cache-control":
        status === "certified"
          ? "public, max-age=86400"
          : status === "live"
            ? "public, max-age=60, stale-while-revalidate=60"
            : "public, max-age=300, stale-while-revalidate=300",
    },
  });
}

export function memo<T>(limit: number) {
  const kept = new Map<string, Promise<T>>();
  return async (key: string, make: () => Promise<T>) => {
    let found = kept.get(key);
    if (found == null) {
      found = make();
      kept.set(key, found);
      found.catch(() => kept.delete(key));
      while (kept.size > limit) {
        const oldest = kept.keys().next().value;
        if (oldest == null) {
          break;
        }
        kept.delete(oldest);
      }
    }
    return found;
  };
}
