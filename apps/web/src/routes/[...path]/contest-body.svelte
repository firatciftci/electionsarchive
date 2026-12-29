<script lang="ts">
  import { browser } from "$app/env";
  import { goto } from "$app/navigation";
  import { resolve } from "$app/paths";
  import { page } from "$app/state";
  import MapIcon from "@lucide/svelte/icons/map";
  import { createQuery } from "@tanstack/svelte-query";
  import { on } from "svelte/events";
  import Disclosure from "#lib/components/disclosure.svelte";
  import { arrive, Loading, Streamed } from "#lib/components/loading/index.js";
  import Name from "#lib/components/name.svelte";
  import Standing from "#lib/components/standing.svelte";
  import Term from "#lib/components/term.svelte";
  import { Combobox } from "#lib/components/ui/combobox/index.js";
  import { Segmented } from "#lib/components/ui/segmented/index.js";
  import * as Tooltip from "#lib/components/ui/tooltip/index.js";
  import { gapNote } from "#lib/coverage.js";
  import { count, date, percent, points } from "#lib/format.js";
  import { terms } from "#lib/measure.js";
  import { near } from "#lib/near.js";
  import {
    explain,
    isDerived,
    MEASURES,
    OUTCOMES,
    VACANCIES,
  } from "#lib/outcomes.js";
  import { m } from "#lib/paraglide/messages.js";
  import { getLocale } from "#lib/paraglide/runtime.js";
  import { swatch } from "#lib/party.js";
  import { remote } from "#lib/remote.js";
  import { orpc } from "#lib/rpc.js";
  import { latest } from "#lib/settled.svelte.js";
  import { marginSafety, marginShade } from "#lib/shade.js";
  import { cn } from "#lib/utils.js";
  import {
    contingency,
    isQuestion,
    isSeated,
    verdict as lede,
    comeback as rerun,
    winners,
  } from "#lib/verdict.js";
  import type { PageData, PageServerData } from "./$types";
  import Additional from "./additional.svelte";
  import Ballot from "./ballot.svelte";
  import Changes from "./changes.svelte";
  import ContestTitle from "./contest-title.svelte";
  import Count from "./count.svelte";
  import CountingNote from "./counting-note.svelte";
  import Crowns from "./crowns.svelte";
  import ElectionRow from "./election-row.svelte";
  import Electors from "./electors.svelte";
  import Lead from "./lead.svelte";
  import Ledger from "./ledger.svelte";
  import Lists from "./lists.svelte";
  import PlaceMap from "./map.svelte";
  import Members from "./members.svelte";
  import PlaceSwitcher from "./place-switcher.svelte";
  import Places from "./places.svelte";
  import Preview from "./preview.svelte";
  import Results from "./results.svelte";
  import Road from "./road.svelte";
  import SameDay from "./same-day.svelte";
  import Seats from "./seats.svelte";
  import Series from "./series.svelte";
  import Shift from "./shift.svelte";
  import Slate from "./slate.svelte";
  import Stv from "./stv.svelte";
  import Tally from "./tally.svelte";
  import { carried, unit } from "./unit.js";
  import Wording from "./wording.svelte";

  const {
    id,
    unit: path,
    contest,
    lists,
    ballot,
    additional,
    sections,
    shapes,
    match,
    standing,
    crowned,
    sameDay,
    live,
  }: {
    id: string;
    unit: string;
    contest: Awaited<
      Extract<PageServerData, { kind: "contest" }>["body"]
    >["contest"];
    lists: Awaited<
      Extract<PageServerData, { kind: "contest" }>["body"]
    >["lists"];
    ballot: Extract<PageServerData, { kind: "contest" }>["ballot"];
    additional: Awaited<
      Extract<PageServerData, { kind: "contest" }>["body"]
    >["additional"];
    sections: Extract<PageServerData, { kind: "contest" }>["sections"];
    shapes: Extract<PageData, { kind: "contest" }>["shapes"];
    match: string;
    standing: Extract<PageServerData, { kind: "contest" }>["standing"];
    crowned: Extract<PageServerData, { kind: "contest" }>["crowned"];
    sameDay: Extract<PageServerData, { kind: "contest" }>["sameDay"];
    live: Extract<PageServerData, { kind: "contest" }>["live"];
  } = $props();

  const shaped = latest(
    (): typeof shapes => shapes,
    () => `${id}:${path}`,
  );
  const boundaries = $derived(shaped.current?.boundaries ?? []);
  const surround = $derived(shaped.current?.surround ?? null);
  const inset = $derived(shaped.current?.locator ?? null);
  const day = latest(
    (): typeof sameDay | Awaited<typeof sameDay> => sameDay,
    () => `${id}:${path}`,
  );
  const arrived = {
    rounds: latest(
      (): typeof sections.rounds => sections.rounds,
      () => `${id}:${path}`,
    ),
    handover: latest(
      (): typeof sections.handover => sections.handover,
      () => `${id}:${path}`,
    ),
    successors: latest(
      (): typeof sections.successors => sections.successors,
      () => `${id}:${path}`,
    ),
    statutes: latest(
      (): typeof sections.statutes => sections.statutes,
      () => `${id}:${path}`,
    ),
  };
  const rounds = $derived(arrived.rounds.current);
  const handover = $derived(arrived.handover.current);
  const successors = $derived(arrived.successors.current);
  const statutes = $derived(arrived.statutes.current);
  const routed = $derived(
    sections.rounds instanceof Promise || sections.cycle instanceof Promise
      ? Promise.all([sections.rounds, sections.cycle])
      : ([sections.rounds, sections.cycle] as const),
  );

  const DAY: Record<string, () => string> = {
    owner: () => "",
    governor: m.cycle_governor,
    legislature: m.cycle_legislature,
    region_legislature: m.cycle_region_legislature,
    regional_office: m.cycle_regional_office,
    region_office: m.cycle_region_office,
    national_measure: m.cycle_national_measure,
    regional_measure: m.cycle_regional_measure,
    region_measure: m.cycle_region_measure,
    local: m.same_day_local,
    local_measure: m.same_day_local_measure,
  };
  const STAGES: Record<string, () => string> = {
    live: m.stage_live,
    preliminary: m.stage_preliminary,
    official: m.stage_official,
    certified: m.stage_certified,
    court_revised: m.stage_court_revised,
    recount: m.stage_recount,
    alternative: m.stage_alternative,
    unreconciled: m.stage_unreconciled,
    secondary: m.stage_secondary,
  };
  const DEFINITIONS: Record<string, () => string> = {
    list_votes: m.term_list_votes,
    electoral_votes: m.term_electoral_votes,
    state_delegate_equivalents: m.term_state_delegate_equivalents,
    caucus_delegates: m.term_caucus_delegates,
    pledged_delegates: m.term_pledged_delegates,
    automatic_delegates: m.term_automatic_delegates,
    delegation: m.term_delegation,
    live: m.term_stage_live,
    preliminary: m.term_stage_preliminary,
    official: m.term_stage_official,
    certified: m.term_stage_certified,
    court_revised: m.term_stage_court_revised,
    recount: m.term_stage_recount,
    alternative: m.term_stage_alternative,
    unreconciled: m.term_stage_unreconciled,
    secondary: m.term_stage_secondary,
  };
  const DECLARED: Record<string, () => string> = {
    tacit: m.declared_tacit,
    show_of_hands: m.declared_show_of_hands,
    appointed: m.declared_appointed,
    counted: m.declared_counted,
  };
  const STATUSES: Record<string, () => string> = {
    superseded: m.status_superseded,
    annulled: m.status_annulled,
    withdrawn: m.status_withdrawn,
  };
  const ROUND_CELLS = 120;
  const METHODS = {
    primary: m.delegates_primary,
    caucus: m.delegates_caucus,
    convention: m.delegates_convention,
    unbound: m.delegates_unbound,
  };
  const SOURCES = {
    ballot: m.delegates_first_ballot,
    pledged: m.delegates_pledged,
    declared: m.delegates_declared,
  };
  const SEATS: Record<string, () => string> = {
    office: m.col_electors,
    elector_slate: m.col_electors,
    delegate_allocation: m.col_delegates,
  };

  const single = $derived.by(() => {
    if (contest.chamber?.link == null) {
      return null;
    }
    const winners = contest.chamber.parties.filter((party) => party.here > 0);
    const [winner] = winners;
    if (winners.length !== 1 || winner?.here !== 1) {
      return null;
    }
    let total = 0;
    for (const party of contest.chamber.parties) {
      total += party.seats;
    }
    return {
      winner,
      party:
        /^(?:party:)?([0-9a-f]{8}-[0-9a-f-]{27})$/.exec(winner.key)?.[1] ??
        null,
      total: contest.chamber.size ?? total,
      link: contest.chamber.link,
    };
  });
  const chamber = $derived(single == null ? contest.chamber : null);
  const seatsPlace = $derived(
    contest.kind === "list_allocation" &&
      contest.children.length === 0 &&
      contest.name.includes(", ")
      ? contest.name.replace(/^.+?, /u, "")
      : (chamber?.places[chamber.here ?? -1]?.name ?? contest.scope.name),
  );

  const origins = $derived.by(() => {
    const list = contest.origins ?? [];
    const year = contest.series.find((entry) => entry.current)?.year;
    if (
      list.length === 0 ||
      year == null ||
      statutes == null ||
      list.every((origin) =>
        statutes.some((link) => !link.isNext && link.name === origin.name),
      )
    ) {
      return [];
    }
    const [only] = list;
    if (
      list.length === 1 &&
      only != null &&
      only.share >= 0.9 &&
      only.first != null &&
      only.year != null &&
      only.first < only.year
    ) {
      const [before = "", after = ""] = m
        .origins_one({ year, seat: "\u0001", from: only.first, to: only.year })
        .split("\u0001");
      return [
        { text: before, path: null },
        { text: only.name, path: only.path },
        { text: after, path: null },
      ];
    }
    const [before = "", after = ""] = m
      .origins_many({ year, seats: "\u0001" })
      .split("\u0001");
    const parts = new Intl.ListFormat(getLocale(), {
      type: "conjunction",
    }).formatToParts(list.map((_, index) => String(index)));
    return [
      { text: before, path: null },
      ...parts.flatMap((part) => {
        const origin =
          part.type === "element" ? list[Number(part.value)] : undefined;
        if (origin == null) {
          return [{ text: part.value, path: null }];
        }
        const [head = "", tail = ""] = m
          .origins_item({ name: "\u0001", share: percent(origin.share, 0) })
          .split("\u0001");
        return [
          { text: head, path: null },
          { text: origin.name, path: origin.path },
          { text: tail, path: null },
        ];
      }),
      { text: after, path: null },
    ];
  });

  const heirs = $derived.by(() => {
    if (
      successors == null ||
      statutes == null ||
      successors.places.every((place) =>
        statutes.some((link) => link.isNext && link.name === place.name),
      )
    ) {
      return [];
    }
    const [only] = successors.places;
    if (successors.places.length === 1 && only != null && only.share >= 0.9) {
      const [before = "", after = ""] = (
        successors.method === "population"
          ? m.successors_one_population
          : m.successors_one
      )({ year: successors.year, seat: "\u0001" }).split("\u0001");
      return [
        { text: before, path: null },
        { text: only.name, path: only.path },
        { text: after, path: null },
      ];
    }
    const [before = "", after = ""] = (
      successors.method === "population"
        ? m.successors_many_population
        : m.successors_many
    )({ year: successors.year, seats: "\u0001" }).split("\u0001");
    const parts = new Intl.ListFormat(getLocale(), {
      type: "conjunction",
    }).formatToParts(successors.places.map((_, index) => String(index)));
    return [
      { text: before, path: null },
      ...parts.flatMap((part) => {
        const place =
          part.type === "element"
            ? successors.places[Number(part.value)]
            : undefined;
        if (place == null) {
          return [{ text: part.value, path: null }];
        }
        const [head = "", tail = ""] = m
          .origins_item({ name: "\u0001", share: percent(place.share, 0) })
          .split("\u0001");
        return [
          { text: head, path: null },
          { text: place.name, path: place.path },
          { text: tail, path: null },
        ];
      }),
      { text: after, path: null },
    ];
  });

  let filter = $state<{ at: string; value: number | string | null }>({
    at: "",
    value: null,
  });

  let focus = $state<number | null>(null);

  const here = $derived(page.url.pathname.slice(1));
  const upward = $derived.by(() => {
    const parent = contest.scope.trail.at(-2);
    return parent?.path == null
      ? null
      : { name: parent.name, path: parent.path };
  });
  const grouped = $derived.by(() => {
    const legend = contest.places?.legend ?? [];
    if (
      !(contest.places?.rows ?? []).some((row) =>
        legend[row.leader ?? -1]?.key.startsWith("kind:others"),
      )
    ) {
      return null;
    }
    const keys = new Set(legend.map((item) => item.key));
    const people = new Set(legend.map((item) => item.person));
    const absent = contest.rows.filter(
      (row) =>
        row.current != null &&
        !row.key.startsWith("kind:") &&
        !keys.has(row.key) &&
        !people.has(row.current.person),
    );
    let total = 0;
    for (const row of absent) {
      total += row.current?.votes ?? 0;
    }
    const top = absent.toSorted(
      (a, b) => (b.current?.votes ?? 0) - (a.current?.votes ?? 0),
    )[0];
    return top?.current == null || top.current.votes < total * 0.9 ? null : top;
  });
  const cast = $derived.by(() => {
    let sum = 0;
    for (const row of contest.channels ?? []) {
      sum += row.votes;
    }
    return sum;
  });
  const CHANNEL_LABELS: Record<
    NonNullable<typeof contest.channels>[number]["code"],
    () => string
  > = {
    all: m.channel_all,
    election_day: m.channel_election_day,
    early: m.channel_early,
    postal: m.channel_postal,
    abroad: m.channel_abroad,
    provisional: m.channel_provisional,
    mobile: m.channel_mobile,
    prison: m.channel_prison,
    customs: m.channel_customs,
    special_rules: m.channel_special_rules,
  };
  const placed = $derived(
    contest.places == null ||
      (contest.places.rows.length > 0 &&
        contest.places.rows.every((row) => row.valid === 0))
      ? null
      : grouped == null
        ? contest.places
        : {
            ...contest.places,
            legend: contest.places.legend.map((item) =>
              item.key.startsWith("kind:others")
                ? {
                    ...item,
                    label: m.places_others_with({ name: grouped.label }),
                    color: grouped.color,
                    person: grouped.current?.person ?? null,
                    party: grouped.current?.party ?? null,
                  }
                : item,
            ),
          },
  );
  const charted = $derived(
    placed == null ||
      placed.rows.every(
        (row) => row.valid > 0 || row.delegates?.first[0] == null,
      )
      ? placed
      : {
          ...placed,
          rows: placed.rows.map((row) =>
            row.valid > 0
              ? row
              : { ...row, leader: row.delegates?.first[0]?.[0] ?? row.leader },
          ),
        },
  );
  const drawn = $derived.by(() => {
    const places = placed;
    const level = boundaries.find((entry) => entry.scheme === places?.level);
    const own = boundaries.find(
      (entry) => entry.k != null && entry.scheme !== places?.level,
    );
    const inner = boundaries.find(
      (entry) =>
        entry.k == null &&
        entry.scheme !== places?.level &&
        entry.tiles != null,
    );
    const districts = places?.districts ?? [];
    const noun = places?.levels.find(
      (entry) => entry.code === places.level,
    )?.noun;
    return level?.tiles == null || own?.frame == null
      ? null
      : {
          tiles: level.tiles,
          own:
            own.tiles == null || own.k == null
              ? null
              : { tiles: own.tiles, k: own.k, parted: own.parted ?? null },
          nested:
            inner?.tiles == null || districts.length === 0
              ? null
              : { tiles: inner.tiles, ks: districts.map((row) => row.k) },
          frame: own.frame,
          blank: level.blank,
          outlying: level.outlying ?? null,
          parted: level.parted ?? null,
          approximate: level.approximate,
          noun: noun ?? level.noun,
          sources: [
            ...new Set(
              [...level.sources, ...own.sources].flatMap((source) =>
                source.attribution == null
                  ? [source.publisher]
                  : [source.publisher, source.attribution],
              ),
            ),
          ],
        };
  });
  const around = $derived.by(() => {
    const siblings = contest.scope.trail.at(-1)?.siblings;
    if (siblings == null) {
      return null;
    }
    return async () => {
      const found = await orpc.contests.places.call({
        id: siblings.contest,
        unit: siblings.unit ?? undefined,
        by: siblings.level,
      });
      const rows = (found?.rows ?? []).flatMap((row) =>
        row.path == null ? [] : [{ k: row.k, name: row.name, path: row.path }],
      );
      const own = drawn?.own?.k;
      const adjacent = new Set(
        own == null || rows.length === 0
          ? []
          : await orpc.contests.adjacent.call({
              id: siblings.contest,
              k: own,
              ks: rows.map((row) => row.k),
            }),
      );
      return rows.map((row) => ({ ...row, isAdjacent: adjacent.has(row.k) }));
    };
  });
  const locating = $derived.by(() => {
    const own = boundaries.find(
      (entry) => entry.k != null && entry.frame != null,
    );
    const places = inset ?? surround?.places ?? null;
    const tiles =
      own?.tiles ??
      surround?.bounds.find(
        (entry) => entry.scheme === own?.scheme && entry.tiles != null,
      )?.tiles;
    if (
      drawn != null ||
      places == null ||
      own == null ||
      tiles == null ||
      own.frame == null ||
      own.k == null ||
      places.rows.every((row) => row.k === own.k)
    ) {
      return null;
    }
    const legend = places.legend;
    const parent = surround?.bounds.find(
      (entry) => entry.k != null && entry.frame != null,
    );
    return {
      places,
      tiles,
      own: { tiles, k: own.k, parted: own.parted ?? null },
      parted: own.parted ?? null,
      frame: own.frame,
      limit: parent?.frame ?? {
        west: own.frame.west - (own.frame.east - own.frame.west) * 1.5,
        south: own.frame.south - (own.frame.north - own.frame.south) * 1.5,
        east: own.frame.east + (own.frame.east - own.frame.west) * 1.5,
        north: own.frame.north + (own.frame.north - own.frame.south) * 1.5,
      },
      approximate: own.approximate,
      noun: own.noun,
      sources: [
        ...new Set(
          own.sources.flatMap((source) =>
            source.attribution == null
              ? [source.publisher]
              : [source.publisher, source.attribution],
          ),
        ),
      ],
      colors: legend.map((item) => swatch(item.color, item.key)),
      names: legend.map((item) =>
        item.person == null ? (item.short ?? item.label) : item.label,
      ),
    };
  });
  const isMapped = $derived(
    (drawn != null && placed != null) || locating != null,
  );
  const unmapped = $derived.by(() => {
    const total = placed?.total ?? contest.current?.valid ?? 0;
    let mapped = 0;
    for (const row of placed?.rows ?? []) {
      mapped += row.valid;
    }
    return total > 0 ? (total - mapped) / total : 0;
  });
  const isPooled = $derived.by(() => {
    const legend = placed?.legend ?? [];
    if (!legend.some((item) => item.key === "kind:write_in")) {
      return false;
    }
    const keys = new Set(legend.map((item) => item.key));
    const missing = contest.rows.filter(
      (row) =>
        (row.current?.votes ?? 0) > 0 &&
        !row.key.startsWith("kind:") &&
        !keys.has(row.key),
    );
    return (
      missing.length > 0 &&
      (legend.length === 1 ||
        missing.every((row) => row.current?.isWriteIn === true))
    );
  });
  const titles = $derived(
    placed?.legend.map((item) =>
      item.person == null ? (item.short ?? item.label) : item.label,
    ) ?? [],
  );
  const tones = $derived(
    placed?.legend.map((item) => swatch(item.color, item.key)) ?? [],
  );
  const ladder = $derived.by(() => {
    const places = placed;
    const ranked = contest.electors?.rows ?? [];
    const rows = [...(places?.rows ?? []), ...(places?.districts ?? [])];
    const sides = ranked
      .slice(0, 2)
      .toSorted((a, b) => (a.lean ?? 1e9) - (b.lean ?? 1e9));
    const rungs = rows.flatMap((row) => {
      const item = places?.legend[row.leader ?? -1];
      const margin = row.margin ?? 0;
      return row.seats == null || item == null
        ? []
        : [
            {
              k: row.k,
              name: row.name,
              path: row.path,
              seats: row.seats,
              side: sides.findIndex((side) => side.person === item.person),
              leader: titles[row.leader ?? -1] ?? "",
              margin,
              color: marginShade(
                tones[row.leader ?? -1] ?? "var(--muted-foreground)",
                marginSafety(margin),
              ),
            },
          ];
    });
    let isMatched = sides.length === 2 && rungs.length === rows.length;
    for (const [index, side] of sides.entries()) {
      let won = 0;
      for (const rung of rungs) {
        if (rung.side === index) {
          won += rung.seats;
        }
      }
      isMatched &&= side.person != null && won === side.votes;
    }
    return !isMatched
      ? null
      : [
          ...rungs
            .filter((rung) => rung.side === 0)
            .toSorted((a, b) => b.margin - a.margin),
          ...rungs.filter((rung) => rung.side === -1),
          ...rungs
            .filter((rung) => rung.side === 1)
            .toSorted((a, b) => a.margin - b.margin),
        ];
  });
  const levels = $derived(
    placed?.levels.map((level) => {
      const query = new URLSearchParams({
        ...Object.fromEntries(page.url.searchParams),
        by: level.code,
      })
        .toString()
        .replaceAll("%2F", "/");
      return {
        code: level.code,
        label: level.noun.charAt(0).toUpperCase() + level.noun.slice(1),
        count: level.count,
        path: here,
        query,
        isCurrent: level.code === placed.level,
      };
    }) ?? [],
  );
  const isTally = $derived(contest.current?.isTally === true);
  const keyed = $derived.by(() => {
    const named = (placed?.rows ?? []).filter(
      (row) => row.leader != null && row.valid > 0,
    );
    const head = `${named[0]?.name.split(", ")[0] ?? ""}, `;
    const isShared =
      named.length > 1 && named.every((row) => row.name.startsWith(head));
    const rows = isShared
      ? named.map((row) => ({ ...row, name: row.name.slice(head.length) }))
      : named;
    if (rows.length < 6) {
      return [];
    }
    const median =
      Float64Array.from(rows, (row) => row.valid).sort()[
        Math.floor(rows.length / 2)
      ] ?? 0;
    const best = (
      pool: typeof rows,
      size: number,
      compare: (a: (typeof rows)[number], b: (typeof rows)[number]) => number,
    ) => {
      const kept: typeof rows = [];
      for (const row of pool) {
        const last = kept.at(-1);
        if (kept.length === size && last != null && compare(row, last) >= 0) {
          continue;
        }
        const at = kept.findIndex((other) => compare(row, other) < 0);
        kept.splice(at === -1 ? kept.length : at, 0, row);
        kept.length = Math.min(kept.length, size);
      }
      return kept;
    };
    const sizable = rows.filter((row) => row.valid >= median / 10);
    const largest = {
      label: m.key_largest(),
      rows: best(rows, 3, (a, b) => b.valid - a.valid),
      value: (row: (typeof rows)[number]) => count(row.valid),
    };
    if (titles.length < 2) {
      return [largest];
    }
    return [
      {
        label: m.key_closest(),
        rows: best(sizable, 3, (a, b) => (a.margin ?? 0) - (b.margin ?? 0)),
        value: (row: (typeof rows)[number]) =>
          isTally
            ? row.shares
                .toSorted((x, y) => y - x)
                .slice(0, 2)
                .map((share) => count(Math.round(share * row.valid)))
                .join("–")
            : points(row.margin ?? 0),
      },
      largest,
      ...[0, 1]
        .filter((index) => titles[index] != null)
        .map((index) => ({
          label: m.key_strongest({ name: titles[index] ?? "" }),
          rows: best(sizable, 1, (a, b) =>
            isTally
              ? (b.shares[index] ?? 0) * b.valid -
                (a.shares[index] ?? 0) * a.valid
              : (b.shares[index] ?? 0) - (a.shares[index] ?? 0),
          ),
          value: (row: (typeof rows)[number]) =>
            isTally
              ? count(Math.round((row.shares[index] ?? 0) * row.valid))
              : percent(row.shares[index] ?? 0),
        })),
    ];
  });
  const only = $derived(filter.at === page.url.href ? filter.value : null);
  const sets = $derived(
    contest.sets.filter(
      (set, index) =>
        contest.sets.findIndex(
          (other) =>
            other.stage === set.stage &&
            other.status === set.status &&
            (contest.current != null || other.isDefault === set.isDefault) &&
            other.source.publisher === set.source.publisher &&
            other.source.title === set.source.title,
        ) === index,
    ),
  );
  const drilled = $derived(contest.scope.noun != null);
  const tabled = $derived(
    lists != null && additional == null && !drilled
      ? contest.rows.filter(
          (row) =>
            row.current?.person == null &&
            !row.key.startsWith("kind:candidate:"),
        )
      : contest.rows,
  );
  const heading = $derived(
    drilled && contest.scope.abroad != null
      ? m.scope_abroad_title({ place: contest.scope.name })
      : contest.scope.name,
  );
  const isLater = $derived(
    contest.count != null &&
      contest.count.stv == null &&
      contest.count.round > 1,
  );
  const counted = $derived(
    (contest.count?.stv != null && contest.count.round === 1) ||
      (contest.isStv && contest.count == null)
      ? m.stv_first()
      : isLater && contest.count != null
        ? contest.count.round === contest.count.last
          ? m.stat_final_round()
          : m.stat_round_votes({ round: contest.count.round })
        : MEASURES[contest.current?.measure ?? ""]?.(),
  );
  const question = $derived(isQuestion(contest));
  const seated = $derived(
    isSeated(contest) ||
      (contest.kind in SEATS &&
        contest.rows.filter((row) => (row.current?.seats ?? 0) > 0).length > 1),
  );
  let areOthersWanted = $state(false);
  const others = createQuery(() => ({
    ...remote<typeof contest.targets>(contest.others ?? ""),
    enabled: browser && areOthersWanted && contest.others != null,
  }));
  const targets = $derived(others.data ?? contest.targets);
  const warmTargets = (element: HTMLElement) => {
    const offs = (["pointerenter", "pointerdown", "focusin"] as const).map(
      (type) => on(element, type, () => (areOthersWanted = true)),
    );
    return () => {
      for (const off of offs) {
        off();
      }
    };
  };
  let isCountNear = $state(false);
  const isCountLong = $derived(
    contest.count != null &&
      contest.count.rows.length * contest.count.last >= ROUND_CELLS,
  );
  const phrases = $derived.by(() => {
    const mine = contest.name.replace(/^\d{4}\s+/u, "").split(" ");
    return new Map(
      targets.map((target) => {
        const theirs = target.label.replace(/^\d{4}\s+/u, "").split(" ");
        const shared = Math.min(mine.length, theirs.length);
        let start = 0;
        while (start < shared && mine[start] === theirs[start]) {
          start += 1;
        }
        let end = 0;
        while (
          end < shared - start &&
          mine.at(-1 - end) === theirs.at(-1 - end)
        ) {
          end += 1;
        }
        const phrase = theirs.slice(start, theirs.length - end).join(" ");
        return [target.value, { phrase, whole: theirs.join(" ") }] as const;
      }),
    );
  });
  const span = $derived.by(() => {
    const target = contest.target;
    const own = contest.election;
    if (
      target?.date == null ||
      target.year == null ||
      own.date == null ||
      own.year == null
    ) {
      return null;
    }
    const race = contest.comparison.notes.some(
      (note) => note.code === "different_race",
    )
      ? (phrases.get(target.path ?? "")?.phrase ?? "")
      : "";
    const label = (date: string, year: number) =>
      target.year === own.year
        ? new Intl.DateTimeFormat(getLocale(), {
            month: "short",
            year: "numeric",
            timeZone: "UTC",
          }).format(new Date(`${date}T00:00:00Z`))
        : String(year);
    const mine = label(own.date, own.year);
    const theirs = label(target.date, target.year);
    const forward = target.date > own.date;
    return {
      from: forward ? mine : theirs,
      to: forward ? theirs : mine,
      forward,
      race: race === "" ? null : race,
    };
  });
  const change = $derived.by(() => {
    if (span == null || contest.chamber == null) {
      return null;
    }
    const moves = contest.rows.flatMap((row) => {
      const before = span.forward ? row.current : row.earlier;
      const after = span.forward ? row.earlier : row.current;
      return before?.seats == null
        ? []
        : [[row.key, (after?.seats ?? 0) - before.seats] as const];
    });
    return moves.length === 0 ? null : Object.fromEntries(moves);
  });
  const members = $derived(winners(contest));
  const lead = $derived.by(() => {
    if (members != null) {
      const last = members
        .map((row) => row.current?.share ?? 0)
        .toSorted((a, b) => a - b)[0];
      const loser = contest.rows
        .filter(
          (row) =>
            row.current != null &&
            !row.key.startsWith("kind:") &&
            !members.includes(row),
        )
        .toSorted(
          (a, b) => (b.current?.share ?? 0) - (a.current?.share ?? 0),
        )[0];
      const row = members.find((member) => member.current?.share === last);
      return contest.isStv || row == null || loser?.current == null
        ? null
        : {
            row,
            margin: (last ?? 0) - loser.current.share,
            votes: (row.current?.votes ?? 0) - loser.current.votes,
          };
    }
    const [top, next] = contest.rows
      .filter((row) => row.current != null && !row.key.startsWith("kind:"))
      .toSorted((a, b) => (b.current?.share ?? 0) - (a.current?.share ?? 0));
    return top == null || next == null
      ? null
      : {
          row: top,
          margin: (top.current?.share ?? 0) - (next.current?.share ?? 0),
          votes: (top.current?.votes ?? 0) - (next.current?.votes ?? 0),
        };
  });
  const footnotes = $derived(
    Map.groupBy(
      [
        ...contest.rows.flatMap((row) =>
          row.current?.outcome == null ||
          row.current.note == null ||
          isDerived(row.current.note)
            ? []
            : [{ label: row.label, note: row.current.note }],
        ),
        ...(contest.current == null ? (contest.declared?.rows ?? []) : [])
          .filter((row) => row.note != null && !isDerived(row.note))
          .map((row) => ({ label: row.label, note: row.note ?? "" })),
      ],
      (row) => row.note,
    )
      .entries()
      .map(([note, rows]) =>
        question
          ? note
          : m.outcome_note({
              names: new Intl.ListFormat(getLocale(), {
                type: "conjunction",
              }).format(rows.map((row) => row.label)),
              note,
            }),
      )
      .toArray()
      .concat(
        contest.contingent == null ? [] : [contingency(contest.contingent)],
        contest.partial == null
          ? []
          : [m.race_partial_counties(contest.partial)],
      ),
  );
  const verdict = $derived(lede(contest));
  const held = $derived.by(() => {
    if (!arrived.handover.isReady) {
      return null;
    }
    if (handover == null || contest.current == null) {
      const won = contest.rows
        .filter((row) => (row.current?.seats ?? 0) > 0)
        .toSorted((a, b) => (b.current?.seats ?? 0) - (a.current?.seats ?? 0));
      return contest.kind === "list_allocation" && won.length > 1
        ? m.change_seats_list({
            changes: new Intl.ListFormat(getLocale(), {
              style: "long",
              type: "conjunction",
            }).format(
              won.map((row) =>
                m.change_seats_count({
                  party: row.short ?? row.label,
                  count: count(row.current?.seats ?? 0),
                }),
              ),
            ),
          })
        : null;
    }
    if (handover.seats != null) {
      const label = (party: { label: string; short: string | null } | null) =>
        party?.short ?? party?.label ?? m.seats_independents();
      return `${(handover.seats.some((seat) => seat.change != null)
        ? m.change_seats_list
        : m.change_seats)({
        changes: new Intl.ListFormat(getLocale(), {
          style: "long",
          type: "conjunction",
        }).format(
          handover.seats.map((seat) =>
            seat.change != null
              ? m.change_seats_net({
                  party: label(seat.party),
                  count: count(seat.count),
                  change:
                    seat.change === 0
                      ? "±0"
                      : `${seat.change > 0 ? "+" : "−"}${count(Math.abs(seat.change))}`,
                })
              : seat.isGain
                ? seat.count > 1
                  ? m.change_seats_gain({
                      to: label(seat.party),
                      from: label(seat.from),
                      count: count(seat.count),
                    })
                  : m.gains_seat({
                      to: label(seat.party),
                      from: label(seat.from),
                    })
                : seat.count > 1
                  ? m.change_seats_hold({
                      party: label(seat.party),
                      count: count(seat.count),
                    })
                  : m.byes_hold({ party: label(seat.party) }),
          ),
        ),
      })}${handover.basis === "same" ? "" : "*"}`;
    }
    const [top, next] = contest.rows
      .filter((row) => row.current != null && !row.key.startsWith("kind:"))
      .toSorted((a, b) => (b.current?.votes ?? 0) - (a.current?.votes ?? 0));
    const label =
      handover.party?.short ?? handover.party?.label ?? m.seats_independents();
    const from =
      handover.from?.short ?? handover.from?.label ?? m.seats_independents();
    const majority =
      top?.current != null && next?.current != null && top.current.votes > 0
        ? count(top.current.votes - next.current.votes)
        : null;
    const [gain, hold, allied, other, caucused] =
      handover.lead === "margin"
        ? [
            m.change_gain_margin,
            m.change_hold_margin,
            m.change_allied_margin,
            m.change_other_margin,
            m.change_caucus_margin,
          ]
        : [
            m.change_gain,
            m.change_hold,
            m.change_allied,
            m.change_other,
            m.change_caucus,
          ];
    const party = handover.alliance ?? label;
    const mark = handover.basis === "same" ? "" : "*";
    if (handover.alliance != null) {
      return `${majority == null ? m.change_allied_bare({ party, label }) : allied({ party, label, majority })}${mark}`;
    }
    const caucus = handover.caucus;
    if (caucus?.isHold === true) {
      const side = caucus.short ?? caucus.label;
      return `${majority == null ? m.change_caucus_bare({ party: side, from, label }) : caucused({ party: side, from, label, majority })}${mark}`;
    }
    const joins =
      caucus == null
        ? ""
        : ` ${m.change_caucus_joins({ party: caucus.label })}`;
    return `${
      majority == null
        ? handover.isGain
          ? m.change_gain_bare({ party, from })
          : handover.isOther
            ? m.change_other_bare({ party, from })
            : m.change_hold_bare({ party })
        : handover.isGain
          ? gain({ party, from, majority })
          : handover.isOther
            ? other({ party, from, majority })
            : hold({ party, majority })
    }${mark}${joins}`;
  });
  const vacancy = $derived(
    handover?.vacated == null ||
      contest.notes.some((note) => note.body.startsWith("By-election held"))
      ? null
      : (VACANCIES[handover.vacated.via ?? ""] ?? m.byes_reason_none)({
          name: handover.vacated.name,
        }),
  );
  const comeback = $derived(rounds == null ? null : rerun(contest, rounds));
  const items = $derived.by(() => {
    const winners = new Map(
      contest.series.map((entry) => [entry.date, entry.winner]),
    );
    const day = new Intl.DateTimeFormat(getLocale(), {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    });
    const dated = new Intl.DateTimeFormat(getLocale(), {
      dateStyle: "medium",
      timeZone: "UTC",
    });
    return [
      {
        value: "none",
        label: m.compare_none(),
        year: null,
        phrase: "",
        when: "",
        winner: null,
        annulled: false,
      },
      ...targets
        .toSorted((a, b) => Number(b.series) - Number(a.series))
        .map((target) => {
          const winner = target.series
            ? (winners.get(target.detail) ?? null)
            : null;
          const words = phrases.get(target.value);
          return {
            value: target.value,
            label: target.label,
            year: target.year?.toString() ?? null,
            phrase:
              target.series || words == null || words.phrase === ""
                ? (words?.whole ?? target.label)
                : words.phrase,
            when:
              target.detail == null
                ? ""
                : (target.detail.startsWith(`${target.year}`)
                    ? day
                    : dated
                  ).format(new Date(`${target.detail}T00:00:00Z`)),
            winner,
            annulled: target.annulled,
            group: target.series ? m.compare_series() : m.compare_other(),
            keywords: [target.detail ?? "", winner?.label ?? ""],
          };
        }),
    ];
  });
  const matches = $derived(
    [
      {
        value: "party",
        label: m.match_party(),
        detail: m.match_party_detail(),
      },
      {
        value: "person",
        label: m.match_person(),
        detail: m.match_person_detail(),
      },
      {
        value: "family",
        label: m.match_family(),
        detail: m.match_family_detail(),
      },
    ].map((option) => ({
      ...option,
      query: new URLSearchParams({
        ...Object.fromEntries(page.url.searchParams),
        match: option.value,
      })
        .toString()
        .replaceAll("%2F", "/"),
    })),
  );
  const grouping = $derived(
    page.url.searchParams.get("group") === "alliance" ? "alliance" : "option",
  );
  const groupings = $derived(
    [
      {
        value: "option",
        label: m.group_option(),
        detail: m.group_option_detail(),
      },
      {
        value: "alliance",
        label: m.group_alliance(),
        detail: m.group_alliance_detail(),
      },
    ].map((option) => {
      const text = new URLSearchParams([
        ...[...page.url.searchParams].filter(([key]) => key !== "group"),
        ...(option.value === "alliance" ? [["group", "alliance"]] : []),
      ])
        .toString()
        .replaceAll("%2F", "/");
      return {
        ...option,
        suffix: text === "" ? ("" as const) : (`?${text}` as const),
      };
    }),
  );
  const matchOptions = $derived(
    matches.map((option) => ({
      value: option.value,
      label: option.label,
      tip: option.detail,
      href: resolve(`/[...path]?${option.query}`, { path: here }),
    })),
  );
  const groupingOptions = $derived(
    groupings.map((option) => ({
      value: option.value,
      label: option.label,
      tip: option.detail,
      href: resolve(`/[...path]${option.suffix}`, { path: here }),
    })),
  );
  const below = $derived.by(() => {
    const places = placed;
    const level = places?.levels.find((entry) => entry.code === places.level);
    return places == null ||
      level == null ||
      places.rows.every((row) => row.path == null)
      ? null
      : { places, noun: level.noun };
  });
  const previous = $derived(
    contest.targets.find((target) => target.previous) ?? null,
  );
  const isPrevious = $derived(
    previous != null && contest.target?.path === previous.value,
  );
  const toggled = $derived.by(() => {
    const text = new URLSearchParams([
      ...[...page.url.searchParams].filter(([key]) => key !== "vs"),
      ...(isPrevious ? [] : [["vs", "previous"]]),
    ])
      .toString()
      .replaceAll("%2F", "/");
    return text === "" ? ("" as const) : (`?${text}` as const);
  });
  const publishers = $derived([
    ...new Set(contest.current?.sets.map((set) => set.source.publisher) ?? []),
  ]);
  const tier = (set: (typeof contest.sets)[number]) =>
    set.unreconciled != null
      ? "unreconciled"
      : set.source.kind === "community"
        ? "secondary"
        : set.stage;
  const secondary = $derived(
    contest.current?.sets.some((set) => tier(set) === "secondary") ?? false,
  );
  const unreconciled = $derived(
    (placed?.unreconciled ?? []).map((flag) =>
      flag.reason === "no official total" || flag.official == null
        ? {
            lead: null,
            body: m.places_unreconciled_missing({ publisher: flag.publisher }),
          }
        : {
            lead: m.places_unreconciled_lead({ publisher: flag.publisher }),
            body: [
              ...(flag.reason === "overcounted" || flag.drifted.length === 0
                ? [
                    m.places_unreconciled_overcounted({
                      counted: count(flag.counted),
                      official: count(flag.official),
                    }),
                  ]
                : flag.drifted.map((drift) =>
                    m.places_unreconciled_drifted({
                      party: drift.party,
                      counted: count(drift.counted),
                      official: count(drift.official),
                    }),
                  )),
              m.places_unreconciled_official(),
            ].join(" "),
          },
    ),
  );
  const known = createQuery(() =>
    orpc.coverage.known.queryOptions({ input: { id } }),
  );
  const captions = $derived([
    ...new Set(
      contest.current?.sets.map((set) =>
        set.source.kind !== "official_body" &&
        ["live", "preliminary", "official", "certified", "recount"].includes(
          tier(set),
        )
          ? m.sources_caption_compiled({
              stage: STAGES[tier(set)]?.() ?? set.stage,
              publisher: set.source.publisher,
            })
          : m.sources_caption({
              stage: STAGES[tier(set)]?.() ?? set.stage,
              publisher: set.source.publisher,
            }),
      ) ?? [],
    ),
  ]);
  const notes = $derived([
    ...contest.comparison.notes
      .filter(
        (note) =>
          span == null ||
          (note.code !== "different_race" && note.code !== "redrawn"),
      )
      .map((note) => {
        if (note.code === "partial") {
          const value = percent(Number(note.value));
          return note.side === "target"
            ? m.note_partial_target({ percent: value })
            : m.note_partial_current({ percent: value });
        }
        if (note.code === "redrawn") {
          return m.note_redrawn({
            from: span?.from ?? "",
            to: span?.to ?? "",
            percent: percent(Number(note.value) / 100),
          });
        }
        if (note.code === "alternative") {
          const publisher = note.value ?? "";
          return note.side === "target"
            ? m.note_alternative_target({ publisher })
            : m.note_alternative_current({ publisher });
        }
        if (note.code === "channels") {
          const methods = (note.value ?? "")
            .split(",")
            .map((code) =>
              (
                CHANNEL_LABELS[code as keyof typeof CHANNEL_LABELS] ??
                m.channel_all
              )(),
            )
            .join(", ");
          return note.side === "target"
            ? m.note_channels_target({ methods })
            : m.note_channels_current({ methods });
        }
        return {
          no_target: m.note_no_target,
          not_covered: m.note_not_covered,
          different_race: m.note_different_race,
          annulled: m.note_annulled,
        }[note.code]();
      }),
    ...contest.notes.map((note) => note.body),
  ]);
  const citations = $derived(
    contest.citations.filter((citation) =>
      contest.sets.every(
        ({ source }) =>
          (citation.url == null || citation.url !== source.url) &&
          (citation.title !== source.title ||
            citation.publisher !== source.publisher),
      ),
    ),
  );
  const checks = $derived(
    contest.checks.map((check) => ({
      code: check.code,
      summary:
        check.code === "accounting.turnout"
          ? m.checks_turnout({ count: check.units.length })
          : m.checks_votes_valid({ count: check.units.length }),
      units: check.units.map((unit) =>
        check.code === "accounting.turnout"
          ? m.check_turnout_unit({
              name: unit.name,
              ballots: count(unit.details.ballots_cast ?? 0),
              registered: count(unit.details.registered ?? 0),
            })
          : m.check_votes_valid_unit({
              name: unit.name,
              votes: count(unit.details.votes ?? 0),
              valid: count(unit.details.valid ?? 0),
            }),
      ),
    })),
  );
</script>

<header
  class="col-span-12 grid gap-x-8 gap-y-3 bg-card px-3.5 pbs-4 pbe-3.5 md:grid-cols-[minmax(0,1fr)_auto] md:items-end"
>
  <div class="col-start-1 row-start-1 grid gap-1.5 min-inline-0 md:row-span-2">
    <ContestTitle head={contest} incumbency={contest.incumbency} />
    {#if verdict != null}
      <p
        class="mbs-1 font-serif text-[clamp(1.0625rem,1.5vw,1.25rem)]/snug text-pretty max-inline-[60ch]"
      >
        {[held, verdict, comeback, vacancy]
          .filter((part) => part != null)
          .join(" ")}
      </p>
    {/if}
    {#if question && contest.rule != null}
      <p
        class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch]"
      >
        {terms(contest.rule).join(". ")}.
      </p>
    {/if}
    {#if held != null && handover != null && handover.basis !== "same"}
      <p
        class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch]"
      >
        * {(handover.basis === "notional"
          ? m.change_note_notional
          : handover.basis === "area"
            ? m.change_note_area
            : m.change_note_name)({ year: String(handover.since) })}
        {#if handover.basis === "notional"}{:else if handover.prior.path != null}
          <a
            class="underline decoration-border underline-offset-4 hover:decoration-foreground"
            href={resolve("/[...path]", { path: handover.prior.path })}
            >{handover.prior.name}</a
          >.{:else}{handover.prior.name}.{/if}
      </p>
    {/if}
    {#each footnotes as line (line)}
      <p
        class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch]"
      >
        {line}
      </p>
    {/each}
    {#if contest.wording.length > 0}
      <Wording wording={contest.wording} />
    {/if}
  </div>
  {#if contest.series.length > 1}
    <Series series={contest.series} isScoped={contest.isScoped} />
  {/if}
  {#if origins.length > 0}
    <p
      class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch] md:col-span-2"
    >
      {#each origins as part, index (index)}{#if part.path == null}{part.text}{:else}<Preview
            class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
            path={part.path}>{part.text}</Preview
          >{/if}{/each}
    </p>
  {/if}
  {#if heirs.length > 0}
    <p
      class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch] md:col-span-2"
    >
      {#each heirs as part, index (index)}{#if part.path == null}{part.text}{:else}<Preview
            class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
            path={part.path}>{part.text}</Preview
          >{/if}{/each}
    </p>
  {/if}
  {#each statutes ?? [] as link, index (index)}
    {const parts = $derived(
      (link.isNext
        ? m.statutes_into({ year: link.year, seat: "\u0001" })
        : m.statutes_within({
            year: link.year,
            seat: "\u0001",
            from: link.from ?? "",
            to: link.to ?? "",
          })
      ).split("\u0001"),
    )}
    <p
      class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch] md:col-span-2"
    >
      {parts[0]}{#if link.path == null}{link.name}{:else}<Preview
          class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
          path={link.path}>{link.name}</Preview
        >{/if}{parts[1]}
      {#if link.basis != null}
        <span class="block text-[0.8125rem]"
          >{#if link.url == null}{m.statutes_basis({
              basis: link.basis,
            })}{:else}<a
              class="underline decoration-border underline-offset-4 hover:decoration-foreground"
              href={link.url}
              rel="external noreferrer"
              >{m.statutes_basis({ basis: link.basis })}</a
            >{/if}</span
        >
      {/if}
    </p>
  {/each}
  {#if contest.county != null}
    {const parts = $derived(
      m.contest_county({ county: "\u0001" }).split("\u0001"),
    )}
    <p
      class="text-[0.9375rem] text-pretty text-muted-foreground max-inline-[60ch] md:col-span-2"
    >
      {parts[0]}{#if contest.county.path == null}{contest.county
          .name}{:else}<Preview
          class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
          path={contest.county.path}>{contest.county.name}</Preview
        >{/if}{parts[1]}
    </p>
  {/if}
  {#if contest.scope.trail.length > 1 || below != null}
    <nav class="md:col-span-2" aria-label={m.scope_path()}>
      <ol class="flex flex-wrap items-center gap-y-1 text-sm">
        {#each contest.scope.trail as crumb, index (index)}
          <li class="flex items-center">
            {#if index > 0}
              <span class="px-1.5 text-muted-foreground" aria-hidden="true"
                >/</span
              >
            {/if}
            {#if crumb.query != null && crumb.path != null}
              <a
                class="hover:highlighter"
                href="{resolve('/[...path]', {
                  path: crumb.path,
                })}?{crumb.query}">{crumb.name}</a
              >
            {:else if index < contest.scope.trail.length - 1 && crumb.path != null}
              <Preview
                class="hover:highlighter"
                path={crumb.path}
                search={carried()}>{crumb.name}</Preview
              >
            {:else if index < contest.scope.trail.length - 1}
              <span class="text-muted-foreground">{crumb.name}</span>
            {:else}
              <span class="font-semibold" aria-current="page">{crumb.name}</span
              >
            {/if}
            {#if crumb.siblings != null}
              <PlaceSwitcher
                source={crumb.siblings}
                noun={crumb.siblings.noun}
                current={crumb.name}
              />
            {/if}
          </li>
        {/each}
        {#if below != null}
          <li class="flex items-center">
            <span class="px-1.5 text-muted-foreground" aria-hidden="true"
              >/</span
            >
            <PlaceSwitcher
              source={below.places}
              noun={below.noun}
              current={null}
            />
          </li>
        {/if}
      </ol>
    </nav>
  {/if}
  <Streamed promise={sections.cycle} shape="lines" rows={2} reserve="0.75rem">
    {#snippet children(cycled)}
      <SameDay
        place={day.current?.place ?? cycled.day.place}
        races={day.current?.races ?? []}
        day={{
          place: cycled.day.place,
          part: cycled.day.part,
          groups: cycled.day.groups.flatMap((group, index) =>
            group.path == null
              ? []
              : [
                  {
                    ...group,
                    path: group.path,
                    key: `${group.kind}:${index}`,
                    label: group.label ?? DAY[group.kind]?.() ?? "",
                  },
                ],
          ),
        }}
      />
    {/snippet}
  </Streamed>
</header>

{#snippet roundsTable()}
  {#if contest.count?.stv != null}
    <Stv count={contest.count} stv={contest.count.stv} {here} />
  {:else if contest.count != null}
    <Tally count={contest.count} {here} />
  {/if}
{/snippet}

{#snippet road(isBelow: boolean)}
  <Streamed promise={routed}>
    {#snippet children([found, cycled])}
      <Road
        {isBelow}
        rounds={found}
        cycle={cycled}
        paint={new Map(
          contest.rows.flatMap((row) =>
            row.current?.person == null
              ? []
              : [[row.current.person, swatch(row.color, row.key)]],
          ),
        )}
      >
        {#snippet more()}
          {#if cycled.others.length > 0}
            <Disclosure class="text-[0.8125rem]">
              {#snippet summary()}
                <summary
                  class="cursor-pointer text-muted-foreground marker:text-border hover:text-foreground"
                >
                  {m.cycle_others()}
                  <span class="font-figures tabular-nums"
                    >{count(cycled.others.length)}</span
                  >
                </summary>
              {/snippet}
              <ul class="mbs-1.5 grid gap-x-6 gap-y-1 xl:grid-cols-2">
                {#each cycled.others as other (other.party.id)}
                  <li class="grid gap-x-3 sm:grid-cols-[9.5rem_minmax(0,1fr)]">
                    <Name
                      class="truncate font-medium"
                      label={other.party.label}
                      color={other.party.color}
                    />
                    <span class="flex flex-wrap gap-x-2.5">
                      {#each other.races as race, index (index)}
                        {#if race.path == null || race.isCurrent}
                          <span class={cn({ "font-semibold": race.isCurrent })}
                            >{race.place}</span
                          >
                        {:else}
                          <Preview
                            class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                            path={race.path}>{race.place}</Preview
                          >
                        {/if}
                      {/each}
                    </span>
                  </li>
                {/each}
              </ul>
            </Disclosure>
          {/if}
        {/snippet}
      </Road>
    {/snippet}
  </Streamed>
{/snippet}

{@render road(false)}

{#snippet locator(shown: NonNullable<typeof locating>)}
  {#key here}
    <PlaceMap
      places={shown.places}
      colors={shown.colors}
      tiles={shown.tiles}
      own={shown.own}
      parted={shown.parted}
      frame={shown.frame}
      limit={shown.limit}
      approximate={shown.approximate}
      noun={shown.noun}
      sources={shown.sources}
      explore={upward?.path ?? null}
      up={upward}
      votes={m.col_votes()}
      names={shown.names}
      levels={[]}
      span={null}
      isLinked
      isFixed={shown.places.legend.length === 0}
    />
  {/key}
  {#if shown.places.context != null}
    {const context = $derived(shown.places.context)}
    <p class="pbs-2 text-xs text-muted-foreground">
      {#if context.path == null}
        {m.locator_context({ date: date(context.date) })}
      {:else}
        <a
          href={resolve("/[...path]", { path: context.path })}
          class="underline decoration-border underline-offset-4 hover:decoration-foreground"
          >{m.locator_context({ date: date(context.date) })}</a
        >
      {/if}
    </p>
  {/if}
{/snippet}

{#snippet delegation(
  title: string,
  ballot: NonNullable<typeof contest.delegates>["first"],
  total: number,
)}
  <div class="grid gap-1.5">
    <p class="text-[0.8125rem] text-muted-foreground">
      {#if ballot.path == null}
        {title}
      {:else}
        <a
          href={resolve("/[...path]", { path: ballot.path })}
          class="underline decoration-border underline-offset-4 hover:decoration-foreground"
          >{title}</a
        >
      {/if}
    </p>
    <ul class="grid gap-1.5 text-sm/tight max-inline-sm">
      {#each ballot.picks as pick (`${pick.person ?? pick.party}:${pick.label}`)}
        {const tone = $derived(
          swatch(pick.color, `person:${pick.person ?? pick.label}`),
        )}
        <li class="flex items-baseline gap-2" style:--party={tone}>
          <span
            class="shrink-0 self-center rounded-xs bg-(--party) chip block-2.5 inline-2.5"
          ></span>
          <Name
            class="font-semibold"
            label={pick.label}
            color={tone}
            hasSwatch={false}
            person={pick.person}
            party={pick.party}
          />
          <span
            class="ms-auto font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
            >{m.delegates_of({
              votes: count(pick.votes),
              total: count(total),
            })}</span
          >
        </li>
      {/each}
    </ul>
  </div>
{/snippet}

{#if live != null}
  <CountingNote {live} />
{/if}

{#if contest.nomination != null}
  <p class="col-span-12 bg-card px-3.5 py-3 text-[0.9375rem] font-semibold">
    {m.nomination_ballot({
      ballot: contest.nomination.ballot,
      votes: contest.nomination.votes.toLocaleString(),
      total: contest.nomination.total.toLocaleString(),
    })}
  </p>
{/if}

{#if contest.current == null && contest.delegates != null}
  {const held = $derived(contest.delegates)}
  <section class="col-span-12 grid gap-3 bg-card px-3.5 py-4">
    <p class="text-[0.9375rem] font-semibold">
      {METHODS[held.method]({ count: held.total })}
    </p>
    {#if held.source !== "declared"}
      {@render delegation(SOURCES[held.source](), held.first, held.total)}
    {/if}
    {#if held.final != null}
      {@render delegation(m.delegates_final_ballot(), held.final, held.total)}
    {/if}
  </section>
{/if}

{#if contest.current == null && contest.declared != null}
  {const declared = $derived(contest.declared)}
  {#snippet located()}
    {#if locating != null}
      {@render locator(locating)}
    {/if}
  {/snippet}
  {#snippet listed()}
    <section class="grid content-start gap-2.5 bg-card px-3.5 py-4">
      <p class="text-[0.9375rem] text-muted-foreground">
        {DECLARED[declared.kind]?.() ?? ""}
      </p>
      <ul class="grid gap-1.5 text-sm/tight">
        {#each declared.rows as row (row.key)}
          <li
            class="flex items-baseline gap-2"
            style:--party={swatch(row.color, row.key)}
          >
            <span
              class="shrink-0 self-center rounded-xs bg-(--party) chip block-2.5 inline-2.5"
            ></span>
            <span class="min-inline-0">
              <Name
                class="font-semibold"
                label={row.label}
                color={swatch(row.color, row.key)}
                hasSwatch={false}
                person={row.person}
                party={row.party}
              />
              {#if row.short != null && row.short !== row.label}
                <Name
                  class="text-[0.8125rem] text-muted-foreground"
                  label={row.short}
                  color={swatch(row.color, row.key)}
                  hasSwatch={false}
                  party={row.party}
                />
              {/if}
              {#if row.seats != null}
                <span
                  class="ms-1 font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
                  >{SEATS[contest.kind]?.() ?? m.col_seats()}
                  {count(row.seats)}</span
                >
              {/if}
              {#if row.note == null || row.isDeclined}
                <span
                  class={cn("ms-1 px-1 text-xs font-semibold", {
                    "rounded-xs bg-(--party) knockout":
                      !row.isDeclined &&
                      ["won", "elected"].includes(row.outcome),
                    "rounded-xs text-foreground ring-1 ring-(--party) ring-inset":
                      row.isDeclined,
                    "highlighter text-foreground":
                      !row.isDeclined &&
                      !["won", "elected"].includes(row.outcome),
                  })}>{OUTCOMES[row.outcome]?.() ?? row.outcome}</span
                >
                {#if row.isDeclined}
                  <Term
                    class="ms-1 text-xs text-muted-foreground"
                    label={m.outcome_declined()}
                    definition={row.note == null
                      ? m.outcome_declined_definition()
                      : explain(row.note)}
                  />
                {/if}
              {:else}
                <Term
                  class={cn("ms-1 px-1 text-xs font-semibold", {
                    "rounded-xs bg-(--party) knockout": [
                      "won",
                      "elected",
                    ].includes(row.outcome),
                    "highlighter text-foreground": !["won", "elected"].includes(
                      row.outcome,
                    ),
                  })}
                  label={OUTCOMES[row.outcome]?.() ?? row.outcome}
                  definition={explain(row.note)}
                />
              {/if}
            </span>
          </li>
        {/each}
      </ul>
    </section>
  {/snippet}
  <Lead results={listed} map={locating == null ? null : located} />
{:else if contest.current == null && contest.turnout != null}
  {@render stats()}
  <p class="col-span-12 bg-card px-3.5 py-6 text-muted-foreground">
    {m.no_counts()}
  </p>
{:else if contest.current == null && contest.slate != null}
  <Slate
    slate={contest.slate}
    last={contest.last ?? null}
    held={contest.election.date}
    isCounting={live != null}
  />
  {#if locating != null}
    <section
      class="col-span-12 grid gap-3 bg-card px-3.5 pbs-3 pbe-3.5"
      aria-labelledby="locator-title"
    >
      <h2 id="locator-title" class="text-[0.8125rem] font-bold">
        {m.map_view_map()}
      </h2>
      <div class="max-inline-3xl">
        {@render locator(locating)}
      </div>
    </section>
  {/if}
{:else if contest.current == null}
  <p class="col-span-12 bg-card px-3.5 py-6 text-muted-foreground">
    {m.no_results()}
  </p>
{:else}
  {#if contest.electors != null}
    <Electors electors={contest.electors} {ladder} bind:focus />
  {/if}
  {#if drawn != null}
    {@render caveat()}
  {/if}
  {#if isMapped && drawn == null && boundaries.some((entry) => entry.isPending)}
    <p class="col-span-12 bg-card px-3.5 py-3 text-sm text-muted-foreground">
      {m.map_rebuilding()}
    </p>
  {/if}
  {#snippet summary()}
    <div
      class="@container grid content-start gap-1 bg-card px-1.5 pbs-2 pbe-2.5"
    >
      {#if contest.count != null}
        <Count
          count={contest.count}
          {here}
          table="rounds"
          isDerived={contest.isDerived && !isMapped}
        />
      {/if}
      {@render results()}
    </div>
  {/snippet}
  {#snippet mapped()}
    {#if drawn != null && placed != null}
      {#key `${here}:${drawn.tiles}`}
        <PlaceMap
          places={charted ?? placed}
          colors={tones}
          shade={titles.length === 1 ? "bubbles" : "winner"}
          tiles={drawn.tiles}
          own={drawn.own}
          nested={drawn.nested}
          frame={drawn.frame}
          blank={drawn.blank}
          outlying={drawn.outlying}
          parted={drawn.parted}
          approximate={drawn.approximate}
          noun={drawn.noun}
          sources={drawn.sources}
          explore={here}
          neighbors={around}
          up={upward}
          votes={placed.isOpening === true
            ? m.stv_first()
            : (counted ?? m.col_votes())}
          names={titles}
          {levels}
          home={contest.scope.trail.at(-1)?.name ?? null}
          {span}
          {isTally}
          isLinked
          bind:only={
            () => only,
            (value: number | string | null) =>
              (filter = { at: page.url.href, value })
          }
          bind:focus
        />
      {/key}
      {#if grouped != null && placed.rows.some( (row) => placed.legend[row.leader ?? -1]?.key.startsWith("kind:others") )}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.places_others_note({ name: grouped.label })}
        </p>
      {/if}
      {#if charted !== placed}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.map_by_delegates()}
        </p>
      {/if}
      {#if placed.level === "world.country" && unmapped >= 0.01}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.map_abroad_only({ percent: percent(1 - unmapped) })}
        </p>
      {:else if unmapped >= 0.01}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.map_unmapped({ percent: percent(unmapped) })}
        </p>
      {/if}
      {#if isPooled}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.map_pooled_writeins()}
        </p>
      {/if}
      {#if placed.isOpening === true}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.places_opening()}
        </p>
      {/if}
      {#if contest.isDerived && contest.count != null}
        <p class="px-1 pbs-1 text-xs text-pretty text-muted-foreground">
          {m.count_derived()}
          <a
            class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
            href="#notes">{m.count_derived_link()}</a
          >
        </p>
      {/if}
    {:else if locating != null}
      {@render locator(locating)}
    {/if}
  {/snippet}
  {#snippet missing()}
    {const noun = $derived(
      placed?.levels.find((entry) => entry.code === placed.level)?.noun,
    )}
    <div
      class="grid aspect-4/3 place-content-center justify-items-center gap-2 rounded-sm bg-card bg-[repeating-linear-gradient(135deg,color-mix(in_oklab,var(--border)_60%,transparent)_0_1px,transparent_1px_9px)] px-6 text-center ring-1 ring-border inline-full max-block-[min(38rem,70svh)]"
    >
      <MapIcon class="text-muted-foreground block-5 inline-5" />
      <p class="text-sm font-semibold">{m.map_missing_title()}</p>
      <p class="text-sm text-pretty text-muted-foreground max-inline-sm">
        {#if boundaries.some((entry) => entry.isPending)}
          {m.map_rebuilding()}
        {:else if noun != null && placed != null && placed.rows.length > 0}
          {#if boundaries.some((entry) => entry.scheme === placed.level && entry.tiles != null)}
            {m.map_missing_drawn()}
          {:else}
            {m.map_missing_places({ noun })}
          {/if}
        {:else}
          {m.map_missing_whole()}
        {/if}
      </p>
    </div>
  {/snippet}
  {#snippet crowns()}
    <Streamed
      promise={crowned}
      shape="map"
      reserve="calc(min(38rem, 70svh, 90vw) + 10.5rem)"
    >
      {#snippet children(found)}
        {#if found == null}
          {@render missing()}
        {:else}
          <Crowns
            maps={found.maps}
            since={found.since}
            year={contest.election.date?.slice(0, 4) ?? ""}
          />
        {/if}
      {/snippet}
    </Streamed>
  {/snippet}
  {#snippet hemicycle()}
    <Seats
      isLinked
      parties={chamber?.parties ?? []}
      places={chamber?.places ?? []}
      here={chamber?.here ?? null}
      place={seatsPlace}
      link={chamber?.link ?? null}
      size={chamber?.size ?? null}
      body={chamber?.body ?? null}
      {change}
    />
    {#if contest.kind === "list_allocation"}
      <Streamed
        promise={import("./figures.svelte")}
        shape="lines"
        isInset
        class="min-block-28"
      >
        {#snippet children(figures)}
          <figures.default {id} body={null} />
        {/snippet}
      </Streamed>
    {/if}
  {/snippet}
  {#snippet shown()}
    <Streamed
      promise={shapes}
      shape="map"
      reserve="calc(min(38rem, 70svh, 90vw) + 10.5rem)"
    >
      {#if isMapped}
        {@render mapped()}
      {:else if crowned == null}
        {@render missing()}
      {:else}
        {@render crowns()}
      {/if}
    </Streamed>
  {/snippet}
  <Lead
    results={summary}
    map={shown}
    aside={chamber == null ? null : hemicycle}
  />
  {#if drawn != null && placed != null}
    {#if keyed.length > 0}
      <section
        class="col-span-12 flex flex-wrap items-center gap-x-5 gap-y-2.5 bg-card px-3.5 py-3"
        aria-labelledby="key-places"
      >
        <h2 id="key-places" class="text-sm font-semibold">{m.key_places()}</h2>
        {#each keyed as group, index (index)}
          <div class="flex flex-wrap items-center gap-1.5">
            <span
              class="text-[0.8125rem] text-muted-foreground max-sm:basis-full"
              >{group.label}</span
            >
            {#each group.rows as row (row.k)}
              <svelte:element
                this={row.path == null ? "span" : "a"}
                class={cn(
                  "flex items-center gap-1.5 rounded-xs px-1.5 text-[0.8125rem] block-7 hover:bg-secondary",
                  { "bg-secondary": focus === row.k },
                )}
                href={row.path == null ? undefined : unit(row.path)}
                style:--party={tones[row.leader ?? 0]}
                role={row.path == null ? "presentation" : undefined}
                onpointerenter={() => (focus = row.k)}
                onpointerleave={() => (focus = null)}
                onfocus={() => (focus = row.k)}
                onblur={() => (focus = null)}
              >
                <span class="rounded-xs bg-(--party) chip block-2.5 inline-2.5"
                ></span>
                <span class="font-semibold">{row.name}</span>
                <span
                  class="font-figures text-xs text-muted-foreground tabular-nums"
                  >{group.value(row)}</span
                >
              </svelte:element>
            {/each}
          </div>
        {/each}
      </section>
    {/if}
  {/if}
  {#if additional != null}
    <Additional {additional} />
  {/if}
  {#if contest.count != null}
    <div id="rounds" class="col-span-12 grid min-inline-0">
      {#if isCountLong && !isCountNear}
        <Loading
          shape="table"
          rows={Math.min(contest.count.rows.length, 20)}
          reserve="calc(min({contest.count.rows.length * 40 +
            60}px, 100svh) + 88px)"
          class="bg-card px-3.5 py-3"
          onnear={near(() => (isCountNear = true))}
        />
      {:else if isCountLong}
        <div class="grid min-inline-0" in:arrive>{@render roundsTable()}</div>
      {:else}
        {@render roundsTable()}
      {/if}
    </div>
  {/if}

  <div
    class="col-span-12 flex flex-wrap items-center gap-x-6 gap-y-3 bg-card px-3.5 py-3"
  >
    <div
      class="flex flex-1 basis-80 flex-wrap items-center gap-x-2.5 gap-y-1.5 min-inline-0"
      {@attach warmTargets}
    >
      <span class="shrink-0 text-sm font-semibold max-sm:basis-full"
        >{m.compare_label()}</span
      >
      <Combobox
        class="flex-1 max-inline-md"
        wide
        {items}
        value={contest.target?.path ?? null}
        label={m.compare_label()}
        placeholder={m.compare_placeholder()}
        search={m.compare_search()}
        empty={m.compare_empty()}
        onValueChange={(value: string | null) => {
          const query = new URLSearchParams(page.url.search);
          if (value == null || value === "none") {
            query.delete("vs");
          } else {
            query.set("vs", value);
          }
          const text = query.toString().replaceAll("%2F", "/");
          const suffix = text === "" ? ("" as const) : (`?${text}` as const);
          void goto(resolve(`/[...path]${suffix}`, { path: here }), {
            reset: false,
          });
        }}
      >
        {#snippet row(item: (typeof items)[number])}
          {#if item.year == null}
            <span class="flex-1 min-inline-0">{item.label}</span>
          {:else}
            <ElectionRow
              year={item.year}
              winner={item.winner}
              phrase={item.phrase}
              when={item.when}
              annulled={item.annulled}
            />
          {/if}
        {/snippet}
        {#snippet selection(item: (typeof items)[number])}
          {#if item.year == null}
            <span class="flex-1 truncate min-inline-0">{item.label}</span>
          {:else}
            <span
              class="flex flex-1 items-baseline gap-2 min-inline-0"
              title={item.label}
            >
              <span class="shrink-0 font-figures font-semibold tabular-nums"
                >{item.year}</span
              >
              {#if item.winner == null}
                <span class="truncate">{item.phrase}</span>
              {:else}
                <span
                  class="shrink-0 self-center rounded-xs block-2.5 inline-2.5"
                  style:background-color={swatch(
                    item.winner.color,
                    item.winner.key,
                  )}
                ></span>
                <span class="truncate">{item.winner.label}</span>
              {/if}
            </span>
          {/if}
        {/snippet}
      </Combobox>
      {#if previous != null}
        <Tooltip.Root disableCloseOnTriggerClick delayDuration={300}>
          <Tooltip.Trigger>
            {#snippet child({ props })}
              <a
                {...props}
                type={undefined}
                class={cn(
                  "flex shrink-0 items-center gap-1.5 rounded-sm border border-input bg-card px-2.5 text-[0.8125rem] font-semibold keycap block-7 hover:bg-secondary",
                  {
                    "bg-primary text-primary-foreground hover:bg-primary":
                      isPrevious,
                  },
                )}
                href={resolve(`/[...path]${toggled}`, { path: here })}
                aria-current={isPrevious ? "true" : undefined}
                data-sveltekit-reset="false"
                >{m.compare_previous()}
                {#if previous.year != null}
                  <span class="font-figures tabular-nums">{previous.year}</span>
                {/if}</a
              >
            {/snippet}
          </Tooltip.Trigger>
          <Tooltip.Content
            collisionPadding={8}
            class="leading-snug max-inline-64"
          >
            {isPrevious ? m.compare_previous_off() : m.compare_previous_on()}
          </Tooltip.Content>
        </Tooltip.Root>
      {/if}
      {#if contest.target != null}
        <Term
          class="shrink-0 rounded-xs highlighter px-1 text-[0.8125rem] font-semibold no-underline"
          label={contest.comparison.label === "exact"
            ? m.quality_exact()
            : m.quality_estimated()}
          definition={contest.comparison.label === "exact"
            ? m.quality_exact_detail()
            : m.quality_estimated_detail()}
        />
      {/if}
    </div>
    {#if !question}
      <div class="flex items-center gap-2.5">
        <span class="text-sm font-semibold">{m.match_label()}</span>
        <Segmented
          options={matchOptions}
          value={match}
          label={m.match_label()}
        />
      </div>
    {/if}
    {#if contest.current.isAllied || grouping === "alliance"}
      <div class="flex items-center gap-2.5">
        <span class="text-sm font-semibold">{m.group_label()}</span>
        <Segmented
          options={groupingOptions}
          value={grouping}
          label={m.group_label()}
        />
      </div>
    {/if}
  </div>

  {#if placed != null && !placed.level.startsWith("unit:")}
    {#key `${here}?${placed.level}`}
      <Ledger
        {id}
        unit={path === "" ? undefined : path}
        level={placed.level}
        noun={placed.levels.find((level) => level.code === placed.level)
          ?.noun ?? ""}
        parents={placed.rows}
        {match}
        group={page.url.searchParams.get("group") ?? undefined}
        round={Math.max(
          0,
          Math.trunc(Number(page.url.searchParams.get("round"))) || 0,
        )}
        isMapped={drawn != null}
        bind:focus
      />
    {/key}
  {/if}
  {#if span != null && contest.target != null}
    <Changes
      rows={contest.rows}
      {span}
      valid={span.forward
        ? { before: contest.current.valid, after: contest.target.valid }
        : { before: contest.target.valid, after: contest.current.valid }}
      counted={counted ?? m.stat_valid()}
      redrawn={contest.comparison.notes.find((note) => note.code === "redrawn")
        ?.value ?? null}
      places={placed}
      picked={only}
      {isTally}
      onpick={(value: string | null) => {
        filter = { at: page.url.href, value };
        if (value != null) {
          document.querySelector("[data-places]")?.scrollIntoView();
        }
      }}
    />
    {#if placed != null}
      <Shift
        places={placed}
        {span}
        colors={tones}
        names={titles}
        noun={placed.levels.find((level) => level.code === placed.level)
          ?.noun ?? ""}
        bind:focus
      />
    {/if}
  {/if}
  <Streamed promise={standing}>
    {#snippet children(lean)}
      {#if lean != null}
        {const ahead = $derived(lean.axis[0])}
        {const behind = $derived(lean.axis[1])}
        {#if ahead != null && behind != null}
          <Standing
            sides={[
              { label: ahead.label, tone: swatch(ahead.color, ahead.key) },
              { label: behind.label, tone: swatch(behind.color, behind.key) },
            ]}
            place={lean.place}
            marks={[lean.parent, lean.whole].filter((mark) => mark != null)}
            within={lean.parent?.name ?? lean.whole.name}
            siblings={lean.siblings}
            year={lean.previous?.date == null
              ? null
              : Number(lean.previous.date.slice(0, 4))}
            isAllied={lean.group === "alliance" && grouping === "option"}
            isAbroad={contest.scope.abroad != null}
          />
        {/if}
      {/if}
    {/snippet}
  </Streamed>
{/if}

{#if lists != null && additional == null && !drilled}
  <Lists {lists} />
{/if}

{#if contest.chamber != null && contest.chamber.link == null && !drilled}
  <Members parties={contest.chamber.parties} places={contest.chamber.places} />
{/if}

{#if contest.channels != null && contest.channels.length > 1}
  <section
    class="col-span-12 bg-card px-3.5 py-3"
    aria-labelledby="key-channels"
  >
    <h2 id="key-channels" class="mbe-1.5 text-[0.8125rem] font-bold">
      {m.channels_title()}
    </h2>
    <table class="border-collapse text-sm inline-full max-inline-3xl">
      <thead>
        <tr class="text-start text-xs text-muted-foreground">
          <th class="py-1 pe-3 text-start font-normal">
            {m.channels_method()}
          </th>
          <th class="py-1 pe-3 text-end font-normal">{m.col_votes()}</th>
          <th class="hidden py-1 pe-3 text-end font-normal sm:table-cell">
            {m.channels_share()}
          </th>
          <th class="py-1 text-start font-normal">{m.channels_leader()}</th>
        </tr>
      </thead>
      <tbody>
        {#each contest.channels as row (row.code)}
          <tr class="border-bs border-border align-baseline">
            <th scope="row" class="py-1.5 pe-3 text-start font-medium">
              {CHANNEL_LABELS[row.code]()}
            </th>
            <td class="py-1.5 pe-3 text-end font-figures tabular-nums">
              {count(row.votes)}
            </td>
            <td
              class="hidden py-1.5 pe-3 text-end font-figures tabular-nums sm:table-cell"
            >
              {percent(row.votes / cast)}
            </td>
            <td class="py-1.5">
              {#if row.leader != null}
                <span class="flex items-baseline gap-2 min-inline-0">
                  <Name
                    class="truncate font-semibold min-inline-0"
                    label={row.leader.label}
                    color={swatch(row.leader.color, row.leader.label)}
                  />
                  <span
                    class="font-figures text-[0.8125rem] text-muted-foreground tabular-nums"
                    >{percent(row.leader.share)}</span
                  >
                </span>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>
{/if}

{#if placed != null}
  {#if drawn == null}
    {@render caveat()}
  {/if}
  {#key here}
    <Places
      places={placed}
      trace={page.url.pathname.slice(1)}
      {span}
      {publishers}
      isMapped={drawn != null}
      deeper={contest.deeper ?? null}
      {isTally}
      total={["votes", "list_votes"].includes(contest.current?.measure ?? "")
        ? (contest.current?.valid ?? null)
        : null}
      votes={placed.isOpening === true
        ? m.stv_first()
        : (counted ?? m.col_votes())}
      bind:only={
        () => only,
        (value: number | string | null) =>
          (filter = { at: page.url.href, value })
      }
      bind:focus
    />
  {/key}
{:else if contest.children.length > 0 && !drilled}
  <section class="col-span-12 bg-card px-3.5 py-3">
    <h2 class="mbe-1.5 text-[0.8125rem] font-bold">{m.children_title()}</h2>
    <ul class="columns-2 gap-6 text-sm md:columns-4">
      {#each contest.children as child, index (index)}
        <li class="break-inside-avoid py-0.5">
          {#if child.path == null}
            {child.name}
          {:else}
            <Preview class="hover:highlighter" path={child.path}
              >{child.name}</Preview
            >
          {/if}
        </li>
      {/each}
    </ul>
  </section>
{/if}

{@render road(true)}

<Streamed promise={ballot}>
  {#snippet children(entries)}
    {#if entries.length > 0}
      <Ballot ballot={entries} place={contest.scope.name} />
    {/if}
  {/snippet}
</Streamed>

{#snippet caveat()}
  {#if unreconciled.length > 0}
    <section class="col-span-12 bg-card px-3.5 py-2.5">
      {#each unreconciled as flag, index (index)}
        <p
          class="border-s-[3px] border-destructive ps-2.5 text-sm/snug text-pretty text-muted-foreground max-inline-[72ch]"
        >
          {#if flag.lead != null}
            <strong class="font-semibold text-foreground">{flag.lead}</strong>
          {/if}
          {flag.body}
        </p>
      {/each}
    </section>
  {/if}
{/snippet}

{#if notes.length > 0}
  <section
    id="notes"
    class="col-span-12 scroll-mbs-4 bg-card px-3.5 py-3 md:col-span-6"
  >
    <h2 class="mbe-1.5 text-[0.8125rem] font-bold">{m.notes_title()}</h2>
    <ul class="grid gap-1.5 text-sm/snug text-muted-foreground">
      {#each notes as note, index (index)}
        <li class="max-inline-[72ch]">{note}</li>
      {/each}
    </ul>
  </section>
{/if}

{#if contest.sets.length > 0 || citations.length > 0 || checks.length > 0 || (isMapped && boundaries.length > 0)}
  <section
    id="sources"
    class={cn("col-span-12 grid content-start gap-4 bg-card px-3.5 py-3", {
      "md:col-span-6": notes.length > 0,
    })}
  >
    {#if contest.sets.length > 0}
      <div>
        <h2 class="mbe-1.5 text-[0.8125rem] font-bold">{m.sources_title()}</h2>
        <ul class="grid gap-2.5 text-sm/snug">
          {#each sets as set, index (index)}
            <li class="grid gap-0.5">
              <span class="flex flex-wrap items-baseline gap-x-2">
                {#if DEFINITIONS[tier(set)] == null}
                  <span class="font-semibold"
                    >{STAGES[tier(set)]?.() ?? set.stage}</span
                  >
                {:else}
                  <Term
                    class="font-semibold"
                    label={STAGES[tier(set)]?.() ?? set.stage}
                    definition={DEFINITIONS[tier(set)]?.() ?? ""}
                  />
                {/if}
                {#if sets.length > 1 && (contest.current == null ? set.isDefault : contest.current.sets.some((other) => other.stage === set.stage && other.source.publisher === set.source.publisher && other.source.title === set.source.title))}
                  <Term
                    class="highlighter px-1 text-xs font-semibold"
                    label={m.source_shown()}
                    definition={m.term_shown()}
                  />
                {/if}
                {#if set.status !== "active"}
                  <span class="text-xs font-semibold text-destructive"
                    >{STATUSES[set.status]?.() ?? set.status}</span
                  >
                {/if}
                {#if set.unreconciled == null && set.completeness != null && set.completeness > 0 && set.completeness < 1}
                  <span class="text-xs text-muted-foreground"
                    >{m.source_completeness({
                      percent: percent(set.completeness),
                    })}</span
                  >
                {/if}
              </span>
              <span
                data-source={[
                  set.source.publisher,
                  set.source.title,
                  set.source.url,
                  set.source.license,
                ]
                  .filter((part) => part != null)
                  .join(", ")}
              >
                {set.source.publisher}:
                {#if set.source.url == null}
                  {set.source.title}
                {:else}
                  <a
                    class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                    href={set.source.url}
                    rel="external noopener">{set.source.title}</a
                  >
                {/if}
              </span>
              {#if set.source.license != null}
                <span class="text-[0.8125rem] text-muted-foreground"
                  >{m.source_license({ license: set.source.license })}</span
                >
              {/if}
              {#if set.source.attribution != null}
                <span class="text-[0.8125rem] text-muted-foreground"
                  >{set.source.attribution}</span
                >
              {/if}
            </li>
          {/each}
        </ul>
      </div>
    {/if}
    {#if citations.length > 0}
      <div>
        <h2 class="mbe-1.5 text-[0.8125rem] font-bold">
          {m.citations_title()}
        </h2>
        <ul class="grid gap-1.5 text-sm/snug">
          {#each citations as citation, index (index)}
            <li>
              {citation.publisher}:
              {#if citation.url == null}
                {citation.title}
              {:else}
                <a
                  class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                  href={citation.url}
                  rel="external noopener">{citation.title}</a
                >
              {/if}
            </li>
          {/each}
        </ul>
      </div>
    {/if}
    {#if isMapped && boundaries.length > 0}
      <div id="boundaries">
        <h2 class="mbe-1.5 text-[0.8125rem] font-bold">
          {m.boundaries_title()}
        </h2>
        <ul class="grid gap-2.5 text-sm/snug">
          {#each boundaries as entry (entry.scheme)}
            {const shown = $derived(entry.missing.slice(0, 3).join(", "))}
            <li class="grid gap-0.5">
              <span class="flex flex-wrap items-baseline gap-x-2">
                <span class="font-semibold first-letter:uppercase"
                  >{entry.vintage == null
                    ? m.boundaries_scheme({ noun: entry.noun })
                    : /^\d{4}-\d{2}-\d{2}$/u.test(entry.vintage)
                      ? m.boundaries_set_dated({
                          noun: entry.noun,
                          date: date(entry.vintage),
                        })
                      : m.boundaries_set({
                          noun: entry.noun,
                          vintage: entry.vintage,
                        })}</span
                >
                {#if entry.isApproximate}
                  <Term
                    class="highlighter px-1 text-xs font-semibold"
                    label={m.boundaries_approximate()}
                    definition={m.term_boundaries_approximate()}
                  />
                {/if}
              </span>
              {#each entry.sources as source, index (index)}
                <span>
                  {source.publisher}:
                  {#if source.url == null}
                    {source.title}
                  {:else}
                    <a
                      class="underline decoration-border underline-offset-4 hover:decoration-foreground"
                      href={source.url}
                      rel="external noopener">{source.title}</a
                    >
                  {/if}
                </span>
                {#if source.attribution != null && source.attribution !== source.publisher}
                  <span class="text-[0.8125rem] text-muted-foreground"
                    >{source.attribution}</span
                  >
                {/if}
              {/each}
              {#if entry.note != null}
                <span class="text-[0.8125rem] text-pretty text-muted-foreground"
                  >{entry.note}</span
                >
              {/if}
              {#if entry.missing.length > 0}
                <span class="text-[0.8125rem] text-muted-foreground"
                  >{entry.missing.length > 3
                    ? m.boundaries_missing_more({
                        names: shown,
                        count: entry.missing.length - 3,
                      })
                    : m.boundaries_missing({ names: shown })}</span
                >
              {/if}
            </li>
          {/each}
        </ul>
      </div>
    {/if}
    {#if checks.length > 0}
      <div>
        <h2 class="mbe-1.5 text-[0.8125rem] font-bold">
          <Term label={m.checks_title()} definition={m.term_checks()} />
        </h2>
        <ul class="grid gap-1.5 text-sm/snug">
          {#each checks as check (check.code)}
            <li>
              <Disclosure class="group">
                {#snippet summary()}
                  <summary
                    class="cursor-pointer marker:text-muted-foreground hover:highlighter"
                    >{check.summary}</summary
                  >
                {/snippet}
                <ul
                  class="mbs-1.5 grid gap-1 overflow-y-auto border-s ps-3 text-[0.8125rem] text-muted-foreground max-block-64"
                >
                  {#each check.units as unit, index (index)}
                    <li>{unit}</li>
                  {/each}
                </ul>
              </Disclosure>
            </li>
          {/each}
        </ul>
      </div>
    {/if}
  </section>
{/if}

{#snippet stats()}
  {#if contest.turnout != null}
    <dl
      class="col-span-12 flex flex-wrap items-baseline gap-x-8 gap-y-1 bg-card px-3.5 py-2.5 text-[0.8125rem]"
    >
      <div class="flex items-baseline gap-2">
        <dt class="text-muted-foreground">{m.stat_registered()}</dt>
        <dd class="font-figures font-semibold tabular-nums">
          {count(contest.turnout.registered)}
        </dd>
      </div>
      <div class="flex items-baseline gap-2">
        <dt class="text-muted-foreground">{m.stat_voters()}</dt>
        <dd class="font-figures font-semibold tabular-nums">
          {count(contest.turnout.voters)}
        </dd>
      </div>
      <div class="flex items-baseline gap-2">
        <dt class="text-muted-foreground">{@render turnout()}</dt>
        <dd class="font-figures font-semibold tabular-nums">
          {percent(contest.turnout.voters / contest.turnout.registered)}
        </dd>
      </div>
      {#if contest.scope.population != null}
        <div class="flex items-baseline gap-2">
          <dt class="text-muted-foreground">{m.stat_population()}</dt>
          <dd class="font-figures font-semibold tabular-nums">
            {count(contest.scope.population.value)}
            <span class="font-sans font-normal text-muted-foreground"
              >{m.population_dated({
                date: date(contest.scope.population.date),
                source: contest.scope.population.source,
              })}</span
            >
          </dd>
        </div>
      {/if}
    </dl>
  {/if}
{/snippet}

{#snippet turnout()}
  {#if contest.turnout != null}
    {const share = $derived(
      contest.turnout.voters / contest.turnout.registered,
    )}
    <Term
      label={m.stat_turnout()}
      definition={[
        contest.turnout.basis === "rejected"
          ? m.term_turnout_rejected()
          : contest.turnout.basis === "valid"
            ? m.term_turnout_valid()
            : m.term_turnout(),
        contest.turnout.earlier != null && contest.target?.year != null
          ? m.turnout_change({
              points: points(
                share -
                  contest.turnout.earlier.voters /
                    contest.turnout.earlier.registered,
              ),
              year: String(contest.target.year),
            })
          : "",
        contest.turnout.reporting != null &&
        contest.turnout.of != null &&
        contest.turnout.reporting < contest.turnout.of
          ? m.turnout_partial({
              reporting: String(contest.turnout.reporting),
              of: String(contest.turnout.of),
            })
          : "",
      ]
        .filter((part) => part !== "")
        .join(" ")}
    />
  {/if}
{/snippet}

{#snippet perResident()}
  {#if contest.scope.population != null}
    {const counts = $derived({
      population: count(contest.scope.population.value),
      date: date(contest.scope.population.date),
      source: contest.scope.population.source,
    })}
    <Term
      label={m.stat_per_resident()}
      definition={contest.turnout == null
        ? m.term_per_resident_valid(counts)
        : m.term_per_resident_ballots(counts)}
    />
  {/if}
{/snippet}

{#snippet total()}
  <Term
    label={contest.ballot == null
      ? (counted ?? m.stat_valid())
      : m.stat_votes_cast()}
    definition={contest.ballot == null
      ? isLater
        ? m.term_final_round()
        : (DEFINITIONS[contest.current?.measure ?? ""]?.() ?? m.term_valid())
      : m.term_votes_cast({ count: String(contest.ballot) })}
  />
{/snippet}

{#snippet margin()}
  <span class="flex items-baseline gap-2.5 min-inline-0">
    <Term
      label={m.col_margin()}
      definition={isTally
        ? m.term_margin_tally()
        : members == null
          ? m.term_margin()
          : m.term_margin_last()}
    />
    {#if lead != null}
      <Name
        class="truncate text-foreground min-inline-0"
        label={lead.row.current?.person == null
          ? (lead.row.short ?? lead.row.label)
          : lead.row.label}
        color={swatch(lead.row.color, lead.row.key)}
        person={lead.row.current?.person}
        party={lead.row.current?.party}
      />
    {/if}
  </span>
{/snippet}

{#snippet results()}
  {#if contest.current != null}
    <Results
      rows={tabled}
      trace={page.url.pathname.slice(1)}
      place={drilled ? contest.scope.home : null}
      overall={contest.overall}
      {span}
      votes={counted ?? m.col_votes()}
      {isTally}
      seats={seated ? (SEATS[contest.kind]?.() ?? m.col_seats()) : null}
      facts={[
        {
          key: "total",
          label: total,
          figure: count(contest.current.valid),
          detail: null,
        },
        ...(lead == null
          ? []
          : [
              {
                key: "margin",
                label: margin,
                figure: isTally ? `+${count(lead.votes)}` : points(lead.margin),
                detail:
                  !isTally &&
                  lead.votes > 0 &&
                  contest.current.measure !== "state_delegate_equivalents"
                    ? m.atlas_votes({ votes: count(lead.votes) })
                    : null,
              },
            ]),
        ...(contest.turnout == null
          ? []
          : [
              {
                key: "turnout",
                label: turnout,
                figure: percent(
                  contest.turnout.voters / contest.turnout.registered,
                ),
                detail: m.stat_turnout_count({
                  voters: count(contest.turnout.voters),
                  registered: count(contest.turnout.registered),
                }),
              },
            ]),
        ...(contest.scope.population == null
          ? []
          : [
              {
                key: "population",
                label: perResident,
                figure: percent(
                  (contest.turnout?.voters ?? contest.current.valid) /
                    contest.scope.population.value,
                ),
                detail: m.population_figure({
                  population: count(contest.scope.population.value),
                  date: date(contest.scope.population.date),
                  source: contest.scope.population.source,
                }),
              },
            ]),
      ]}
    />
    {#if single != null}
      {const pieces = $derived(
        m
          .seats_single_national({
            count: single.winner.seats,
            party: "\u0001party\u0001",
            where: "\u0001where\u0001",
          })
          .split("\u0001"),
      )}
      <p
        class="flex flex-wrap items-baseline gap-x-3 px-2 text-[0.8125rem] text-muted-foreground"
      >
        <span class="font-figures tabular-nums"
          ><span class="font-semibold text-foreground">1</span>
          {m.seats_of_total({ count: count(single.total) })}</span
        >
        <span
          >{#each pieces as piece, index (index)}{#if index % 2 === 1 && piece === "party"}<Name
                class="text-foreground"
                label={single.winner.short ?? single.winner.label}
                color={swatch(single.winner.color, single.winner.key)}
                party={single.party}
              />{:else if index % 2 === 1 && piece === "where"}{#if single.link.path != null}<Preview
                  class="text-foreground underline decoration-border underline-offset-4 hover:decoration-foreground"
                  path={single.link.path}>{single.link.name}</Preview
                >{:else}{single.link.name}{/if}{:else}{piece}{/if}{/each}</span
        >
      </p>
    {/if}
    {#each contest.explanations as row (row.key)}
      {const who = $derived(
        row.person == null
          ? row.label
          : m.explain_who_independent({ person: row.person, list: row.label }),
      )}
      <p class="px-2 text-[0.8125rem] text-muted-foreground">
        {#if row.kind === "note"}{row.note}{:else if row.kind === "access"}{row.votes ==
          null
            ? m.explain_access({
                beaten: new Intl.ListFormat(getLocale(), {
                  type: "conjunction",
                }).format(row.beaten),
              })
            : m.explain_access_votes({
                beaten: new Intl.ListFormat(getLocale(), {
                  type: "conjunction",
                }).format(row.beaten),
                votes: count(row.votes),
              })}{:else if row.kind === "remainder"}{m.explain_remainder({
            who,
          })}{:else if row.kind === "compensation"}{m.explain_compensation({
            who,
          })}{:else if row.kind === "threshold"}{m.explain_threshold({
            beaten: new Intl.ListFormat(getLocale(), {
              type: "conjunction",
            }).format(row.beaten),
            percent: String(row.percent ?? ""),
          })}{:else if row.kind === "pooling"}{m.explain_pooling({
            who,
          })}{:else if row.kind === "bonus"}{m.explain_bonus({
            who,
          })}{:else if row.joined == null}{m.explain_independent({
            person: row.person ?? "",
            list: row.label,
          })}{:else}{m.explain_independent_joined({
            person: row.person ?? "",
            list: row.label,
            date: date(row.joined),
          })}{/if}
        {#if row.kind !== "note" && row.kind !== "independent" && row.system != null}
          <Term
            class="text-foreground"
            label={row.system}
            definition={row.rule ?? row.system}
          />
        {/if}
      </p>
    {/each}
    {#if captions.length > 0}
      <p class="px-2 text-[0.8125rem] text-muted-foreground">
        <a
          class="underline decoration-border underline-offset-4 hover:decoration-foreground"
          href={secondary && notes.length > 0 ? "#notes" : "#sources"}
          >{captions.join("; ")}</a
        >
      </p>
    {/if}
    {#each known.data ?? [] as gap, index (index)}
      <p class="px-2 text-[0.8125rem] text-muted-foreground">
        {gapNote(gap)}
      </p>
    {/each}
  {/if}
{/snippet}
