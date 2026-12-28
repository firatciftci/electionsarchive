import { error } from "@sveltejs/kit";
import type { BoardPage } from "#lib/server/live-boards.js";
import type { Node, Status } from "#lib/server/og/kit.js";
import { count, percent } from "#lib/format.js";
import { hemicycle } from "#lib/live/hemicycle.js";
import { m } from "#lib/paraglide/messages.js";
import { getLocale } from "#lib/paraglide/runtime.js";
import { boardPage } from "#lib/server/live-boards.js";
import {
  blend,
  h,
  header,
  INK,
  INNER,
  isHex,
  line,
  memo,
  MUTED,
  OTHER,
  PAPER,
  picture,
  render,
  respond,
  RULE,
  SERIF,
} from "#lib/server/og/kit.js";
import type { RequestHandler } from "./$types";

const SIDE = 540;
const GAP = 52;
const ROWS = 6;
const EMPTY = blend(MUTED, PAPER, 0.3);

const rendered = memo<{ png: Uint8Array; status: Status }>(64);

function isClosed(board: BoardPage) {
  return Date.now() >= Date.parse(board.election.closes);
}

function share(value: number | null) {
  return value == null ? "–" : percent(value / 100, 1);
}

function signed(value: number) {
  return value > 0
    ? `+${count(value)}`
    : value < 0
      ? `−${count(-value)}`
      : "±0";
}

function seats(board: BoardPage) {
  const parties = board.parties
    .filter((party) => party.projected > 0)
    .map((party) => ({
      color: isHex(party.color) ? party.color : OTHER,
      seats: party.projected,
    }));
  const layout = hemicycle(parties, board.chamber.seats);
  const height = Math.round((SIDE * 1.12) / 2.1);
  const dots = layout.dots
    .map(
      (dot) =>
        `<circle cx="${dot.x.toFixed(4)}" cy="${dot.y.toFixed(4)}" r="${layout.size.toFixed(4)}" fill="${dot.party?.color ?? EMPTY}"/>`,
    )
    .join("");
  return picture(
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1.05 -1.05 2.1 1.12" width="${SIDE}" height="${height}">${dots}</svg>`,
    SIDE,
    height,
  );
}

function stat(label: string, value: string, rest: Array<Node>) {
  return h(
    {
      display: "flex",
      flexDirection: "column",
      gap: 4,
      flexGrow: 1,
      flexBasis: 0,
      paddingTop: 10,
      borderTop: `3px solid ${INK}`,
    },
    [
      h({ display: "flex", fontSize: 18, color: MUTED }, label),
      h(
        {
          display: "flex",
          fontSize: 42,
          fontWeight: 800,
          letterSpacing: "-0.015em",
          lineHeight: 1.05,
          color: value === "–" ? MUTED : INK,
        },
        value,
      ),
      ...rest,
    ],
  );
}

function meter(value: number) {
  return h(
    {
      display: "flex",
      height: 8,
      borderRadius: 999,
      backgroundColor: RULE,
      overflow: "hidden",
    },
    [
      h({
        width: `${Math.max(0, Math.min(100, value))}%`,
        height: "100%",
        backgroundColor: INK,
      }),
    ],
  );
}

function note(text: string) {
  return line(text, { fontSize: 16, color: MUTED });
}

function stats(board: BoardPage, year: string | null) {
  const progress = board.progress;
  if (progress == null) {
    return null;
  }
  const hasCount = (progress.votes ?? 0) > 0;
  return h({ display: "flex", gap: 28 }, [
    stat(m.tally_counted(), hasCount ? share(progress.counted) : "–", [
      meter(hasCount ? (progress.counted ?? 0) : 0),
      ...(progress.tables == null
        ? []
        : [
            note(
              m.tally_tables({
                counted: count(hasCount ? (progress.tablesCounted ?? 0) : 0),
                total: count(progress.tables),
              }),
            ),
          ]),
    ]),
    stat(m.tally_turnout(), hasCount ? share(progress.turnout) : "–", [
      ...(progress.previousTurnout == null || year == null
        ? []
        : [
            note(
              m.tally_turnout_previous({
                share: share(progress.previousTurnout),
                year,
              }),
            ),
          ]),
    ]),
  ]);
}

function cell(width: number, children: unknown) {
  return h(
    {
      display: "flex",
      justifyContent: "flex-end",
      alignItems: "baseline",
      gap: 8,
      width,
      flexShrink: 0,
    },
    children,
  );
}

function table(board: BoardPage, year: string | null) {
  const ranked = board.parties.filter(
    (party) => party.projected > 0 || party.seats > 0,
  );
  const shown = ranked.length > ROWS ? ranked.slice(0, ROWS - 1) : ranked;
  const rest = ranked.slice(shown.length);
  let restSeats = 0;
  let restShare = 0;
  let restBefore = 0;
  for (const party of rest) {
    restSeats += party.projected;
    restShare += party.share ?? 0;
    restBefore += party.previousSeats ?? 0;
  }
  const rows = [
    ...shown.map((party) => ({
      key: party.key,
      label: party.short,
      color: isHex(party.color) ? party.color : OTHER,
      share: party.share,
      projected: party.projected,
      before: party.previousSeats,
    })),
    ...(rest.length === 0
      ? []
      : [
          {
            key: "rest",
            label: m.board_after_other(),
            color: OTHER,
            share: restShare,
            projected: restSeats,
            before: restBefore,
          },
        ]),
  ];
  const hasBefore = year != null && rows.some((row) => row.before != null);
  const head = { fontSize: 16, color: MUTED };
  return h({ display: "flex", flexDirection: "column" }, [
    h(
      {
        display: "flex",
        alignItems: "flex-end",
        paddingBottom: 6,
        borderBottom: `2px solid ${INK}`,
        ...head,
      },
      [
        h({ display: "flex", flexGrow: 1 }, m.tally_party()),
        cell(80, m.tally_share()),
        cell(110, m.tally_projected()),
        ...(hasBefore
          ? [cell(120, m.tally_previous_seats({ year: year ?? "" }))]
          : []),
      ],
    ),
    ...rows.map((row) =>
      h(
        {
          display: "flex",
          alignItems: "center",
          height: 37,
          borderBottom: `1px solid ${RULE}`,
        },
        [
          h({ display: "flex", alignItems: "center", gap: 10, flexGrow: 1 }, [
            h({
              width: 14,
              height: 14,
              borderRadius: 2,
              backgroundColor: row.color,
              flexShrink: 0,
            }),
            line(row.label, { maxWidth: 150, fontSize: 21, fontWeight: 600 }),
          ]),
          cell(
            80,
            h(
              { display: "flex", fontSize: 19, color: MUTED },
              share(row.share),
            ),
          ),
          cell(
            110,
            h(
              { display: "flex", fontSize: 27, fontWeight: 800 },
              count(row.projected),
            ),
          ),
          ...(hasBefore
            ? [
                cell(120, [
                  h(
                    { display: "flex", fontSize: 17, color: MUTED },
                    row.before == null ? "–" : count(row.before),
                  ),
                  h(
                    {
                      display: "flex",
                      fontSize: 17,
                      fontWeight: 600,
                      color: row.before == null ? MUTED : INK,
                      minWidth: 40,
                      justifyContent: "flex-end",
                    },
                    row.before == null
                      ? ""
                      : signed(row.projected - row.before),
                  ),
                ]),
              ]
            : []),
        ],
      ),
    ),
  ]);
}

async function card(board: BoardPage) {
  const locale = getLocale();
  const zone = board.election.timeZone;
  const place =
    new Intl.DisplayNames([locale], { type: "region" }).of(
      board.election.polity.toUpperCase(),
    ) ?? board.election.polity.toUpperCase();
  const date = new Intl.DateTimeFormat(locale, {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(`${board.election.date}T12:00:00Z`));
  const clock = new Intl.DateTimeFormat(locale, {
    timeStyle: "short",
    timeZone: zone,
  });
  const zoneName =
    new Intl.DateTimeFormat(locale, { timeZone: zone, timeZoneName: "short" })
      .formatToParts(new Date(board.election.closes))
      .find((part) => part.type === "timeZoneName")?.value ?? "";
  const progress = board.progress;
  const hasCount = board.isShown && (progress?.votes ?? 0) > 0;
  const status: Status = !board.isShown
    ? "paused"
    : hasCount || isClosed(board)
      ? "live"
      : "before";
  const year =
    progress?.previousElection == null
      ? null
      : `20${progress.previousElection.split("-", 2)[1] ?? ""}`;
  const updated =
    board.asOf == null
      ? null
      : m.tally_updated({
          time: `${new Intl.DateTimeFormat(locale, {
            dateStyle: "medium",
            timeStyle: "short",
            timeZone: zone,
          }).format(new Date(board.asOf))} ${zoneName}`,
        });
  const majority = Math.floor(board.chamber.seats / 2) + 1;
  const right = hasCount
    ? [stats(board, year), table(board, year)]
    : [
        h(
          {
            display: "flex",
            fontFamily: SERIF,
            fontSize: 30,
            lineHeight: 1.3,
            color: INK,
          },
          board.isShown
            ? m.tally_waiting({
                time: `${clock.format(new Date(board.election.closes))} ${zoneName}`,
              })
            : m.tally_paused(),
        ),
        board.isShown ? stats(board, year) : null,
      ];
  const body = h({ display: "flex", flexDirection: "column", width: INNER }, [
    h({ display: "flex", flexDirection: "column", marginTop: 14, gap: 4 }, [
      line(m.tally_title({ place }), {
        fontSize: 50,
        fontWeight: 800,
        letterSpacing: "-0.02em",
        lineHeight: 1.05,
      }),
      line(`${board.chamber.name} · ${date}`, { fontSize: 23, color: MUTED }),
    ]),
    h({ display: "flex", gap: GAP, marginTop: 22, flexGrow: 1 }, [
      h(
        {
          display: "flex",
          flexDirection: "column",
          width: SIDE,
          flexShrink: 0,
        },
        [
          h(
            {
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
              paddingTop: 10,
              borderTop: `3px solid ${INK}`,
              marginBottom: 14,
            },
            [
              h(
                { display: "flex", fontSize: 18, color: MUTED },
                m.tally_projected_seats(),
              ),
              h(
                { display: "flex", fontSize: 18, color: MUTED },
                count(board.chamber.seats),
              ),
            ],
          ),
          h({ display: "flex", position: "relative" }, [
            seats(board),
            h(
              {
                display: "flex",
                position: "absolute",
                left: 0,
                right: 0,
                bottom: 6,
                justifyContent: "center",
                fontSize: 18,
                fontWeight: 600,
                color: hasCount ? INK : MUTED,
              },
              m.tally_majority({ seats: count(majority) }),
            ),
          ]),
        ],
      ),
      h(
        {
          display: "flex",
          flexDirection: "column",
          gap: hasCount ? 18 : 30,
          flexGrow: 1,
        },
        right,
      ),
    ]),
  ]);
  return {
    status,
    png: await render(header(status, [m.tally_provisional(), updated]), body),
  };
}

export const GET: RequestHandler = async ({ params }) => {
  if (!params.path.endsWith(".png")) {
    error(404);
  }
  const path = `${params.polity}/${params.path.slice(0, -4)}`;
  const board = await boardPage(path);
  if (board == null) {
    error(404);
  }
  const key = `${getLocale()}|${board.path}|${board.asOf ?? ""}|${board.isShown}|${isClosed(board)}`;
  const { png, status } = await rendered(key, async () => card(board));
  return respond(png, status);
};
