import type { LiveElection, LiveOption, LiveRace } from "@ea/analytics/live";
import { error } from "@sveltejs/kit";
import type { Entry } from "#lib/live/ballot.js";
import type { Band } from "#lib/live/format.js";
import type { ChamberView, Control, Family, Seat } from "#lib/live/nation.js";
import type { Summary } from "#lib/live/summary.js";
import type { Node, Status, Style } from "#lib/server/og/kit.js";
import { count, percent } from "#lib/format.js";
import { entries } from "#lib/live/ballot.js";
import { swing } from "#lib/live/flips.js";
import {
  apart,
  dated,
  lead,
  places,
  stamp,
  surname,
} from "#lib/live/format.js";
import {
  allied,
  blocName,
  breakdown,
  caucusNote,
  chamber,
  isSettled,
  lane,
  seat,
  seatsOf,
  sides,
  STATES,
} from "#lib/live/nation.js";
import { standing } from "#lib/live/standing.js";
import {
  bandOf,
  closing,
  describe,
  isUncounted,
  summarize,
} from "#lib/live/summary.js";
import { m } from "#lib/paraglide/messages.js";
import { getLocale } from "#lib/paraglide/runtime.js";
import { side } from "#lib/party.js";
import { remember } from "#lib/server/cache.js";
import { liveBallot } from "#lib/server/live-ballot.js";
import { shapes } from "#lib/server/live-board.js";
import { livePage, night } from "#lib/server/live-page.js";
import {
  blend,
  FILL,
  h,
  hatch,
  header,
  INK,
  inkOn,
  INNER,
  isHex,
  line,
  MARKER,
  memo,
  mix,
  MUTED,
  NEUTRALS,
  OTHER,
  PAPER,
  picture,
  render,
  respond,
  RULE,
  SERIF,
} from "#lib/server/og/kit.js";
import type { RequestHandler } from "./$types";

const YES = "#2e7d4f";
const NO = "#c2410c";
const WAITING = mix(MUTED, 0.2);
const LATER = mix(MUTED, 0.05);
const ALLY = mix(MUTED, 0.14);
const SHARES = { solid: 0.82, likely: 0.62, lean: 0.44, tossup: 0.28 };

const rendered = memo<{ png: Uint8Array; status: Status }>(240);

function hue(option: LiveOption | null | undefined, index = 0) {
  const color = option?.party?.color ?? option?.color;
  if (isHex(color)) {
    return color;
  }
  const sided =
    option?.party == null
      ? side(`answer:${(option?.label ?? "").toLowerCase()}`)
      : null;
  if (sided === "var(--yes)") {
    return YES;
  }
  if (sided === "var(--no)") {
    return NO;
  }
  return NEUTRALS[index % NEUTRALS.length] ?? MUTED;
}

function bandFill(band: Band, options: Array<LiveOption>) {
  if (isHex(band.fill)) {
    return band.fill;
  }
  const only = band.ids.length === 1 ? band.ids[0] : null;
  const index = options.findIndex((option) => option.id === only);
  const color = index === -1 ? null : hue(options[index], index);
  return color == null || NEUTRALS.includes(color) ? MARKER : color;
}

function familyColor(family: Family, control: Control) {
  if (isHex(family.color)) {
    return family.color;
  }
  const raw = control.parties[family.id]?.color;
  if (isHex(raw)) {
    return raw;
  }
  return /republican/iu.test(family.name) ? "#c01c28" : "#1a5fb4";
}

function heading(title: string, size: number, width: number) {
  return h(
    {
      display: "flex",
      width,
      fontWeight: 800,
      fontSize: size,
      lineHeight: 1.02,
      letterSpacing: "-0.025em",
    },
    title,
  );
}

function sizeFor(title: string, width: number) {
  const fits = (width / 0.46) * 1.9;
  return Math.max(
    34,
    Math.min(60, Math.floor(fits / Math.max(1, title.length))),
  );
}

function headline(text: string, width: number) {
  return h(
    {
      display: "flex",
      width,
      marginTop: 12,
      fontFamily: SERIF,
      fontSize: 24,
      lineHeight: 1.3,
      color: MUTED,
    },
    text,
  );
}

function meter(share: number, color = INK, width: number | null = null) {
  return h(
    {
      display: "flex",
      ...(width == null ? { flexGrow: 1 } : { width }),
      height: 8,
      borderRadius: 999,
      backgroundColor: FILL,
      overflow: "hidden",
    },
    [
      h({
        width: `${Math.max(0, Math.min(1, share)) * 100}%`,
        height: "100%",
        borderRadius: 999,
        backgroundColor: color,
      }),
    ],
  );
}

function chip(text: string, style: Style = {}) {
  return h(
    {
      display: "flex",
      alignItems: "center",
      gap: 7,
      padding: "2px 10px",
      borderRadius: 999,
      fontSize: 16,
      fontWeight: 600,
      whiteSpace: "nowrap",
      ...style,
    },
    text,
  );
}

function badge(band: Band, isMeasure: boolean, ink: string) {
  const text = band.isUnopposed
    ? m.night_state_unopposed()
    : band.isProjected
      ? isMeasure
        ? m.night_band_projected_answer()
        : m.night_band_projected()
      : isMeasure
        ? m.night_band_certified_answer()
        : band.ids.length > 1
          ? m.night_band_certified_seats()
          : m.night_band_certified();
  const isOutlined = band.isProjected || band.isUnopposed;
  const color = isOutlined ? ink : inkOn(ink);
  return h(
    {
      display: "flex",
      alignItems: "center",
      gap: 7,
      padding: band.isUnopposed ? "2px 12px" : "2px 12px 2px 6px",
      borderRadius: 999,
      fontSize: 16,
      fontWeight: 600,
      whiteSpace: "nowrap",
      color,
      backgroundColor: isOutlined ? "transparent" : ink,
      border: `1.5px ${band.isProjected ? "dashed" : "solid"} ${ink}`,
    },
    [...(band.isUnopposed ? [] : [check(color, 18, band.isProjected)]), text],
  );
}

type Held = { short: string; color: string } | null;

function seatChip(held: Held, isOnFill: boolean) {
  if (held == null) {
    return null;
  }
  const color = isHex(held.color) ? held.color : MUTED;
  return chip(m.night_state_held_seat({ party: held.short }), {
    fontSize: 15,
    fontWeight: 400,
    color: isOnFill ? "inherit" : blend(color, INK, 0.45),
    backgroundColor: isOnFill ? "transparent" : mix(color, 0.1),
    border: `1.5px solid ${isOnFill ? "currentColor" : mix(color, 0.5)}`,
  });
}

function arrow(color: string) {
  return picture(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M2.5 8h11M9 3.5 13.5 8 9 12.5" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    14,
    14,
  );
}

function check(color: string, size: number, isDashed: boolean) {
  return picture(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="none" stroke="${color}" stroke-width="2"${isDashed ? ' stroke-dasharray="3.2 2.4"' : ""}/><path d="m8 12.5 2.8 2.8L16.5 9.5" fill="none" stroke="${color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
    size,
    size,
  );
}

function flipChip(held: Held, to: Held, flip: "flipped" | "leading") {
  if (held == null || to == null) {
    return null;
  }
  const color = isHex(to.color) ? to.color : MUTED;
  const look = hatch(color, flip === "flipped");
  return h(
    {
      display: "flex",
      alignItems: "center",
      gap: 7,
      padding: "2px 8px",
      fontSize: 15,
      fontWeight: 600,
      color: INK,
      backgroundColor: FILL,
      borderRadius: 3,
    },
    [
      h({
        width: 13,
        height: 13,
        borderRadius: 2,
        backgroundColor: look.fill,
        backgroundImage:
          flip === "flipped"
            ? `repeating-linear-gradient(135deg, ${look.stripe} 0px, ${look.stripe} 1.5px, transparent 1.5px, transparent 4px)`
            : "none",
        border: flip === "leading" ? `1.5px dashed ${color}` : "none",
      }),
      h(
        {
          display: "flex",
          color: blend(isHex(held.color) ? held.color : MUTED, INK, 0.8),
        },
        held.short,
      ),
      arrow(MUTED),
      h({ display: "flex", color: blend(color, INK, 0.8) }, to.short),
      h(
        { display: "flex", fontWeight: 400, color: MUTED },
        flip === "flipped" ? m.map_flipped() : m.night_flip_status_leading(),
      ),
    ],
  );
}

type Row = {
  option: LiveOption;
  index: number;
  votes: number;
  share: number;
  isAhead: boolean;
  isCalled: boolean;
};

function results(
  race: LiveRace,
  summary: Summary,
  band: Band | null,
  limit: number,
) {
  const now = standing(race, { at: null, isFinal: true });
  const seats = race.seats ?? 1;
  const isWaiting = now.total === 0;
  const order = isWaiting
    ? race.options.flatMap((option, index) => (option.isWriteIn ? [] : [index]))
    : now.order.filter(
        (index) =>
          race.options[index]?.isWriteIn !== true ||
          (now.totals[index] ?? 0) > 0,
      );
  const rows: Array<Row> = [];
  for (const [rank, index] of order.entries()) {
    const option = race.options[index];
    if (option == null) {
      continue;
    }
    const votes = now.totals[index] ?? 0;
    const isCalled = band?.ids.includes(option.id) === true;
    rows.push({
      option,
      index,
      votes,
      share: now.total > 0 ? votes / now.total : 0,
      isCalled,
      isAhead: !isWaiting && (band == null ? rank < seats : isCalled),
    });
  }
  const shareOf = (rank: number) => rows[rank]?.share ?? 0;
  const top = Math.max(0, seats - 1);
  const digits = places([shareOf(top) - shareOf(top + 1)]);
  return {
    now,
    rows,
    shown: rows.slice(0, limit),
    hidden: Math.max(0, rows.length - limit),
    digits,
    isWaiting,
    seats,
    counted: summary.counted,
  };
}

type Results = ReturnType<typeof results>;

function list(found: Results, width: number, isPartisan: boolean) {
  const scale = Math.max(0.01, ...found.rows.map((row) => row.share));
  const bar = width < 900 ? 120 : 260;
  const rows: Array<Node> = [];
  for (const [rank, row] of found.shown.entries()) {
    if (found.seats > 1 && rank === found.seats && !found.isWaiting) {
      rows.push(
        h({ display: "flex", alignItems: "center", gap: 12, height: 24 }, [
          h({ flexGrow: 1, borderTop: `1.5px dashed ${MUTED}` }),
          h(
            { display: "flex", fontSize: 15, color: MUTED },
            m.night_seats_line({ count: count(found.seats) }),
          ),
          h({ flexGrow: 1, borderTop: `1.5px dashed ${MUTED}` }),
        ]),
      );
    }
    const color = hue(row.option, row.index);
    const room = width - bar - (found.isWaiting ? 90 : 300);
    const nameRoom =
      room - (row.option.isIncumbent ? 104 : 0) - (row.isCalled ? 32 : 0);
    rows.push(
      h(
        {
          display: "flex",
          alignItems: "center",
          gap: 18,
          height: isPartisan ? 58 : 46,
          paddingLeft: 14,
          borderLeft: `5px solid ${color}`,
          borderBottom: `1px solid ${RULE}`,
        },
        [
          h(
            {
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              flexGrow: 1,
              width: 0,
            },
            [
              h({ display: "flex", alignItems: "center", gap: 10 }, [
                line(row.option.label, {
                  maxWidth: nameRoom,
                  fontSize: 24,
                  fontWeight: row.isAhead ? 800 : 600,
                  letterSpacing: "-0.01em",
                }),
                ...(row.isCalled ? [check(INK, 22, true)] : []),
                ...(row.option.isIncumbent
                  ? [
                      chip(m.results_incumbent(), {
                        borderRadius: 3,
                        padding: "0px 6px",
                        fontSize: 14,
                        color: MUTED,
                        backgroundColor: FILL,
                      }),
                    ]
                  : []),
              ]),
              ...(isPartisan
                ? [
                    line(row.option.party?.name ?? m.night_no_party(), {
                      maxWidth: room,
                      fontSize: 17,
                      color: MUTED,
                    }),
                  ]
                : []),
            ],
          ),
          ...(found.isWaiting
            ? [
                h(
                  { display: "flex", fontSize: 24, color: mix(MUTED, 0.5) },
                  "–",
                ),
              ]
            : [
                h(
                  {
                    display: "flex",
                    justifyContent: "flex-end",
                    width: 110,
                    fontSize: 18,
                    color: MUTED,
                  },
                  count(row.votes),
                ),
                h(
                  {
                    display: "flex",
                    justifyContent: "flex-end",
                    width: 100,
                    fontSize: 28,
                    fontWeight: row.isAhead ? 800 : 600,
                    letterSpacing: "-0.02em",
                  },
                  percent(row.share, found.digits),
                ),
              ]),
          h(
            {
              display: "flex",
              width: bar,
              height: 10,
              borderRadius: 999,
              backgroundColor: FILL,
              overflow: "hidden",
            },
            found.isWaiting
              ? []
              : [
                  h({
                    width: `${(row.share / scale) * 100}%`,
                    height: "100%",
                    borderRadius: 999,
                    backgroundColor: color,
                  }),
                ],
          ),
        ],
      ),
    );
  }
  if (found.hidden > 0) {
    rows.push(
      h(
        {
          display: "flex",
          paddingLeft: 19,
          paddingTop: 8,
          fontSize: 17,
          color: MUTED,
        },
        found.hidden === 1
          ? m.night_og_seats_more_one()
          : m.night_og_seats_more({ count: count(found.hidden) }),
      ),
    );
  }
  return h(
    {
      display: "flex",
      flexDirection: "column",
      width,
      borderTop: `2px solid ${INK}`,
    },
    rows,
  );
}

function readout(found: Results, width: number) {
  const [first, second] = found.rows;
  const gap =
    found.isWaiting || found.seats > 1 || first == null || second == null
      ? null
      : {
          option: first.option,
          color: hue(first.option, first.index),
          votes: first.votes - second.votes,
          margin: apart(first.share, second.share, found.digits),
        };
  const shareIn =
    found.now.isFinal && found.counted === 1 ? 1 : (found.counted ?? null);
  return h(
    {
      display: "flex",
      alignItems: "flex-end",
      justifyContent: "space-between",
      width,
      paddingBottom: 12,
    },
    [
      gap == null
        ? h({ display: "flex" })
        : h({ display: "flex", alignItems: "baseline", gap: 12 }, [
            h(
              {
                display: "flex",
                fontSize: 36,
                fontWeight: 800,
                lineHeight: 1,
                letterSpacing: "-0.02em",
                color: gap.votes > 0 ? gap.color : INK,
              },
              gap.votes > 0
                ? `${surname(gap.option)} +${lead(gap.margin, found.digits)}`
                : m.outcome_tied(),
            ),
            ...(gap.votes > 0
              ? [
                  h(
                    { display: "flex", fontSize: 18, color: MUTED },
                    m.night_votes({ count: count(gap.votes) }),
                  ),
                ]
              : []),
          ]),
      h(
        {
          display: "flex",
          alignItems: "center",
          gap: 12,
          fontSize: 18,
          fontWeight: 600,
        },
        [
          ...(shareIn == null || found.isWaiting
            ? []
            : [meter(shareIn, INK, 150)]),
          found.isWaiting
            ? m.night_counted_none()
            : shareIn == null
              ? m.night_votes({ count: count(found.now.total) })
              : m.night_counted_expected({
                  share: percent(
                    Math.min(shareIn === 1 ? 1 : 0.99, shareIn),
                    0,
                  ),
                }),
        ],
      ),
    ],
  );
}

function callBand(
  race: LiveRace,
  found: Results,
  band: Band,
  at: string | null,
  width: number,
) {
  const fill = bandFill(band, race.options);
  const ink = inkOn(fill);
  const called = found.rows.filter((row) => row.isCalled);
  const isSingle = called.length === 1;
  const only = called[0];
  return h(
    {
      display: "flex",
      flexDirection: "column",
      gap: 10,
      width,
      padding: "16px 22px",
      backgroundColor: fill,
      color: ink,
    },
    [
      h({ display: "flex", alignItems: "center", gap: 14, fontSize: 16 }, [
        badge(band, race.isMeasure === true, ink),
        ...(band.isProjected
          ? [
              line(m.night_band_called({ time: stamp(at) }), {
                maxWidth: width - 260,
                color: blend(ink, fill, 0.76),
              }),
            ]
          : []),
      ]),
      isSingle && only != null
        ? h(
            {
              display: "flex",
              alignItems: "baseline",
              justifyContent: "space-between",
            },
            [
              h({ display: "flex", alignItems: "baseline", gap: 14 }, [
                line(only.option.label, {
                  maxWidth: width - 330,
                  fontSize: 34,
                  fontWeight: 800,
                  letterSpacing: "-0.02em",
                }),
                ...(only.option.party == null
                  ? []
                  : [
                      line(only.option.party.name, {
                        maxWidth: 220,
                        fontSize: 18,
                        color: blend(ink, fill, 0.76),
                      }),
                    ]),
              ]),
              ...(found.isWaiting
                ? []
                : [
                    h(
                      {
                        display: "flex",
                        fontSize: 34,
                        fontWeight: 800,
                        letterSpacing: "-0.02em",
                      },
                      percent(only.share, found.digits),
                    ),
                  ]),
            ],
          )
        : h(
            { display: "flex", flexWrap: "wrap", gap: "4px 22px" },
            called.map((row) =>
              line(row.option.label, {
                maxWidth: width - 40,
                fontSize: 22,
                fontWeight: 800,
              }),
            ),
          ),
    ],
  );
}

async function raceMap(summary: Summary, date: string, size: number) {
  const { race } = summary;
  const reported = new Set(race.counts.map((entry) => entry.unitId));
  const scheme =
    race.units.find((unit) => reported.has(unit.id))?.scheme ??
    race.units[0]?.scheme;
  const areas = [
    ...new Set(
      race.units.flatMap((unit) =>
        unit.areaId == null || unit.scheme !== scheme ? [] : [unit.areaId],
      ),
    ),
  ];
  if (areas.length < 2) {
    return null;
  }
  const clip = race.office === "house" ? (race.area ?? null) : null;
  const drawn = await remember(
    `live:og:shapes:v1:${race.slug}:${scheme ?? ""}`,
    async () => shapes(areas, date, clip).catch(() => null),
  );
  if (drawn == null || drawn.paths.length === 0) {
    return null;
  }
  const rows = [...standing(race, { at: null, isFinal: true }).units.values()];
  const isCounting = rows.some((row) => row.leader != null);
  const fills = new Map<string, string>();
  for (const row of rows) {
    const areaId = row.unit.areaId;
    if (areaId == null) {
      continue;
    }
    if (isCounting && row.leader != null) {
      fills.set(
        areaId,
        mix(
          hue(race.options[row.leader], row.leader),
          0.26 + 0.74 * Math.min(1, row.margin / 0.45),
        ),
      );
    }
  }
  const stroke = Math.max(1, Math.max(drawn.width, drawn.height) / 420);
  const svg = [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${-stroke} ${-stroke} ${drawn.width + 2 * stroke} ${drawn.height + 2 * stroke}">`,
    ...drawn.paths.map(
      (path) =>
        `<path d="${path.d}" fill="${fills.get(path.areaId) ?? FILL}" stroke="${PAPER}" stroke-width="${stroke}" stroke-linejoin="round"/>`,
    ),
    "</svg>",
  ].join("");
  const fit = Math.min(
    size / (drawn.width + 2 * stroke),
    size / (drawn.height + 2 * stroke),
  );
  return picture(
    svg,
    Math.round((drawn.width + 2 * stroke) * fit),
    Math.round((drawn.height + 2 * stroke) * fit),
  );
}

function heldOf(entry: Entry | null) {
  if (entry == null) {
    return { held: null, flip: null };
  }
  const pick = entry.summary.settled ?? entry.summary.leader;
  const found = entry.shift;
  return {
    held:
      entry.held == null
        ? null
        : { short: entry.held.short, color: entry.held.color },
    flip:
      found == null || found.flip === "held" || pick == null
        ? null
        : {
            flip: found.flip,
            to: { short: pick.party?.short ?? "", color: hue(pick) },
          },
  };
}

async function entryFor(election: LiveElection, slug: string) {
  const state = election.slug.split("/").slice(0, 3).join("/");
  const ballot = await liveBallot(state).catch(() => null);
  if (ballot == null) {
    return { ballot: null, entry: null };
  }
  const found = ballot.contests.find((row) => row.contest.slug === slug);
  if (found == null) {
    return { ballot, entry: null };
  }
  const [entry] = entries({
    contests: [found.contest],
    election,
    estimates: {},
    parties: ballot.parties,
    families: ballot.families,
    state: ballot.state,
    tier: found.tier,
  });
  return { ballot, entry: entry ?? null };
}

async function raceCard(
  election: LiveElection,
  target: LiveRace,
  summary: Summary,
  time: number,
) {
  const closes = closing(election, target);
  const band = bandOf(summary);
  const isMeasure = target.isMeasure === true;
  const isPartisan = target.options.some(
    (option) => option.party != null && option.isAnswer !== true,
  );
  const map = await raceMap(summary, election.date, 360);
  const width = map == null ? INNER : 710;
  const { entry } = await entryFor(election, target.slug);
  const { held, flip } = heldOf(entry);
  const title = target.title;
  const size = sizeFor(title, width) - (band == null ? 0 : 6);
  const limit = band == null ? 4 : 3;
  const found = results(target, summary, band, limit);
  const chips = [
    ...(isMeasure ? [] : [seatChip(held, false)]),
    ...(flip == null ? [] : [flipChip(held, flip.to, flip.flip)]),
  ].filter((node) => node != null);
  const status: Status =
    target.certified != null
      ? "certified"
      : summary.total === 0 && time < closes
        ? "before"
        : "live";
  const left = h(
    {
      display: "flex",
      flexDirection: "column",
      justifyContent: "space-between",
      width,
    },
    [
      h({ display: "flex", flexDirection: "column", width }, [
        ...(chips.length === 0
          ? []
          : [h({ display: "flex", gap: 10, marginBottom: 12 }, chips)]),
        heading(title, size, width),
        ...(band == null || band.isUnopposed
          ? [headline(describe(summary, closes, time, dated), width)]
          : []),
      ]),
      h({ display: "flex", flexDirection: "column", width, paddingTop: 20 }, [
        ...(band == null
          ? []
          : [
              h({ display: "flex", marginBottom: 14 }, [
                callBand(target, found, band, summary.projectedAt, width),
              ]),
            ]),
        readout(found, width),
        list(found, width, isPartisan),
      ]),
    ],
  );
  const body = h(
    {
      display: "flex",
      justifyContent: "space-between",
      width: INNER,
      paddingTop: 26,
    },
    [
      left,
      ...(map == null
        ? []
        : [
            h(
              {
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                width: INNER - width - 36,
              },
              [
                map,
                h(
                  {
                    display: "flex",
                    marginTop: 12,
                    fontSize: 17,
                    color: MUTED,
                  },
                  found.isWaiting ? m.night_counted_none() : m.night_map_lead(),
                ),
              ],
            ),
          ]),
    ],
  );
  return {
    status,
    png: await render(
      header(status, [
        election.title,
        election.newest == null
          ? null
          : m.night_updated({ time: dated(election.newest) }),
      ]),
      body,
    ),
  };
}

function ticket(entry: Entry, width: number) {
  const { summary } = entry;
  const race = summary.race;
  const band = bandOf(summary);
  const fill = band == null ? null : bandFill(band, race.options);
  const ink = fill == null ? INK : inkOn(fill);
  const soft = fill == null ? MUTED : blend(ink, fill, 0.76);
  const found = results(race, summary, band, 2);
  const { held, flip } = heldOf(entry);
  const chips = [
    ...(flip == null ? [] : [flipChip(held, flip.to, flip.flip)]),
    seatChip(held, fill != null),
  ].filter((node) => node != null);
  const scale = Math.max(0.01, ...found.rows.map((row) => row.share));
  return h(
    {
      display: "flex",
      flexDirection: "column",
      gap: 18,
      width,
      padding: "22px 26px",
      backgroundColor: fill ?? FILL,
      color: ink,
    },
    [
      h(
        {
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: 12,
        },
        [
          line(entry.contest.title, {
            maxWidth: width - 260,
            fontSize: 28,
            fontWeight: 800,
            letterSpacing: "-0.015em",
          }),
          h({ display: "flex", gap: 8 }, chips),
        ],
      ),
      ...(band == null
        ? []
        : [
            h({ display: "flex", alignItems: "center", gap: 12 }, [
              badge(band, race.isMeasure === true, ink),
              ...(band.isProjected
                ? [
                    line(
                      m.night_card_projected({
                        time: stamp(summary.projectedAt),
                      }),
                      { maxWidth: width - 260, fontSize: 16, color: soft },
                    ),
                  ]
                : []),
            ]),
          ]),
      h(
        {
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          flexGrow: 1,
          gap: 26,
        },
        found.shown.map((row) => {
          const isDecided = row.isCalled;
          const isFaded = band != null && !isDecided;
          const color =
            band == null
              ? hue(row.option, row.index)
              : isDecided
                ? ink
                : blend(ink, fill ?? PAPER, 0.34);
          return h({ display: "flex", flexDirection: "column", gap: 10 }, [
            h(
              {
                display: "flex",
                alignItems: "flex-end",
                justifyContent: "space-between",
                gap: 16,
              },
              [
                h({ display: "flex", alignItems: "flex-start", gap: 12 }, [
                  h({
                    marginTop: 12,
                    width: 14,
                    height: 14,
                    borderRadius: 999,
                    backgroundColor: color,
                  }),
                  h({ display: "flex", flexDirection: "column", gap: 2 }, [
                    line(row.option.label, {
                      maxWidth: width - 220,
                      fontSize: 30,
                      fontWeight: isDecided || band == null ? 800 : 600,
                      letterSpacing: "-0.01em",
                      color: isFaded ? soft : ink,
                    }),
                    ...(row.option.party == null
                      ? []
                      : [
                          line(row.option.party.short, {
                            maxWidth: width - 220,
                            fontSize: 18,
                            color: soft,
                          }),
                        ]),
                  ]),
                ]),
                found.isWaiting
                  ? h({ display: "flex", fontSize: 26, color: soft }, "–")
                  : h(
                      {
                        display: "flex",
                        flexDirection: "column",
                        alignItems: "flex-end",
                        gap: 2,
                      },
                      [
                        h(
                          {
                            display: "flex",
                            fontSize: 38,
                            fontWeight: 800,
                            letterSpacing: "-0.01em",
                            color: isFaded ? soft : ink,
                          },
                          percent(row.share, found.digits),
                        ),
                        h(
                          { display: "flex", fontSize: 17, color: soft },
                          count(row.votes),
                        ),
                      ],
                    ),
              ],
            ),
            h(
              {
                display: "flex",
                height: 10,
                borderRadius: 2,
                backgroundColor: fill == null ? PAPER : blend(ink, fill, 0.16),
                overflow: "hidden",
              },
              found.isWaiting
                ? []
                : [
                    h({
                      width: `${(row.share / Math.max(scale, 1)) * 100}%`,
                      height: "100%",
                      backgroundColor: color,
                    }),
                  ],
            ),
          ]);
        }),
      ),
      h(
        { display: "flex", fontSize: 17, color: soft },
        summary.counted == null
          ? entry.isUnopposed
            ? m.night_state_unopposed()
            : summary.later == null
              ? m.night_nation_waiting()
              : m.night_later()
          : m.night_tip_counted({ share: percent(summary.counted, 0) }),
      ),
    ],
  );
}

async function stateCard(
  election: LiveElection,
  summaries: Array<Summary>,
  time: number,
) {
  const ballot = await liveBallot(election.slug).catch(() => null);
  const estimates = Object.fromEntries(
    summaries.flatMap((summary) =>
      summary.estimate == null ? [] : [[summary.race.id, summary.estimate]],
    ),
  );
  const listed =
    ballot == null
      ? []
      : entries({
          contests: ballot.contests.map((row) => row.contest),
          election,
          estimates,
          parties: ballot.parties,
          families: ballot.families,
          state: ballot.state,
          tier: null,
        });
  const tiers = new Map(
    ballot?.contests.map((row) => [row.contest.slug, row.tier]),
  );
  const top = listed
    .filter((entry) => {
      const tier = tiers.get(entry.contest.slug);
      return tier === "senate" || tier === "governor";
    })
    .toSorted(
      (a, b) =>
        Number(tiers.get(a.contest.slug) === "governor") -
        Number(tiers.get(b.contest.slug) === "governor"),
    )
    .slice(0, 2);
  const counting = listed.filter((entry) => entry.summary.total > 0).length;
  const contested =
    listed.length - listed.filter((entry) => isUncounted(entry.summary)).length;
  const changing = swing(listed.map((entry) => entry.shift));
  const opens = Math.min(
    ...election.pollClose.map((entry) => Date.parse(entry.at)),
  );
  const status: Status = election.isCertified
    ? "certified"
    : counting === 0 && time < opens
      ? "before"
      : "live";
  const name = ballot?.name ?? election.title;
  const stats = [
    stat(
      m.night_state_ballot(),
      count(listed.length + (ballot?.locals.total ?? 0)),
      null,
    ),
    status === "before"
      ? stat(m.night_state_polls(), dated(opens), null)
      : stat(
          m.night_nation_counting(),
          count(counting),
          `/ ${count(contested)}`,
        ),
    ...(status === "before"
      ? []
      : [stat(m.night_kpi_flips(), count(changing.flipped), null)]),
  ];
  const cardWidth = top.length > 1 ? Math.floor((INNER - 2) / 2) : INNER;
  const body = h(
    { display: "flex", flexDirection: "column", width: INNER, paddingTop: 14 },
    [
      h(
        {
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          width: INNER,
        },
        [
          heading(name, name.length > 22 ? 56 : 76, 640),
          h({ display: "flex", gap: 44 }, stats),
        ],
      ),
      h(
        { display: "flex", flexGrow: 1, gap: 2, width: INNER, marginTop: 24 },
        top.map((entry) => ticket(entry, cardWidth)),
      ),
    ],
  );
  return {
    status,
    png: await render(
      header(status, [
        election.title,
        election.newest == null
          ? null
          : m.night_updated({ time: dated(election.newest) }),
      ]),
      body,
    ),
  };
}

function stat(label: string, value: string, rest: string | null) {
  return h({ display: "flex", flexDirection: "column", gap: 2 }, [
    h({ display: "flex", fontSize: 16, color: MUTED }, label),
    h({ display: "flex", alignItems: "baseline", gap: 4 }, [
      h(
        { display: "flex", fontSize: 34, fontWeight: 800, lineHeight: 1 },
        value,
      ),
      ...(rest == null
        ? []
        : [
            h(
              { display: "flex", fontSize: 20, fontWeight: 600, color: MUTED },
              rest,
            ),
          ]),
    ]),
  ]);
}

type Look = { fill: string; stripe: string | null; ring: string | null };

function painter(pairing: [Family, Family], colors: [string, string]) {
  const tint = (id: string | null) => {
    if (id == null) {
      return WAITING;
    }
    if (id === pairing[0].id) {
      return colors[0];
    }
    return id === pairing[1].id ? colors[1] : OTHER;
  };
  const shade = (entry: Seat) => {
    if (isSettled(entry.rating)) {
      return tint(entry.side);
    }
    if (entry.rating === "later") {
      return LATER;
    }
    if (entry.rating === "waiting" || entry.side == null) {
      return WAITING;
    }
    if (entry.rating === "counting") {
      return mix(tint(entry.side), 0.28);
    }
    return mix(tint(entry.side), SHARES[entry.rating]);
  };
  return (entry: Seat): Look => {
    const found = entry.shift;
    const ring =
      entry.ally == null
        ? null
        : entry.side === pairing[0].id
          ? colors[0]
          : entry.side === pairing[1].id
            ? colors[1]
            : OTHER;
    if (found == null || found.flip === "held") {
      return { fill: shade(entry), stripe: null, ring };
    }
    const look = hatch(tint(found.to), found.flip === "flipped");
    return { fill: look.fill, stripe: look.stripe, ring };
  };
}

function waffle(
  view: ChamberView,
  pairing: [Family, Family],
  colors: [string, string],
  look: (entry: Seat) => Look,
  width: number,
) {
  type Cell = {
    fill: string;
    stripe: string | null;
    ring: string | null;
    pip: boolean;
  };
  const cells: Array<Cell> = [];
  const hold = (amount: number, color: string, isAlly: boolean) => {
    for (let index = 0; index < amount; index += 1) {
      cells.push(
        isAlly
          ? { fill: ALLY, stripe: null, ring: color, pip: false }
          : { fill: mix(color, 0.18), stripe: null, ring: null, pip: false },
      );
    }
  };
  const sides = [
    { key: "left" as const, color: colors[0] },
    { key: "right" as const, color: colors[1] },
  ];
  const own = sides.map(({ key }) => {
    let rest = view.tallies[key].holdover;
    for (const bloc of allied(view.blocs, key)) {
      rest -= bloc.tally.holdover;
    }
    return rest;
  });
  hold(own[0] ?? 0, colors[0], false);
  for (const bloc of allied(view.blocs, "left")) {
    hold(bloc.tally.holdover, colors[0], true);
  }
  const race = (entry: Seat) => {
    const found = look(entry);
    cells.push({ ...found, pip: entry.rating === "projected" });
  };
  for (const entry of view.order) {
    if (entry.lean >= 0) {
      race(entry);
    }
  }
  hold(view.tallies.other.holdover, OTHER, false);
  for (const entry of view.order) {
    if (entry.lean < 0) {
      race(entry);
    }
  }
  for (const bloc of allied(view.blocs, "right").toReversed()) {
    hold(bloc.tally.holdover, colors[1], true);
  }
  hold(own[1] ?? 0, colors[1], false);
  const lines = view.size > 200 ? 5 : view.size > 60 ? 2 : 1;
  const columns = Math.ceil(cells.length / lines);
  const gap = 1;
  const cell = (width - gap * (columns - 1)) / columns;
  const tall = view.size > 200 ? 13 : 18;
  const height = lines * tall + (lines - 1) * gap;
  const stripes = new Map<string, string>();
  const parts: Array<string> = [];
  for (const [index, entry] of cells.entries()) {
    const x = Math.floor(index / lines) * (cell + gap);
    const y = (index % lines) * (tall + gap);
    parts.push(
      `<rect x="${x}" y="${y}" width="${cell}" height="${tall}" rx="0.6" fill="${entry.fill}"/>`,
    );
    if (entry.stripe != null) {
      let id = stripes.get(entry.stripe);
      if (id == null) {
        id = `s${stripes.size}`;
        stripes.set(entry.stripe, id);
      }
      parts.push(
        `<rect x="${x}" y="${y}" width="${cell}" height="${tall}" fill="url(#${id})"/>`,
      );
    }
    if (entry.ring != null) {
      parts.push(
        `<rect x="${x + 0.6}" y="${y + 0.6}" width="${Math.max(0, cell - 1.2)}" height="${tall - 1.2}" fill="none" stroke="${entry.ring}" stroke-width="1.2"/>`,
      );
    }
    if (entry.pip) {
      parts.push(
        `<circle cx="${x + cell / 2}" cy="${y + tall / 2}" r="${Math.min(2, cell / 2 - 0.4)}" fill="${inkOn(entry.fill)}"/>`,
      );
    }
  }
  const defs = [...stripes].map(
    ([color, id]) =>
      `<pattern id="${id}" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="1.5" height="4" fill="${color}"/></pattern>`,
  );
  const svg = [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -5 ${width} ${height + 10}">`,
    `<defs>${defs.join("")}</defs>`,
    ...parts,
    `<rect x="${width / 2 - 1}" y="-5" width="2" height="${height + 10}" fill="${INK}"/>`,
    "</svg>",
  ].join("");
  return picture(svg, width, height + 10);
}

function legend(
  view: ChamberView,
  pairing: [Family, Family],
  colors: [string, string],
  width: number,
) {
  const rows: Array<{
    name: string;
    color: string;
    isAllied: boolean;
    text: string;
    net: number | null;
  }> = [];
  for (const [index, key] of (["left", "right"] as const).entries()) {
    const family = pairing[index];
    if (family == null) {
      continue;
    }
    const color = colors[index] ?? OTHER;
    const own = view.blocs.find((bloc) => bloc.side === key && !bloc.isAllied);
    const tally = { ...view.tallies[key] };
    for (const bloc of allied(view.blocs, key)) {
      for (const field of [
        "won",
        "projected",
        "unopposed",
        "ahead",
        "holdover",
      ] as const) {
        tally[field] -= bloc.tally[field];
      }
    }
    rows.push({
      name: own?.label ?? family.name,
      color,
      isAllied: false,
      text: breakdown(tally),
      net: tally.gains - tally.losses,
    });
    for (const bloc of allied(view.blocs, key)) {
      rows.push({
        name: blocName(bloc, family),
        color,
        isAllied: true,
        text: breakdown(bloc.tally),
        net: null,
      });
    }
  }
  if (seatsOf(view.tallies.other) > 0) {
    rows.push({
      name: m.night_chamber_others(),
      color: OTHER,
      isAllied: false,
      text: breakdown(view.tallies.other),
      net: view.tallies.other.gains - view.tallies.other.losses,
    });
  }
  return h(
    { display: "flex", flexDirection: "column", gap: 6, width },
    rows.map((row) =>
      h({ display: "flex", alignItems: "flex-start", gap: 9 }, [
        h({
          width: 10,
          height: 10,
          marginTop: 5,
          borderRadius: 999,
          backgroundColor: row.isAllied ? ALLY : row.color,
          border: row.isAllied ? `1.5px solid ${row.color}` : "none",
        }),
        h({ display: "flex", flexDirection: "column", flexGrow: 1, width: 0 }, [
          line(row.name, { fontSize: 16, fontWeight: 600 }),
          line(row.text, { fontSize: 15, color: MUTED }),
        ]),
        h(
          {
            display: "flex",
            fontSize: 17,
            fontWeight: 800,
            color: row.net === 0 ? MUTED : INK,
          },
          row.net == null ? "" : signed(row.net),
        ),
      ]),
    ),
  );
}

function signed(value: number) {
  return value > 0 ? `+${value}` : value < 0 ? `−${Math.abs(value)}` : "0";
}

function cardFrame(
  title: string,
  aside: string,
  width: number,
  children: Array<Node>,
) {
  return h(
    {
      display: "flex",
      flexDirection: "column",
      gap: 14,
      width,
      padding: "18px 22px 0",
      backgroundColor: PAPER,
    },
    [
      h(
        {
          display: "flex",
          alignItems: "baseline",
          justifyContent: "space-between",
        },
        [
          h({ display: "flex", fontSize: 26, fontWeight: 800 }, title),
          h({ display: "flex", fontSize: 16, color: MUTED }, aside),
        ],
      ),
      ...children,
    ],
  );
}

function flipped(
  view: ChamberView,
  pairing: [Family, Family],
  colors: [string, string],
) {
  const changing = swing(view.order.map((entry) => entry.shift));
  const gained = (family: Family) =>
    changing.parties.find((party) => party.id === family.id)?.flipped ?? 0;
  if (gained(pairing[0]) + gained(pairing[1]) === 0) {
    return [];
  }
  return [
    h(
      {
        display: "flex",
        justifyContent: "space-between",
        marginTop: -6,
        fontSize: 16,
        fontWeight: 600,
      },
      pairing.map((family, index) =>
        h(
          { display: "flex", color: colors[index] ?? INK },
          gained(family) > 0
            ? m.night_chamber_side_flipped({ count: gained(family) })
            : "",
        ),
      ),
    ),
  ];
}

function chamberCard(
  view: ChamberView,
  pairing: [Family, Family],
  colors: [string, string],
  title: string,
  width: number,
  look: (entry: Seat) => Look,
) {
  const inner = width - 44;
  const heads = (["left", "right"] as const).map((key, index) => {
    const family = pairing[index];
    return {
      label:
        allied(view.blocs, key).length > 0
          ? m.night_chamber_caucus({ party: family?.short ?? "" })
          : (family?.short ?? ""),
      note: caucusNote(view.blocs, key),
      seats: seatsOf(view.tallies[key]),
      color: colors[index] ?? INK,
    };
  });
  const tossups = view.order.filter(
    (entry) => lane(entry, pairing) === "tossup",
  ).length;
  const middle = [
    { count: tossups, text: m.night_ladder_tossup() },
    { count: view.waiting, text: m.night_nation_waiting() },
  ].filter((entry) => entry.count > 0);
  const figure = (entry: (typeof heads)[number], isEnd: boolean) =>
    h(
      {
        display: "flex",
        flexDirection: "column",
        alignItems: isEnd ? "flex-end" : "flex-start",
        minWidth: inner * 0.3,
      },
      [
        h(
          {
            display: "flex",
            fontSize: 16,
            fontWeight: 600,
            color: entry.color,
            whiteSpace: "nowrap",
          },
          entry.label,
        ),
        h(
          {
            display: "flex",
            fontSize: 58,
            fontWeight: 800,
            lineHeight: 1,
            letterSpacing: "-0.02em",
            color: entry.color,
          },
          count(entry.seats),
        ),
        ...(entry.note == null
          ? []
          : [
              line(entry.note, {
                maxWidth: inner * 0.62,
                marginTop: 4,
                fontSize: 15,
                color: MUTED,
              }),
            ]),
      ],
    );
  const [leftHead, rightHead] = heads;
  return cardFrame(
    title,
    m.night_chamber_majority({ count: view.majority }),
    width,
    [
      h(
        {
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
        },
        [
          ...(leftHead == null ? [] : [figure(leftHead, false)]),
          h(
            {
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              alignSelf: "center",
              gap: 4,
            },
            middle
              .slice(0, 2)
              .map((entry, index) =>
                h(
                  {
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                  },
                  [
                    h(
                      {
                        display: "flex",
                        fontSize: index === 0 ? 24 : 18,
                        fontWeight: 600,
                        lineHeight: 1,
                      },
                      count(entry.count),
                    ),
                    h(
                      { display: "flex", fontSize: 14, color: MUTED },
                      entry.text,
                    ),
                  ],
                ),
              ),
          ),
          ...(rightHead == null ? [] : [figure(rightHead, true)]),
        ],
      ),
      waffle(view, pairing, colors, look, inner),
      ...flipped(view, pairing, colors),
      legend(view, pairing, colors, inner),
    ],
  );
}

function governorCard(
  view: ChamberView,
  pairing: [Family, Family],
  colors: [string, string],
  width: number,
  look: (entry: Seat) => Look,
) {
  const inner = width - 44;
  const columns = 9;
  const gap = 4;
  const tile = (inner - gap * (columns - 1)) / columns;
  const tiles = view.order.map((entry) => {
    const found = look(entry);
    const isStrong =
      ["won", "projected", "unopposed", "solid", "likely"].includes(
        entry.rating,
      ) &&
      entry.side != null &&
      entry.shift?.flip !== "leading";
    return h(
      {
        display: "flex",
        position: "relative",
        alignItems: "center",
        justifyContent: "center",
        width: tile,
        height: 30,
        borderRadius: 3,
        backgroundColor: found.fill,
        backgroundImage:
          found.stripe == null
            ? "none"
            : `repeating-linear-gradient(135deg, ${found.stripe} 0px, ${found.stripe} 1.5px, transparent 1.5px, transparent 4px)`,
        fontSize: 14,
        fontWeight: 600,
        letterSpacing: "0.03em",
        color: isStrong ? PAPER : INK,
      },
      [
        entry.summary.race.state.toUpperCase(),
        ...(entry.rating === "projected"
          ? [
              h({
                position: "absolute",
                top: 4,
                right: 4,
                width: 4,
                height: 4,
                borderRadius: 999,
                backgroundColor: inkOn(found.fill),
              }),
            ]
          : []),
      ],
    );
  });
  const rows = (["left", "right"] as const).map((key, index) => ({
    name: pairing[index]?.name ?? "",
    color: colors[index] ?? OTHER,
    tally: view.tallies[key],
  }));
  return cardFrame(
    m.night_nation_governors(),
    m.night_governors_races({ count: view.order.length }),
    width,
    [
      h({ display: "flex", flexWrap: "wrap", gap, width: inner }, tiles),
      ...flipped(view, pairing, colors),
      h(
        { display: "flex", flexDirection: "column", gap: 6, width: inner },
        rows.map((row) =>
          h({ display: "flex", alignItems: "flex-start", gap: 9 }, [
            h({
              width: 10,
              height: 10,
              marginTop: 5,
              borderRadius: 999,
              backgroundColor: row.color,
            }),
            h(
              {
                display: "flex",
                flexDirection: "column",
                flexGrow: 1,
                width: 0,
              },
              [
                line(row.name, { fontSize: 16, fontWeight: 600 }),
                line(breakdown(row.tally), { fontSize: 15, color: MUTED }),
              ],
            ),
            h(
              {
                display: "flex",
                fontSize: 17,
                fontWeight: 800,
                color: row.tally.gains === row.tally.losses ? MUTED : INK,
              },
              signed(row.tally.gains - row.tally.losses),
            ),
          ]),
        ),
      ),
    ],
  );
}

async function nationCard(
  election: LiveElection,
  summaries: Array<Summary>,
  time: number,
) {
  const page = await livePage(election.slug, null);
  const control = page.control;
  const pairing = sides(control);
  const opens = Math.min(
    ...election.pollClose.map((entry) => Date.parse(entry.at)),
  );
  const counting = summaries.filter((entry) => entry.total > 0).length;
  const isBefore = counting === 0 && time < opens;
  const status: Status = election.isCertified
    ? "certified"
    : isBefore
      ? "before"
      : "live";
  const date = new Intl.DateTimeFormat(getLocale(), {
    weekday: "long",
    month: "long",
    day: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${election.date}T12:00:00Z`));
  let cards: Array<Node> = [];
  let flips: Node | null = null;
  if (control != null && pairing != null) {
    const colors: [string, string] = [
      familyColor(pairing[0], control),
      familyColor(pairing[1], control),
    ];
    const look = painter(pairing, colors);
    const seats = summaries
      .filter((summary) => summary.race.office !== "other")
      .map((summary) => seat(summary, control, pairing));
    const pick = (office: "senate" | "house" | "governor") =>
      chamber(
        seats.filter(
          (entry) =>
            entry.summary.race.office === office &&
            STATES.has(entry.summary.race.state),
        ),
        office,
        control,
        pairing,
      );
    const width = Math.floor((INNER + 44 - 2) / 3);
    cards = [
      chamberCard(
        pick("senate"),
        pairing,
        colors,
        m.night_nation_senate(),
        width,
        look,
      ),
      chamberCard(
        pick("house"),
        pairing,
        colors,
        m.night_nation_house(),
        width,
        look,
      ),
      governorCard(pick("governor"), pairing, colors, width, look),
    ];
    const changing = swing(seats.map((entry) => entry.shift));
    const partyOf = (id: string) => {
      const index = pairing.findIndex((family) => family.id === id);
      return {
        short: pairing[index]?.short ?? control.parties[id]?.short ?? id,
        color: colors[index] ?? OTHER,
      };
    };
    flips = isBefore
      ? null
      : h({ display: "flex", flexDirection: "column", gap: 2 }, [
          h(
            { display: "flex", fontSize: 16, color: MUTED },
            m.night_kpi_flips(),
          ),
          h({ display: "flex", alignItems: "baseline", gap: 14 }, [
            h(
              { display: "flex", fontSize: 34, fontWeight: 800, lineHeight: 1 },
              count(changing.flipped),
            ),
            ...changing.parties.slice(0, 2).map((row) => {
              const found = partyOf(row.id);
              return h(
                {
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  fontSize: 18,
                  fontWeight: 800,
                },
                [
                  h({
                    width: 10,
                    height: 10,
                    borderRadius: 1,
                    backgroundColor: found.color,
                  }),
                  h(
                    { display: "flex", color: blend(found.color, INK, 0.8) },
                    `${found.short}${row.flipped > 0 ? ` +${row.flipped}` : ""}`,
                  ),
                ],
              );
            }),
          ]),
        ]);
  }
  const contested = summaries.filter((summary) => !isUncounted(summary)).length;
  const body = h(
    {
      display: "flex",
      flexDirection: "column",
      justifyContent: "space-between",
      width: INNER,
      paddingTop: 18,
    },
    [
      h(
        {
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          width: INNER,
        },
        [
          h({ display: "flex", flexDirection: "column" }, [
            heading(m.night_nation_title(), 70, 560),
            h(
              {
                display: "flex",
                alignItems: "baseline",
                gap: 14,
                marginTop: 8,
              },
              [
                h(
                  { display: "flex", fontSize: 24, fontWeight: 600 },
                  election.title,
                ),
                h({ display: "flex", fontSize: 22, color: MUTED }, date),
              ],
            ),
          ]),
          h({ display: "flex", gap: 40 }, [
            isBefore
              ? stat(m.night_state_polls(), dated(opens), null)
              : stat(
                  m.night_nation_counting(),
                  count(counting),
                  `/ ${count(contested)}`,
                ),
            ...(flips == null ? [] : [flips]),
          ]),
        ],
      ),
      h(
        {
          display: "flex",
          gap: 1,
          width: INNER + 44,
          marginLeft: -22,
          height: 372,
          backgroundColor: RULE,
          borderTop: `1px solid ${RULE}`,
        },
        cards,
      ),
    ],
  );
  return {
    status,
    png: await render(
      header(status, [
        election.newest == null
          ? null
          : m.night_updated({ time: dated(election.newest) }),
      ]),
      body,
    ),
  };
}

async function card(path: string, time: number) {
  const first = await night(path);
  const isRace = first.election.slug !== path;
  const { election, estimates } = isRace
    ? await night(first.election.slug)
    : first;
  const summaries = election.races.map((entry) =>
    summarize(entry, estimates[entry.id] ?? null),
  );
  if (!isRace) {
    return election.slug.split("/").length === 2
      ? nationCard(election, summaries, time)
      : stateCard(election, summaries, time);
  }
  const chosen = first.election.races[0];
  const target =
    election.races.find((entry) => entry.id === chosen?.id) ?? chosen;
  if (target == null) {
    error(404);
  }
  const summary = summarize(
    target,
    estimates[target.id] ?? first.estimates[target.id] ?? null,
  );
  return raceCard(election, target, summary, time);
}

export const GET: RequestHandler = async ({ params }) => {
  if (!params.path.endsWith(".png")) {
    error(404);
  }
  const path = params.path.slice(0, -4);
  const { election } = await night(path);
  const now = Date.now();
  const bucket = now - (now % 60_000);
  const key = `${getLocale()}|${path}|${election.newest ?? ""}|${election.isCertified}|${bucket}`;
  const { png, status } = await rendered(key, async () => card(path, bucket));
  return respond(png, status);
};
