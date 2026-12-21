export const formatNumber = (n = 0) => new Intl.NumberFormat("pt-BR").format(n ?? 0);

export const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleDateString("pt-BR", { month: "short", year: "numeric" }) : "";

export const formatDay = (iso) => (iso ? new Date(`${iso.slice(0, 10)}T12:00:00`).toLocaleDateString("pt-BR") : "");

export const formatDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "";

export function daysAgo(iso, now = Date.now()) {
  if (!iso) return null;
  return Math.max(0, Math.floor((now - new Date(iso).getTime()) / 86_400_000));
}

export function relativeDays(iso, now = Date.now()) {
  const d = daysAgo(iso, now);
  if (d === null) return "sem registro";
  if (d === 0) return "hoje";
  if (d === 1) return "ontem";
  if (d < 60) return `há ${d} dias`;
  if (d < 730) return `há ${Math.floor(d / 30)} meses`;
  return `há ${Math.floor(d / 365)} anos`;
}

export const signed = (n) => (n > 0 ? `+${formatNumber(n)}` : formatNumber(n));

export const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
export const monthLabel = (ym) => {
  const [y, m] = ym.split("-");
  return `${MONTHS[Number(m) - 1]}/${y.slice(2)}`;
};

export function heatLevel(n) {
  return n === 0 ? 0 : n < 3 ? 1 : n < 6 ? 2 : n < 10 ? 3 : 4;
}

export function downloadFile(name, content, type = "text/plain") {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
