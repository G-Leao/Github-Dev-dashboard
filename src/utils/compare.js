export function bestIndex(row) {
  if (!row.better || row.values.some((v) => typeof v !== "number")) return -1;
  const [a, b] = row.values;
  if (a === b) return -1;
  return (row.better === "higher" ? a > b : a < b) ? 0 : 1;
}

