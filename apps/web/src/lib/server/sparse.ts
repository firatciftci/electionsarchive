export function sparse<T extends object>(row: T) {
  return Object.fromEntries(
    Object.entries(row).filter(([, value]) => value != null && value !== false),
  ) as T;
}
