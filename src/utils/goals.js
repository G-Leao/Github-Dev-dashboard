// Textos e agrupamentos da tela de metas. Sem React, para testar isolado.

export const STATUS = {
  done: { label: "Concluída", tone: "ok" },
  on_track: { label: "No ritmo", tone: "info" },
  behind: { label: "Atrasada", tone: "warn" },
  open: { label: "Em andamento", tone: "info" },
};

export const statusOf = (progress) => STATUS[progress.status] || STATUS.open;

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** Frase curta sobre o que falta numa meta. */
export function describeNeed(goal) {
  const { progress, unit } = goal;
  const missing = Math.max(0, progress.target - progress.current);
  if (progress.status === "done") {
    return progress.period ? "Meta batida neste período." : "Meta atingida.";
  }
  if (!progress.period) return `Faltam ${missing} ${unit}.`;
  const { days_left: left, needed_per_day: perDay } = progress.period;
  if (left <= 0) return `Último dia: faltam ${missing} ${unit}.`;
  const rest = `Faltam ${missing} ${unit} em ${plural(left + 1, "dia", "dias")}`;
  return perDay > 0 ? `${rest} (cerca de ${String(perDay).replace(".", ",")} por dia).` : `${rest}.`;
}

export const periodName = (period) => ({ week: "semana", month: "mês" })[period] || "";

/** Agrupa conquistas por perfil, mantendo as conquistadas primeiro. */
export function groupAchievements(list) {
  const groups = new Map();
  for (const a of list) {
    if (!groups.has(a.login)) groups.set(a.login, []);
    groups.get(a.login).push(a);
  }
  return [...groups].map(([login, items]) => ({
    login,
    earned: items.filter((i) => i.earned).length,
    items: [...items].sort((x, y) => Number(y.earned) - Number(x.earned)),
  }));
}

export const levelPct = (summary) =>
  summary.level_span ? Math.min(100, Math.round((summary.level_xp / summary.level_span) * 100)) : 0;
