/**
 * Última resposta de perfil guardada neste navegador (Fase 3, cold start).
 * Enquanto a API acorda, a tela mostra essa versão com aviso de que está
 * atualizando, em vez de só skeleton/erro. É dado público do GitHub já
 * exibido na tela; nada de sessão ou conta entra aqui.
 */

const PREFIX = "devdash:overview:";
const MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000;

const keyFor = (login, includeForks) => `${PREFIX}${String(login).toLowerCase()}:${includeForks ? "forks" : "own"}`;

export function loadCachedOverview(login, includeForks, now = Date.now()) {
  try {
    const raw = localStorage.getItem(keyFor(login, includeForks));
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed?.data?.profile || !parsed.data.totals || typeof parsed.savedAt !== "number") return null;
    if (now - parsed.savedAt > MAX_AGE_MS) return null;
    return parsed; // { data, savedAt }
  } catch {
    return null;
  }
}

export function saveCachedOverview(login, includeForks, data, now = Date.now()) {
  try {
    localStorage.setItem(keyFor(login, includeForks), JSON.stringify({ data, savedAt: now }));
  } catch {
    /* sem armazenamento ou cheio: a tela funciona sem o cache */
  }
}
