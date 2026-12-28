<script lang="ts">
  import { SCENE } from "#lib/agents.js";

  type Point = [number, number];

  const uid = $props.id();
  const ids = {
    country: `${uid}-country`,
    lens: `${uid}-lens`,
    hatch: `${uid}-hatch`,
    glow: `${uid}-glow`,
  };

  const INK = "#15171a";
  const PAPER = "#ffffff";
  const TINT = "#e8eaee";
  const SOFT = "#f2f3f5";
  const MARKER = "#ffe03a";
  const RED = "#d63c33";
  const BLUE = "#2e64c7";
  const GREEN = "#2f9461";
  const PURPLE = "#7b49b8";
  const GRAY = "#a3a9b1";
  const DX = 0.5;
  const DY = -0.32;
  const WALL = 440;

  const r = (value: number) => Math.round(value * 10) / 10;
  const at = ([x, y]: Point) => `${r(x)} ${r(y)}`;
  const line = (points: Array<Point>) => `M${points.map(at).join("L")}`;
  const shape = (points: Array<Point>) => `${line(points)}Z`;

  function random(seed: number) {
    let state = seed >>> 0;
    return () => {
      state = (state + 0x6d2b79f5) >>> 0;
      let mixed = state;
      mixed = Math.imul(mixed ^ (mixed >>> 15), mixed | 1);
      mixed ^= mixed + Math.imul(mixed ^ (mixed >>> 7), mixed | 61);
      return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
    };
  }

  function prism(x: number, y: number, w: number, h: number, depth: number) {
    const dx = depth * DX;
    const dy = depth * DY;
    return {
      front: shape([
        [x, y],
        [x + w, y],
        [x + w, y + h],
        [x, y + h],
      ]),
      top: shape([
        [x, y],
        [x + w, y],
        [x + w + dx, y + dy],
        [x + dx, y + dy],
      ]),
      side: shape([
        [x + w, y],
        [x + w + dx, y + dy],
        [x + w + dx, y + h + dy],
        [x + w, y + h],
      ]),
    };
  }

  function smooth(points: Array<Point>) {
    const count = points.length;
    const pick = (index: number) =>
      points[(index + count) % count] ?? ([0, 0] as Point);
    let d = `M${at(pick(0))}`;
    for (let index = 0; index < count; index += 1) {
      const [x0, y0] = pick(index - 1);
      const [x1, y1] = pick(index);
      const [x2, y2] = pick(index + 1);
      const [x3, y3] = pick(index + 2);
      d += `C${at([x1 + (x2 - x0) / 6, y1 + (y2 - y0) / 6])} ${at([
        x2 - (x3 - x1) / 6,
        y2 - (y3 - y1) / 6,
      ])} ${at([x2, y2])}`;
    }
    return `${d}Z`;
  }

  function catenary(from: Point, to: Point, sag: number) {
    const half = (to[0] - from[0]) / 2;
    const middle = from[0] + half;
    const low = Math.max(from[1], to[1]) + sag;
    let lo = 1;
    let hi = 1e5;
    for (let step = 0; step < 80; step += 1) {
      const mid = (lo + hi) / 2;
      if (mid * (Math.cosh(half / mid) - 1) > sag) {
        lo = mid;
      } else {
        hi = mid;
      }
    }
    const a = (lo + hi) / 2;
    const samples: Array<Point> = [];
    for (let index = 0; index <= 240; index += 1) {
      const x = from[0] + (index / 240) * half * 2;
      samples.push([x, low - a * (Math.cosh((x - middle) / a) - 1)]);
    }
    const lengths = [0];
    for (let index = 1; index < samples.length; index += 1) {
      const [ax, ay] = samples[index - 1] ?? [0, 0];
      const [bx, by] = samples[index] ?? [0, 0];
      lengths.push((lengths[index - 1] ?? 0) + Math.hypot(bx - ax, by - ay));
    }
    const total = lengths.at(-1) ?? 0;
    const along = (distance: number): Point => {
      const index = Math.max(
        1,
        lengths.findIndex((length) => length >= distance),
      );
      const start = lengths[index - 1] ?? 0;
      const span = (lengths[index] ?? start) - start;
      const t = span === 0 ? 0 : (distance - start) / span;
      const [ax, ay] = samples[index - 1] ?? [0, 0];
      const [bx, by] = samples[index] ?? [ax, ay];
      return [ax + (bx - ax) * t, ay + (by - ay) * t];
    };
    return { d: line(samples), total, along };
  }

  const NAILS: Array<Point> = [
    [24, 20],
    [600, 16],
    [1176, 20],
  ];
  const PENNANT = { width: 30, height: 30, gap: 9, margin: 22 };

  const bunting = [
    [NAILS[0], NAILS[1]],
    [NAILS[1], NAILS[2]],
  ].map(([from = [0, 0], to = [0, 0]], swag) => {
    const string = catenary(from, to, 36);
    const step = PENNANT.width + PENNANT.gap;
    const room = string.total - PENNANT.margin * 2;
    const count = Math.floor((room + PENNANT.gap) / step);
    const lead = PENNANT.margin + (room - (count * step - PENNANT.gap)) / 2;
    const flags = Array.from({ length: count }, (_, index) => {
      const start = lead + index * step;
      const [ax, ay] = string.along(start);
      const [bx, by] = string.along(start + PENNANT.width);
      const angle = Math.atan2(by - ay, bx - ax);
      const gx = Math.sin(angle);
      const gy = Math.cos(angle);
      const blend = 0.7;
      const nx = gx * blend;
      const ny = 1 - blend + gy * blend;
      const norm = Math.hypot(nx, ny);
      const half = Math.hypot(bx - ax, by - ay) / 2;
      const apex: Point = [
        (nx / norm) * PENNANT.height,
        (ny / norm) * PENNANT.height,
      ];
      return {
        key: `${swag}-${index}`,
        transform: `translate(${at([(ax + bx) / 2, (ay + by) / 2])}) rotate(${r((angle * 180) / Math.PI)})`,
        d: shape([[-half, 0], [half, 0], apex]),
        hem: line([
          [-half, 2.5],
          [half, 2.5],
        ]),
        isMarker: (index + swag) % 2 === 0,
        wait: `${r(-((swag * count + index) * 0.23) % 4.6)}s`,
      };
    });
    return { key: swag, d: string.d, flags };
  });

  const rosette = (() => {
    const [cx, cy] = NAILS[1] ?? [0, 0];
    const points: Array<Point> = [];
    for (let index = 0; index < 32; index += 1) {
      const angle = (index / 32) * Math.PI * 2;
      const radius = index % 2 === 0 ? 15 : 12.5;
      points.push([
        cx + Math.cos(angle) * radius,
        cy + Math.sin(angle) * radius,
      ]);
    }
    const tail = (lean: number) => {
      const top: Point = [cx + lean * 3, cy + 6];
      const bottom = cy + 50;
      const x = cx + lean * 12;
      return shape([
        [top[0] - 5, top[1]],
        [top[0] + 5, top[1]],
        [x + 5, bottom],
        [x, bottom - 6],
        [x - 5, bottom],
      ]);
    };
    return {
      cx,
      cy,
      pleats: shape(points),
      tails: [
        { key: "left", d: tail(-1), fill: RED },
        { key: "right", d: tail(1), fill: BLUE },
      ],
    };
  })();

  const cabinet = (() => {
    const x = 72;
    const y = 222;
    const w = 264;
    const h = 226;
    const depth = 56;
    const body = prism(x, y, w, h, depth);
    const columns = 4;
    const rows = 4;
    const inset = 12;
    const cellW = (w - inset * 2) / columns;
    const cellH = (h - inset * 2 - 6) / rows;
    const open = { column: 2, row: 1 };
    const drawers: Array<{
      key: string;
      x: number;
      y: number;
      w: number;
      h: number;
      isOpen: boolean;
    }> = [];
    for (let row = 0; row < rows; row += 1) {
      for (let column = 0; column < columns; column += 1) {
        drawers.push({
          key: `${row}-${column}`,
          x: x + inset + column * cellW + 3,
          y: y + inset + row * cellH + 3,
          w: cellW - 6,
          h: cellH - 6,
          isOpen: row === open.row && column === open.column,
        });
      }
    }
    return { x, y, w, h, depth, body, drawers };
  })();

  const drawer = (() => {
    const slot = cabinet.drawers.find((entry) => entry.isOpen);
    const sx = slot?.x ?? 0;
    const sy = slot?.y ?? 0;
    const sw = slot?.w ?? 0;
    const sh = slot?.h ?? 0;
    const pull = 34;
    const ox = -pull * DX;
    const oy = -pull * DY;
    const fx = sx + ox;
    const fy = sy + oy;
    const lift = 15;
    const card = (depth: number, tab: number) => {
      const left = fx + depth * DX + 3;
      const right = fx + sw + depth * DX - 3;
      const top = fy + depth * DY - 5;
      const bottom = fy + depth * DY + 1;
      const notch = left + 4 + tab * (right - left - 20);
      return {
        key: depth,
        d: shape([
          [left, bottom],
          [left, top],
          [notch, top],
          [notch + 2, top - 3.5],
          [notch + 10, top - 3.5],
          [notch + 12, top],
          [right, top],
          [right, bottom],
        ]),
      };
    };
    const cards = [
      [30, 0.15],
      [25, 0.7],
      [20, 0.4],
      [10, 0.85],
      [5, 0.05],
    ].map(([depth = 0, tab = 0]) => ({
      ...card(depth, tab),
      isAhead: depth < lift,
    }));
    return {
      cavity: shape([
        [sx, sy],
        [sx + sw, sy],
        [sx + sw, sy + sh],
        [sx, sy + sh],
      ]),
      side: shape([
        [fx + sw, fy],
        [sx + sw, sy],
        [sx + sw, sy + sh],
        [fx + sw, fy + sh],
      ]),
      top: shape([
        [fx, fy],
        [sx, sy],
        [sx + sw, sy],
        [fx + sw, fy],
      ]),
      front: { x: fx, y: fy, w: sw, h: sh },
      behind: cards.filter((entry) => !entry.isAhead),
      ahead: cards.filter((entry) => entry.isAhead),
      card: {
        x: fx + lift * DX + sw * 0.24,
        y: fy + lift * DY - 30,
        w: sw * 0.5,
        h: 30,
      },
    };
  })();

  const books = (() => {
    const baseDepth = 30;
    const bx = cabinet.x + 14 + baseDepth * DX;
    const by = cabinet.y + baseDepth * DY;
    const specs = [
      { w: 15, h: 58, fill: BLUE },
      { w: 19, h: 70, fill: PAPER },
      { w: 13, h: 54, fill: RED },
      { w: 21, h: 76, fill: SOFT },
      { w: 16, h: 63, fill: GREEN },
    ];
    let cursor = bx;
    const standing = specs.map((spec, index) => {
      const left = cursor;
      cursor += spec.w + 1;
      return {
        key: index,
        x: left,
        y: by - spec.h,
        w: spec.w,
        h: spec.h,
        fill: spec.fill,
        bands: line([
          [left, by - spec.h + 9],
          [left + spec.w, by - spec.h + 9],
        ]).concat(
          line([
            [left, by - 10],
            [left + spec.w, by - 10],
          ]),
        ),
        label: { x: left + spec.w / 2 - 3, y: by - spec.h / 2 - 9 },
      };
    });
    const lean = 17;
    const leanW = 14;
    const leanH = 66;
    const pivot: Point = [
      cursor + leanW + leanH * Math.sin((lean * Math.PI) / 180),
      by,
    ];
    return { standing, leaning: { pivot, w: leanW, h: leanH, lean }, by };
  })();

  const ballotBox = (() => {
    const depth = 28;
    const x = 226 + 8 * DX;
    const base = cabinet.y + 8 * DY;
    const w = 92;
    const h = 52;
    const lid = 10;
    return {
      body: prism(x, base - h, w, h, depth),
      lid: prism(x - 4, base - h - lid, w + 8, lid, depth + 4),
      slot: shape([
        [x + 30 + (depth / 2) * DX, base - h - lid + (depth / 2) * DY],
        [x + 62 + (depth / 2) * DX, base - h - lid + (depth / 2) * DY],
        [x + 62 + (depth / 2 + 3) * DX, base - h - lid + (depth / 2 + 3) * DY],
        [x + 30 + (depth / 2 + 3) * DX, base - h - lid + (depth / 2 + 3) * DY],
      ]),
      ballot: {
        x: x + 34 + (depth / 2) * DX,
        y: base - h - lid + (depth / 2) * DY - 30,
      },
      label: { x: x + w / 2 - 16, y: base - h + 14 },
    };
  })();

  const table = (() => {
    const board = { x: 432, y: 198, w: 316, h: 178, depth: 10 };
    const sheet = { x: 450, y: 212, w: 280, h: 150 };
    const ledge = prism(board.x - 10, board.y + board.h, board.w + 20, 9, 22);
    const leg = (top: Point, foot: Point, width: number) =>
      shape([
        [top[0] - width / 2, top[1]],
        [top[0] + width / 2, top[1]],
        [foot[0] + width / 2, foot[1]],
        [foot[0] - width / 2, foot[1]],
      ]);
    const legTop = board.y + board.h + 9;
    const floor = WALL + 92 * -DY;
    const back = { dx: 52 * DX, dy: 52 * DY };
    return {
      board: prism(board.x, board.y, board.w, board.h, board.depth),
      sheet,
      ledge,
      legs: [
        leg([480, legTop], [458, floor], 10),
        leg([700, legTop], [722, floor], 10),
      ],
      backLegs: [
        leg(
          [480 + back.dx, legTop + back.dy],
          [458 + back.dx, floor + back.dy],
          9,
        ),
        leg(
          [700 + back.dx, legTop + back.dy],
          [722 + back.dx, floor + back.dy],
          9,
        ),
      ],
      rail: shape([
        [466, floor - 34],
        [714, floor - 34],
        [715, floor - 27],
        [465, floor - 27],
      ]),
      pencil: { x: 486, y: board.y + board.h - 4 },
      corners: [
        { key: "a", x: sheet.x - 6, y: sheet.y - 3, angle: -38 },
        { key: "b", x: sheet.x + sheet.w - 18, y: sheet.y - 6, angle: 36 },
        { key: "c", x: sheet.x - 8, y: sheet.y + sheet.h - 6, angle: 34 },
        {
          key: "d",
          x: sheet.x + sheet.w - 16,
          y: sheet.y + sheet.h - 3,
          angle: -36,
        },
      ],
    };
  })();

  const COUNTRY: Array<Point> = [
    [476, 262],
    [494, 238],
    [528, 230],
    [556, 244],
    [588, 232],
    [624, 238],
    [658, 228],
    [690, 240],
    [704, 266],
    [694, 292],
    [708, 318],
    [686, 342],
    [648, 334],
    [622, 346],
    [586, 336],
    [556, 346],
    [524, 334],
    [496, 340],
    [478, 320],
    [468, 292],
  ];
  const country = smooth(COUNTRY);
  const LENS = { cx: 566, cy: 290, r: 44, zoom: 2.6 };
  const SEEDS: Array<[number, number, string]> = [
    [482, 300, RED],
    [516, 248, RED],
    [548, 296, BLUE],
    [572, 326, BLUE],
    [598, 252, GREEN],
    [632, 296, BLUE],
    [676, 250, BLUE],
    [688, 326, RED],
    [612, 338, RED],
    [536, 336, GREEN],
  ];
  const SHADES = [0.38, 0.62, 0.86];

  function nearest(x: number, y: number, wobble: number) {
    let best = { fill: RED, gap: 0, other: BLUE };
    let first = Infinity;
    let second = Infinity;
    for (const [sx, sy, fill] of SEEDS) {
      const distance = Math.hypot(x - sx, y - sy) + wobble;
      if (distance < first) {
        second = first;
        best = { fill, gap: 0, other: best.fill };
        first = distance;
      } else if (distance < second) {
        second = distance;
        if (fill !== best.fill) {
          best.other = fill;
        }
      }
    }
    best.gap = second - first;
    return best;
  }

  const mesh = (() => {
    const next = random(29);
    const step = 14;
    const x0 = 458;
    const y0 = 220;
    const columns = 19;
    const rows = 10;
    const grid: Array<Array<Point>> = [];
    for (let row = 0; row <= rows; row += 1) {
      const points: Array<Point> = [];
      for (let column = 0; column <= columns; column += 1) {
        points.push([
          x0 + column * step + (next() - 0.5) * 7,
          y0 + row * step + (next() - 0.5) * 7,
        ]);
      }
      grid.push(points);
    }
    const corner = (row: number, column: number) =>
      grid[row]?.[column] ?? ([0, 0] as Point);
    const lerp = (a: Point, b: Point, t: number): Point => [
      a[0] + (b[0] - a[0]) * t,
      a[1] + (b[1] - a[1]) * t,
    ];
    const shade = (gap: number) => SHADES[gap < 9 ? 0 : gap < 22 ? 1 : 2] ?? 1;
    const isLate = (x: number, y: number) =>
      Math.hypot(x - 672, y - 268) < 26 ||
      Math.hypot(x - 500, y - 326) < 18 ||
      Math.hypot(x - 582, y - 302) < 14;
    const cells: Array<{
      key: string;
      d: string;
      fill: string;
      other: string;
      opacity: number;
      isReported: boolean;
      quad: [Point, Point, Point, Point];
    }> = [];
    for (let row = 0; row < rows; row += 1) {
      for (let column = 0; column < columns; column += 1) {
        const quad: [Point, Point, Point, Point] = [
          corner(row, column),
          corner(row, column + 1),
          corner(row + 1, column + 1),
          corner(row + 1, column),
        ];
        const cx = (quad[0][0] + quad[2][0]) / 2;
        const cy = (quad[0][1] + quad[2][1]) / 2;
        const bloc = nearest(cx, cy, (next() - 0.5) * 10);
        cells.push({
          key: `${row}-${column}`,
          d: shape(quad),
          fill: bloc.fill,
          other: bloc.other,
          opacity: shade(bloc.gap),
          isReported: !isLate(cx, cy) && next() > 0.04,
          quad,
        });
      }
    }
    const fine: Array<{
      key: string;
      d: string;
      fill: string;
      opacity: number;
      isReported: boolean;
      wait: string | null;
    }> = [];
    const reach = LENS.r / LENS.zoom + step;
    let reporting = 0;
    for (const cell of cells) {
      const [a, b, c, d] = cell.quad;
      const cx = (a[0] + c[0]) / 2;
      const cy = (a[1] + c[1]) / 2;
      if (Math.hypot(cx - LENS.cx, cy - LENS.cy) > reach) {
        continue;
      }
      const split = 3;
      const point = (u: number, v: number) =>
        lerp(lerp(a, b, u), lerp(d, c, u), v);
      const isEdge = (value: number) => value === 0 || value === split;
      const nudges: Record<string, Point> = {};
      const nudge = (u: number, v: number): Point => {
        const key = `${u}-${v}`;
        const known = nudges[key];
        if (known != null) {
          return known;
        }
        const made = point(
          u / split + (isEdge(u) ? 0 : (next() - 0.5) * 0.14),
          v / split + (isEdge(v) ? 0 : (next() - 0.5) * 0.14),
        );
        nudges[key] = made;
        return made;
      };
      for (let v = 0; v < split; v += 1) {
        for (let u = 0; u < split; u += 1) {
          const fill = next() < 0.16 ? cell.other : cell.fill;
          const isReported = cell.isReported ? next() > 0.05 : next() > 0.6;
          const isLive = !isReported && reporting < 7 && next() < 0.75;
          if (isLive) {
            reporting += 1;
          }
          fine.push({
            key: `${cell.key}-${u}-${v}`,
            d: shape([
              nudge(u, v),
              nudge(u + 1, v),
              nudge(u + 1, v + 1),
              nudge(u, v + 1),
            ]),
            fill,
            opacity:
              SHADES[
                Math.max(
                  0,
                  Math.min(
                    2,
                    SHADES.indexOf(cell.opacity) +
                      Math.round((next() - 0.5) * 1.6),
                  ),
                )
              ] ?? cell.opacity,
            isReported,
            wait: isLive ? `${r(reporting * 1.25)}s` : null,
          });
        }
      }
    }
    return { cells, fine };
  })();

  const lamp = (() => {
    const clamp: Point = [453, 182];
    const head: Point = [LENS.cx, LENS.cy - LENS.r - 24];
    const reach = 102;
    const mx = (clamp[0] + head[0]) / 2;
    const my = (clamp[1] + head[1]) / 2;
    const gap = Math.hypot(head[0] - clamp[0], head[1] - clamp[1]);
    const ux = (head[0] - clamp[0]) / gap;
    const uy = (head[1] - clamp[1]) / gap;
    const rise = Math.sqrt(Math.max(0, reach * reach - (gap / 2) ** 2));
    const elbow: Point = [mx + uy * rise, my - ux * rise];
    function spring(from: Point, to: Point, offset: number) {
      const length = Math.hypot(to[0] - from[0], to[1] - from[1]);
      const ax = (to[0] - from[0]) / length;
      const ay = (to[1] - from[1]) / length;
      const points: Array<Point> = [];
      const start = 16;
      const span = length - 32;
      const coils = Math.round(span / 4.2);
      const samples = coils * 12;
      for (let index = 0; index <= samples; index += 1) {
        const phase = (index / samples) * coils * Math.PI * 2;
        const t = start + (index / samples) * span + Math.cos(phase) * 2.2;
        const across = offset + Math.sin(phase) * 2.6;
        points.push([
          from[0] + ax * t - ay * across,
          from[1] + ay * t + ax * across,
        ]);
      }
      return line(points);
    }
    const leds = Array.from({ length: 28 }, (_, index) => {
      const turn = (index / 28) * Math.PI * 2;
      return {
        key: index,
        cx: r(LENS.cx + Math.cos(turn) * (LENS.r + 3)),
        cy: r(LENS.cy + Math.sin(turn) * (LENS.r + 3)),
      };
    });
    const arc = (radius: number, from: number, to: number) => {
      const a = (from * Math.PI) / 180;
      const b = (to * Math.PI) / 180;
      return `M${at([LENS.cx + Math.cos(a) * radius, LENS.cy + Math.sin(a) * radius])}A${radius} ${radius} 0 0 1 ${at([LENS.cx + Math.cos(b) * radius, LENS.cy + Math.sin(b) * radius])}`;
    };
    const fork = LENS.r + 16;
    return {
      clamp,
      elbow,
      head,
      fork,
      joints: [
        clamp,
        elbow,
        head,
        [LENS.cx - fork, LENS.cy],
        [LENS.cx + fork, LENS.cy],
      ] satisfies Array<Point>,
      arms: [line([clamp, elbow]), line([elbow, head])],
      springs: [spring(clamp, elbow, -5), spring(elbow, head, -5)],
      yoke: arc(fork, 180, 360),
      stem: line([head, [LENS.cx, LENS.cy - fork]]),
      axles: [
        line([
          [LENS.cx - fork, LENS.cy],
          [LENS.cx - LENS.r - 9, LENS.cy],
        ]),
        line([
          [LENS.cx + fork, LENS.cy],
          [LENS.cx + LENS.r + 9, LENS.cy],
        ]),
      ],
      leds,
      glint: arc(LENS.r - 9, 200, 246),
    };
  })();

  const BOARD = { x: 812, y: 178, w: 336, h: 222, depth: 8 };
  const HEMI = { cx: 980, cy: 352, inner: 46, outer: 112, rows: 6, seat: 4.9 };
  const SHARES = [
    { fill: PURPLE, seats: 0.07, votes: 0.08 },
    { fill: RED, seats: 0.32, votes: 0.3 },
    { fill: GREEN, seats: 0.12, votes: 0.13 },
    { fill: BLUE, seats: 0.36, votes: 0.34 },
    { fill: GRAY, seats: 0.13, votes: 0.15 },
  ];

  const board = (() => {
    const frame = prism(BOARD.x, BOARD.y, BOARD.w, BOARD.h, BOARD.depth);
    const eyes: Array<Point> = [
      [BOARD.x + 60, BOARD.y],
      [BOARD.x + BOARD.w - 60, BOARD.y],
    ];
    const chains = eyes.map(([x, y], index) => {
      const top = 104;
      const links: Array<{ key: number; cy: number; isFlat: boolean }> = [];
      for (let link = 0, cy = top + 4; cy < y - 3; link += 1, cy += 6) {
        links.push({ key: link, cy, isFlat: link % 2 === 1 });
      }
      return { key: index, x, top, links };
    });
    const pitch = (HEMI.outer - HEMI.inner) / (HEMI.rows - 1);
    const spots: Array<{ angle: number; radius: number }> = [];
    for (let row = 0; row < HEMI.rows; row += 1) {
      const radius = HEMI.inner + row * pitch;
      const count = Math.round((Math.PI * radius) / pitch);
      for (let index = 0; index < count; index += 1) {
        spots.push({
          angle: Math.PI - (index / (count - 1)) * Math.PI,
          radius,
        });
      }
    }
    spots.sort((a, b) => b.angle - a.angle || a.radius - b.radius);
    const total = spots.length;
    const quotas = SHARES.map((share) => share.seats * total);
    const counts = quotas.map((quota) => Math.floor(quota));
    const order = quotas
      .map((quota, index) => ({ index, rest: quota - Math.floor(quota) }))
      .sort((a, b) => b.rest - a.rest);
    let left = total;
    for (const value of counts) {
      left -= value;
    }
    for (const { index } of order) {
      if (left === 0) {
        break;
      }
      counts[index] = (counts[index] ?? 0) + 1;
      left -= 1;
    }
    const next = random(7);
    const seats: Array<{
      key: number;
      cx: number;
      cy: number;
      fill: string;
      isPending: boolean;
      wait: string;
    }> = [];
    let party = 0;
    let used = 0;
    for (const [index, spot] of spots.entries()) {
      while (used >= (counts[party] ?? 0) && party < SHARES.length - 1) {
        party += 1;
        used = 0;
      }
      used += 1;
      seats.push({
        key: index,
        cx: r(HEMI.cx + Math.cos(spot.angle) * spot.radius),
        cy: r(HEMI.cy - Math.sin(spot.angle) * spot.radius),
        fill: SHARES[party]?.fill ?? GRAY,
        isPending: next() < 0.13,
        wait: `${r(0.35 + (index / total) * 1.5 + next() * 0.12)}s`,
      });
    }
    const bar = { x: BOARD.x + 44, y: 370, w: BOARD.w - 88, h: 10 };
    let cursor = bar.x;
    const segments = SHARES.map((share, index) => {
      const width = share.votes * bar.w;
      const segment = {
        key: index,
        x: r(cursor),
        w: r(width),
        fill: share.fill,
      };
      cursor += width;
      return segment;
    });
    return { frame, chains, seats, bar, segments };
  })();

  const clock = (() => {
    const cx = 980;
    const cy = BOARD.y;
    const ticks = Array.from({ length: 12 }, (_, index) => {
      const turn = (index / 12) * Math.PI * 2;
      const outer = 27;
      const inner = index % 3 === 0 ? 20 : 23.5;
      return {
        key: index,
        d: line([
          [cx + Math.sin(turn) * inner, cy - Math.cos(turn) * inner],
          [cx + Math.sin(turn) * outer, cy - Math.cos(turn) * outer],
        ]),
      };
    });
    const hand = (degrees: number, length: number) => {
      const turn = (degrees * Math.PI) / 180;
      return line([
        [cx - Math.sin(turn) * 4, cy + Math.cos(turn) * 4],
        [cx + Math.sin(turn) * length, cy - Math.cos(turn) * length],
      ]);
    };
    return {
      cx,
      cy,
      ticks,
      hour: hand((11 + 47 / 60) * 30, 13),
      minute: hand(47 * 6, 21),
      second: line([
        [cx, cy + 6],
        [cx, cy - 24],
      ]),
    };
  })();

  const tape = {
    d: "M1100 402C1101 420 1095 432 1097 443C1099 455 1141 458 1143 449C1145 440 1103 439 1101 448C1099 457 1144 463 1164 456",
    slot: { x: 1086, y: 398, w: 28 },
  };

  const cord =
    "M442 192C426 198 424 230 426 270S430 370 418 408S392 452 378 440S368 415 358 414.5";

  const MONOGRAM = "M9.5 7V25M13.75 7V25M18 7V25M22.25 7V25M5.5 21L26.5 11";
</script>

<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 {SCENE.width} {SCENE.height}"
  width={SCENE.width}
  height={SCENE.height}
  aria-hidden="true"
>
  <defs>
    <clipPath id={ids.country}>
      <path d={country} />
    </clipPath>
    <clipPath id={ids.lens}>
      <circle cx={LENS.cx} cy={LENS.cy} r={LENS.r} />
    </clipPath>
    <pattern
      id={ids.hatch}
      width="4"
      height="4"
      patternUnits="userSpaceOnUse"
      patternTransform="rotate(45)"
    >
      <rect class="s-paper" width="4" height="4" fill={PAPER} />
      <line
        class="s-line"
        x1="0"
        y1="0"
        x2="0"
        y2="4"
        stroke={INK}
        stroke-width="1.1"
        stroke-opacity="0.4"
      />
    </pattern>
    <radialGradient id={ids.glow}>
      <stop offset="0.55" stop-color={MARKER} stop-opacity="0.55" />
      <stop offset="1" stop-color={MARKER} stop-opacity="0" />
    </radialGradient>
  </defs>

  <g
    class="s-line"
    stroke={INK}
    stroke-width="2.25"
    stroke-linejoin="round"
    stroke-linecap="round"
  >
    <line
      class="thin"
      x1="0"
      y1={WALL}
      x2={SCENE.width}
      y2={WALL}
      stroke-width="1.5"
    />

    <g class="bunting">
      {#each bunting as swag (swag.key)}
        {#each swag.flags as flag (flag.key)}
          <g transform={flag.transform}>
            <g class="flag" style:--d={flag.wait}>
              <path
                class={flag.isMarker ? "s-marker" : "s-paper"}
                fill={flag.isMarker ? MARKER : PAPER}
                d={flag.d}
              />
              <path class="thin" d={flag.hem} stroke-width="1" fill="none" />
            </g>
          </g>
        {/each}
        <path d={swag.d} fill="none" stroke-width="1.75" />
      {/each}
      {#each rosette.tails as tail (tail.key)}
        <path d={tail.d} fill={tail.fill} stroke-width="1.75" />
      {/each}
      <path
        class="s-marker"
        d={rosette.pleats}
        fill={MARKER}
        stroke-width="1.75"
      />
      <circle
        class="s-paper"
        cx={rosette.cx}
        cy={rosette.cy}
        r="7.5"
        fill={PAPER}
        stroke-width="1.75"
      />
      <circle
        class="s-ink"
        cx={rosette.cx}
        cy={rosette.cy}
        r="2.5"
        fill={INK}
        stroke="none"
      />
      {#each [NAILS[0], NAILS[2]] as nail, index (index)}
        <circle
          class="s-ink"
          cx={nail?.[0]}
          cy={nail?.[1]}
          r="3"
          fill={INK}
          stroke="none"
        />
      {/each}
    </g>

    <g class="archive">
      <path class="s-tint" d={cabinet.body.side} fill={TINT} />
      <path class="s-soft" d={cabinet.body.top} fill={SOFT} />
      <path class="s-paper" d={cabinet.body.front} fill={PAPER} />
      <rect
        class="s-ink"
        x={cabinet.x + 10}
        y={cabinet.y + cabinet.h}
        width="16"
        height="10"
        fill={INK}
        stroke="none"
      />
      <rect
        class="s-ink"
        x={cabinet.x + cabinet.w - 26}
        y={cabinet.y + cabinet.h}
        width="16"
        height="10"
        fill={INK}
        stroke="none"
      />
      <line
        class="thin"
        x1={cabinet.x}
        y1={cabinet.y + cabinet.h - 12}
        x2={cabinet.x + cabinet.w}
        y2={cabinet.y + cabinet.h - 12}
        stroke-width="1.5"
      />
      {#each cabinet.drawers as slot (slot.key)}
        {#if slot.isOpen}
          <path class="s-ink" d={drawer.cavity} fill={INK} stroke="none" />
        {:else}
          <rect
            class="s-soft"
            x={slot.x}
            y={slot.y}
            width={slot.w}
            height={slot.h}
            rx="2"
            fill={SOFT}
            stroke-width="1.5"
          />
          <rect
            class="s-paper"
            x={slot.x + slot.w / 2 - 12}
            y={slot.y + 8}
            width="24"
            height="11"
            rx="1"
            fill={PAPER}
            stroke-width="1.25"
          />
          <line
            class="thin"
            x1={slot.x + slot.w / 2 - 6}
            y1={slot.y + 13.5}
            x2={slot.x + slot.w / 2 + 6}
            y2={slot.y + 13.5}
            stroke-width="1.25"
          />
          <circle
            class="s-ink"
            cx={slot.x + slot.w / 2}
            cy={slot.y + slot.h - 11}
            r="3"
            fill={INK}
            stroke="none"
          />
        {/if}
      {/each}
      <path class="s-tint" d={drawer.side} fill={TINT} stroke-width="1.5" />
      <path class="s-ink" d={drawer.top} fill={INK} stroke-width="1.5" />
      {#each drawer.behind as card (card.key)}
        <path class="s-paper" d={card.d} fill={PAPER} stroke-width="1.25" />
      {/each}
      <g class="card">
        <rect
          class="s-paper"
          x={drawer.card.x}
          y={drawer.card.y}
          width={drawer.card.w}
          height={drawer.card.h}
          rx="1"
          fill={PAPER}
          stroke-width="1.5"
        />
        <rect
          class="s-marker"
          x={drawer.card.x + 3}
          y={drawer.card.y - 6}
          width="11"
          height="7"
          rx="1"
          fill={MARKER}
          stroke-width="1.25"
        />
        <path
          class="thin"
          d="M{drawer.card.x + 5} {drawer.card.y + 8}h{drawer.card.w -
            10}M{drawer.card.x + 5} {drawer.card.y + 14}h{drawer.card.w - 16}"
          stroke-width="1.25"
        />
      </g>
      {#each drawer.ahead as card (card.key)}
        <path class="s-paper" d={card.d} fill={PAPER} stroke-width="1.25" />
      {/each}
      <rect
        class="s-soft"
        x={drawer.front.x}
        y={drawer.front.y}
        width={drawer.front.w}
        height={drawer.front.h}
        rx="2"
        fill={SOFT}
        stroke-width="1.5"
      />
      <rect
        class="s-paper"
        x={drawer.front.x + drawer.front.w / 2 - 12}
        y={drawer.front.y + 8}
        width="24"
        height="11"
        rx="1"
        fill={PAPER}
        stroke-width="1.25"
      />
      <line
        class="thin"
        x1={drawer.front.x + drawer.front.w / 2 - 6}
        y1={drawer.front.y + 13.5}
        x2={drawer.front.x + drawer.front.w / 2 + 6}
        y2={drawer.front.y + 13.5}
        stroke-width="1.25"
      />
      <circle
        class="s-ink"
        cx={drawer.front.x + drawer.front.w / 2}
        cy={drawer.front.y + drawer.front.h - 11}
        r="3"
        fill={INK}
        stroke="none"
      />

      {#each books.standing as book (book.key)}
        <rect
          class={book.fill === PAPER
            ? "s-paper"
            : book.fill === SOFT
              ? "s-soft"
              : undefined}
          x={book.x}
          y={book.y}
          width={book.w}
          height={book.h}
          rx="1.5"
          fill={book.fill}
        />
        <path class="thin" d={book.bands} stroke-width="1.25" fill="none" />
        <rect
          class="s-paper"
          x={book.label.x}
          y={book.label.y}
          width="6"
          height="12"
          rx="0.5"
          fill={PAPER}
          stroke-width="1"
        />
      {/each}
      <g transform="rotate({books.leaning.lean} {at(books.leaning.pivot)})">
        <rect
          fill={PURPLE}
          x={books.leaning.pivot[0] - books.leaning.w}
          y={books.leaning.pivot[1] - books.leaning.h}
          width={books.leaning.w}
          height={books.leaning.h}
          rx="1.5"
        />
        <path
          class="thin"
          d="M{books.leaning.pivot[0] - books.leaning.w} {books.leaning
            .pivot[1] -
            books.leaning.h +
            9}h{books.leaning.w}M{books.leaning.pivot[0] -
            books.leaning.w} {books.leaning.pivot[1] - 10}h{books.leaning.w}"
          stroke-width="1.25"
        />
      </g>

      <path class="s-tint" d={ballotBox.body.side} fill={TINT} />
      <path class="s-paper" d={ballotBox.body.front} fill={PAPER} />
      <g class="ballot">
        <rect
          class="s-paper"
          x={ballotBox.ballot.x}
          y={ballotBox.ballot.y}
          width="24"
          height="34"
          rx="1"
          fill={PAPER}
          stroke-width="1.5"
          transform="rotate(-6 {ballotBox.ballot.x + 12} {ballotBox.ballot.y +
            34})"
        />
        <g
          transform="rotate(-6 {ballotBox.ballot.x + 12} {ballotBox.ballot.y +
            34})"
        >
          <rect
            x={ballotBox.ballot.x + 5}
            y={ballotBox.ballot.y + 6}
            width="7"
            height="7"
            fill="none"
            stroke-width="1.25"
          />
          <path
            class="s-marker-line"
            d="M{ballotBox.ballot.x + 4} {ballotBox.ballot.y + 9}l3.5 4l7 -10"
            fill="none"
            stroke={MARKER}
            stroke-width="2.5"
          />
          <line
            class="thin"
            x1={ballotBox.ballot.x + 5}
            y1={ballotBox.ballot.y + 20}
            x2={ballotBox.ballot.x + 19}
            y2={ballotBox.ballot.y + 20}
            stroke-width="1.25"
          />
        </g>
      </g>
      <path class="s-soft" d={ballotBox.lid.top} fill={SOFT} />
      <path class="s-tint" d={ballotBox.lid.side} fill={TINT} />
      <path class="s-paper" d={ballotBox.lid.front} fill={PAPER} />
      <path class="s-ink" d={ballotBox.slot} fill={INK} stroke-width="1.25" />
      <rect
        class="s-marker"
        x={ballotBox.label.x}
        y={ballotBox.label.y}
        width="32"
        height="20"
        rx="1.5"
        fill={MARKER}
        stroke-width="1.5"
      />
      <path
        class="thin"
        d="M{ballotBox.label.x + 7} {ballotBox.label.y + 7.5}h18M{ballotBox
          .label.x + 7} {ballotBox.label.y + 12.5}h11"
        stroke-width="1.5"
        fill="none"
      />

      <path
        class="s-paper"
        d="M340 419.5l9 -5.8v13l-9 5.8z"
        fill={PAPER}
        stroke-width="1.5"
      />
    </g>

    <path class="cord" d={cord} fill="none" stroke-width="2.5" />
    <path d="M345 412.5h-4M345 416.5h-4" stroke-width="1.5" />
    <rect
      class="s-ink"
      x="345"
      y="410"
      width="13"
      height="9"
      rx="2"
      fill={INK}
      stroke="none"
    />

    <g class="desk">
      {#each table.backLegs as d, index (index)}
        <path class="s-tint" {d} fill={TINT} stroke-width="1.75" />
      {/each}
      {#each table.legs as d, index (index)}
        <path class="s-paper" {d} fill={PAPER} />
      {/each}
      <path class="s-paper" d={table.rail} fill={PAPER} stroke-width="1.75" />
      <path class="s-tint" d={table.board.side} fill={TINT} />
      <path class="s-soft" d={table.board.top} fill={SOFT} />
      <path class="s-tint" d={table.board.front} fill={TINT} />
      <rect
        class="s-paper"
        x={table.sheet.x}
        y={table.sheet.y}
        width={table.sheet.w}
        height={table.sheet.h}
        fill={PAPER}
        stroke-width="1.5"
      />

      <g clip-path="url(#{ids.country})">
        {#each mesh.cells as cell (cell.key)}
          {#if cell.isReported}
            <path
              class="s-seam"
              d={cell.d}
              fill={cell.fill}
              fill-opacity={cell.opacity}
              stroke={PAPER}
              stroke-width="0.9"
            />
          {:else}
            <path
              class="s-seam"
              d={cell.d}
              fill="url(#{ids.hatch})"
              stroke={PAPER}
              stroke-width="0.9"
            />
          {/if}
        {/each}
      </g>
      <path d={country} fill="none" stroke-width="1.5" />

      <path
        class="thin"
        d="M{table.sheet.x + 12} {table.sheet.y + 14}h46M{table.sheet.x +
          12} {table.sheet.y + 21}h28"
        stroke-width="1.5"
      />
      <g
        transform="translate({table.sheet.x + table.sheet.w - 18} {table.sheet
          .y + 22})"
      >
        <path class="s-ink" d="M0 -11L4.5 5L0 2Z" fill={INK} stroke-width="1" />
        <path
          class="s-paper"
          d="M0 -11L-4.5 5L0 2Z"
          fill={PAPER}
          stroke-width="1"
        />
      </g>
      <g
        transform="translate({table.sheet.x + 14} {table.sheet.y +
          table.sheet.h -
          12})"
      >
        <rect
          class="s-ink"
          x="0"
          y="0"
          width="12"
          height="4"
          fill={INK}
          stroke-width="1"
        />
        <rect
          class="s-paper"
          x="12"
          y="0"
          width="12"
          height="4"
          fill={PAPER}
          stroke-width="1"
        />
        <rect
          class="s-ink"
          x="24"
          y="0"
          width="12"
          height="4"
          fill={INK}
          stroke-width="1"
        />
      </g>

      {#each table.corners as corner (corner.key)}
        <rect
          class="s-marker tape"
          x={corner.x}
          y={corner.y}
          width="24"
          height="9"
          fill={MARKER}
          fill-opacity="0.85"
          stroke="none"
          transform="rotate({corner.angle} {corner.x + 12} {corner.y + 4.5})"
        />
      {/each}

      <path class="s-soft" d={table.ledge.top} fill={SOFT} />
      <path class="s-tint" d={table.ledge.side} fill={TINT} />
      <path class="s-paper" d={table.ledge.front} fill={PAPER} />
      <g transform="translate({table.pencil.x} {table.pencil.y})">
        <path
          class="s-marker"
          d="M0 -3h70v6h-70z"
          fill={MARKER}
          stroke-width="1.5"
        />
        <path
          class="s-paper"
          d="M70 -3l12 3l-12 3z"
          fill={PAPER}
          stroke-width="1.5"
        />
        <path
          class="s-ink"
          d="M78.5 -1l3.5 1l-3.5 1z"
          fill={INK}
          stroke="none"
        />
        <path d="M-7 -3h7v6h-7z" fill={RED} stroke-width="1.5" />
      </g>
    </g>

    <g class="lamp">
      <circle
        class="glow"
        cx={LENS.cx}
        cy={LENS.cy}
        r={LENS.r * 1.9}
        fill="url(#{ids.glow})"
        stroke="none"
      />
      <g clip-path="url(#{ids.lens})">
        <rect
          class="s-paper"
          x={LENS.cx - LENS.r}
          y={LENS.cy - LENS.r}
          width={LENS.r * 2}
          height={LENS.r * 2}
          fill={PAPER}
          stroke="none"
        />
        <g
          transform="translate({LENS.cx} {LENS.cy}) scale({LENS.zoom}) translate({-LENS.cx} {-LENS.cy})"
        >
          <g clip-path="url(#{ids.country})">
            {#each mesh.fine as cell (cell.key)}
              {#if cell.isReported}
                <path
                  class="s-seam"
                  d={cell.d}
                  fill={cell.fill}
                  fill-opacity={cell.opacity}
                  stroke={PAPER}
                  stroke-width="0.4"
                />
              {:else}
                <path
                  class="s-seam"
                  d={cell.d}
                  fill="url(#{ids.hatch})"
                  stroke={PAPER}
                  stroke-width="0.4"
                />
                {#if cell.wait != null}
                  <path
                    class="report"
                    style:--d={cell.wait}
                    d={cell.d}
                    fill={cell.fill}
                    fill-opacity={cell.opacity}
                    stroke="none"
                    opacity="0"
                  />
                {/if}
              {/if}
            {/each}
            {#each mesh.cells as cell (cell.key)}
              <path
                class="s-seam"
                d={cell.d}
                fill="none"
                stroke={PAPER}
                stroke-width="0.9"
              />
            {/each}
          </g>
          <path d={country} fill="none" stroke-width="0.7" />
        </g>
        <path
          class="s-paper-line"
          d={lamp.glint}
          fill="none"
          stroke={PAPER}
          stroke-width="3"
          stroke-opacity="0.85"
        />
      </g>

      <rect
        class="s-paper"
        x="440"
        y="186"
        width="26"
        height="12"
        rx="2"
        fill={PAPER}
        stroke-width="1.75"
      />
      <line x1="453" y1="182" x2="453" y2="186" stroke-width="5" />

      {#each lamp.arms as d, index (index)}
        <path {d} fill="none" stroke-width="5" />
      {/each}
      {#each lamp.springs as d, index (index)}
        <path class="thin" {d} fill="none" stroke-width="1.25" />
      {/each}
      <path d={lamp.yoke} fill="none" stroke-width="4" />
      <path d={lamp.stem} fill="none" stroke-width="4" />
      {#each lamp.axles as d, index (index)}
        <path {d} fill="none" stroke-width="3" />
      {/each}
      <circle
        cx={LENS.cx}
        cy={LENS.cy}
        r={LENS.r + 4}
        fill="none"
        stroke-width="6.5"
      />
      <circle
        cx={LENS.cx}
        cy={LENS.cy}
        r={LENS.r + 8.5}
        fill="none"
        stroke-width="1.5"
      />
      <circle
        cx={LENS.cx}
        cy={LENS.cy}
        r={LENS.r}
        fill="none"
        stroke-width="1.5"
      />
      <g class="leds">
        {#each lamp.leds as led (led.key)}
          <circle
            class="s-marker led"
            style:--d="{r((-led.key / lamp.leds.length) * 2.8)}s"
            cx={led.cx}
            cy={led.cy}
            r="1.4"
            fill={MARKER}
            stroke="none"
          />
        {/each}
      </g>
      {#each lamp.joints as joint, index (index)}
        <circle
          class="s-paper"
          cx={r(joint[0])}
          cy={r(joint[1])}
          r="6.5"
          fill={PAPER}
          stroke-width="2"
        />
        <circle
          class="s-ink"
          cx={r(joint[0])}
          cy={r(joint[1])}
          r="2"
          fill={INK}
          stroke="none"
        />
      {/each}
    </g>

    <g class="returns">
      {#each board.chains as chain (chain.key)}
        <circle
          class="s-ink"
          cx={chain.x}
          cy={chain.top}
          r="3"
          fill={INK}
          stroke="none"
        />
        {#each chain.links as link (link.key)}
          {#if link.isFlat}
            <line
              x1={chain.x}
              y1={link.cy - 3.5}
              x2={chain.x}
              y2={link.cy + 3.5}
              stroke-width="1.5"
            />
          {:else}
            <ellipse
              cx={chain.x}
              cy={link.cy}
              rx="2.3"
              ry="3.8"
              fill="none"
              stroke-width="1.4"
            />
          {/if}
        {/each}
      {/each}

      <path class="s-tint" d={board.frame.side} fill={TINT} />
      <path class="s-soft" d={board.frame.top} fill={SOFT} />
      <path class="s-paper" d={board.frame.front} fill={PAPER} />
      <rect
        x={BOARD.x + 8}
        y={BOARD.y + 8}
        width={BOARD.w - 16}
        height={BOARD.h - 16}
        rx="1.5"
        fill="none"
        stroke-width="1.25"
      />

      <g class="live">
        <circle
          class="pulse"
          cx={BOARD.x + 28}
          cy={BOARD.y + 26}
          r="5"
          fill={RED}
          stroke="none"
          opacity="0"
        />
        <circle
          cx={BOARD.x + 28}
          cy={BOARD.y + 26}
          r="4.5"
          fill={RED}
          stroke="none"
        />
      </g>
      <rect
        class="s-soft"
        x={BOARD.x + 42}
        y={BOARD.y + 23}
        width="84"
        height="6"
        rx="1"
        fill={SOFT}
        stroke-width="1.25"
      />
      <rect
        class="s-ink counted"
        x={BOARD.x + 42}
        y={BOARD.y + 23}
        width="72"
        height="6"
        rx="1"
        fill={INK}
        stroke="none"
      />
      <g
        transform="translate({BOARD.x + BOARD.w - 46} {BOARD.y +
          14}) scale(0.7)"
      >
        <rect
          class="s-marker"
          width="32"
          height="32"
          rx="3"
          fill={MARKER}
          stroke="none"
        />
        <path
          d={MONOGRAM}
          fill="none"
          stroke-width="2.6"
          stroke-linecap="square"
        />
      </g>

      {#each board.seats as seat (seat.key)}
        {#if seat.isPending}
          <circle
            class="s-paper pending"
            cx={seat.cx}
            cy={seat.cy}
            r={HEMI.seat - 0.6}
            fill={PAPER}
            stroke-width="1.1"
          />
        {:else}
          <circle
            class="seat"
            style:--d={seat.wait}
            cx={seat.cx}
            cy={seat.cy}
            r={HEMI.seat}
            fill={seat.fill}
            stroke="none"
          />
        {/if}
      {/each}

      {#each board.segments as segment (segment.key)}
        <rect
          class="share"
          x={segment.x}
          y={board.bar.y}
          width={segment.w}
          height={board.bar.h}
          fill={segment.fill}
          stroke="none"
        />
      {/each}
      <rect
        x={board.bar.x}
        y={board.bar.y}
        width={board.bar.w}
        height={board.bar.h}
        fill="none"
        stroke-width="1.25"
      />
      <line
        x1={board.bar.x + board.bar.w / 2}
        y1={board.bar.y - 4}
        x2={board.bar.x + board.bar.w / 2}
        y2={board.bar.y + board.bar.h + 4}
        stroke-width="2"
      />

      <circle
        class="s-paper"
        cx={clock.cx}
        cy={clock.cy}
        r="36"
        fill={PAPER}
        stroke-width="2.5"
      />
      <circle
        cx={clock.cx}
        cy={clock.cy}
        r="30"
        fill="none"
        stroke-width="1.25"
      />
      {#each clock.ticks as tick (tick.key)}
        <path d={tick.d} stroke-width={tick.key % 3 === 0 ? 2 : 1.25} />
      {/each}
      <path d={clock.hour} stroke-width="3.5" />
      <path d={clock.minute} stroke-width="2.25" />
      <g class="second">
        <path d={clock.second} stroke={RED} stroke-width="1.25" />
      </g>
      <circle
        class="s-ink"
        cx={clock.cx}
        cy={clock.cy}
        r="2.6"
        fill={INK}
        stroke="none"
      />

      <rect
        class="s-ink"
        x={tape.slot.x}
        y={tape.slot.y}
        width={tape.slot.w}
        height="4"
        rx="1"
        fill={INK}
        stroke="none"
      />
      <path d={tape.d} fill="none" stroke-width="11" />
      <path
        class="s-paper-line"
        d={tape.d}
        fill="none"
        stroke={PAPER}
        stroke-width="7.5"
      />
      <path
        class="tally"
        d={tape.d}
        fill="none"
        stroke-width="4"
        stroke-linecap="butt"
        stroke-dasharray="1.2 2.2 1.2 2.2 1.2 2.2 1.2 2.2 1.2 16"
      />
    </g>
  </g>
</svg>

<style>
  svg {
    display: block;
    inline-size: 100%;
    block-size: auto;
    overflow: visible;
  }
  .s-line {
    stroke: var(--foreground);
  }
  .s-paper {
    fill: var(--background);
  }
  .s-soft {
    fill: var(--muted);
  }
  .s-tint {
    fill: var(--accent);
  }
  .s-ink {
    fill: var(--foreground);
  }
  .s-marker {
    fill: var(--marker);
  }
  .s-marker-line {
    stroke: var(--marker);
  }
  .s-paper-line {
    stroke: var(--background);
  }
  .s-seam {
    stroke: var(--background);
  }
  stop {
    stop-color: var(--marker);
  }

  @media (prefers-reduced-motion: no-preference) {
    .flag,
    .seat,
    .pulse {
      transform-box: fill-box;
    }
    .flag {
      transform-origin: 50% 0;
      animation: sway 4.6s ease-in-out infinite alternate;
      animation-delay: var(--d);
    }
    .seat {
      transform-origin: center;
      animation: seat 0.5s cubic-bezier(0.2, 0.8, 0.3, 1.2) both;
      animation-delay: var(--d);
    }
    .pending {
      animation: await 2.8s ease-in-out infinite;
    }
    .pulse {
      transform-origin: center;
      animation: pulse 2s ease-out infinite;
    }
    .report {
      animation: report 9s ease-in-out infinite;
      animation-delay: var(--d);
    }
    .second {
      transform-box: view-box;
      transform-origin: 980px 178px;
      animation: tick 60s steps(60) infinite;
    }
    .tally {
      animation: feed 4s linear infinite;
    }
    .led {
      animation: scan 2.8s linear infinite;
      animation-delay: var(--d);
    }
    .glow {
      animation: breathe 5s ease-in-out infinite alternate;
    }
  }

  @keyframes sway {
    from {
      transform: rotate(-2.5deg);
    }
    to {
      transform: rotate(2.5deg);
    }
  }
  @keyframes seat {
    from {
      opacity: 0;
      transform: scale(0.3);
    }
  }
  @keyframes await {
    50% {
      opacity: 0.45;
    }
  }
  @keyframes pulse {
    from {
      opacity: 0.5;
      transform: scale(1);
    }
    to {
      opacity: 0;
      transform: scale(2.8);
    }
  }
  @keyframes report {
    0%,
    18% {
      opacity: 0;
    }
    26%,
    86% {
      opacity: 1;
    }
    94%,
    100% {
      opacity: 0;
    }
  }
  @keyframes tick {
    to {
      transform: rotate(360deg);
    }
  }
  @keyframes feed {
    to {
      stroke-dashoffset: -30.8;
    }
  }
  @keyframes scan {
    0% {
      opacity: 1;
    }
    35%,
    100% {
      opacity: 0.35;
    }
  }
  @keyframes breathe {
    from {
      opacity: 0.65;
    }
    to {
      opacity: 1;
    }
  }
</style>
