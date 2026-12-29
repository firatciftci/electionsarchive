type Dense = {
  shares: Array<number>;
  people?: Array<string | null>;
  absent?: Array<number>;
  earlier: Array<number> | null;
};
type Cells<T> = Array<[number, T]>;
type Thin<R extends Dense> = {
  row: Omit<R, keyof Dense>;
  size: number;
  shares: Cells<number>;
  people?: Cells<string | null>;
  stood?: Array<number>;
  earlier: Cells<number> | null;
};
export type ThinRows<R extends Dense = Dense> = Array<Thin<R>>;

function cells<T>(row: Array<T>, blank: T): Cells<T> {
  return row
    .entries()
    .filter(([, value]) => value !== blank)
    .toArray();
}

function restore<T>(size: number, found: Cells<T>, blank: T) {
  const held = new Map(found);
  return Array.from({ length: size }, (_, at) => held.get(at) ?? blank);
}

function rest(size: number, taken: Array<number>) {
  const held = new Set(taken);
  return Array.from({ length: size }, (_, at) => at).filter(
    (at) => !held.has(at),
  );
}

export function thin<R extends Dense>(rows: Array<R>): ThinRows<R> {
  return rows.map(({ shares, people, absent, earlier, ...row }) => ({
    row,
    size: shares.length,
    shares: cells(shares, 0),
    people: people == null ? undefined : cells(people, null),
    stood: absent == null ? undefined : rest(shares.length, absent),
    earlier: earlier == null ? null : cells(earlier, 0),
  }));
}

export function thicken<R extends Dense>(rows: ThinRows<R>) {
  return rows.map(({ row, size, shares, people, stood, earlier }) => ({
    ...row,
    shares: restore(size, shares, 0),
    people: people == null ? undefined : restore(size, people, null),
    absent: stood == null ? undefined : rest(size, stood),
    earlier: earlier == null ? null : restore(size, earlier, 0),
  }));
}
