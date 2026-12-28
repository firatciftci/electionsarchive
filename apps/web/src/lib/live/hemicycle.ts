export function hemicycle<T extends { seats: number }>(
  parties: Array<T>,
  total: number,
) {
  const rows = Math.max(3, Math.round(Math.sqrt(total / 3.5)));
  const inner = 0.4;
  const radii: Array<number> = [];
  for (let row = 0; row < rows; row += 1) {
    radii.push(inner + ((1 - inner) * row) / Math.max(1, rows - 1));
  }
  let radiusSum = 0;
  for (const radius of radii) {
    radiusSum += radius;
  }
  const counts = radii.map((radius) =>
    Math.max(1, Math.round((total * radius) / radiusSum)),
  );
  let placed = 0;
  for (const value of counts) {
    placed += value;
  }
  counts[counts.length - 1] = (counts.at(-1) ?? 0) + total - placed;
  const points: Array<{ x: number; y: number; angle: number }> = [];
  for (const [row, radius] of radii.entries()) {
    const n = counts[row] ?? 0;
    for (let index = 0; index < n; index += 1) {
      const angle = n === 1 ? Math.PI / 2 : (Math.PI * index) / (n - 1);
      points.push({
        x: -Math.cos(angle) * radius,
        y: -Math.sin(angle) * radius,
        angle,
      });
    }
  }
  points.sort((a, b) => a.angle - b.angle);
  const owners: Array<T> = [];
  for (const party of parties) {
    for (let seat = 0; seat < party.seats; seat += 1) {
      owners.push(party);
    }
  }
  return {
    size:
      0.45 *
      Math.min(
        (1 - inner) / Math.max(1, rows - 1),
        (Math.PI * radiusSum) / total,
      ),
    dots: points.map((point, index) => ({
      x: point.x,
      y: point.y,
      party: owners[index] ?? null,
    })),
  };
}
