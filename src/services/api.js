// Cliente da API do backend (/api/v1). Cookies de sessão vão junto (mesma origem via proxy).
import { useSyncExternalStore } from "react";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(code, message, status = 0, extra = {}) {
    super(message);
    this.code = code;
    this.status = status;
    this.extra = extra;
  }
}

let rate = null;
const listeners = new Set();
const setRate = (r) => {
  rate = r;
  listeners.forEach((l) => l());
};
export const useGithubRate = () =>
  useSyncExternalStore(
    (cb) => (listeners.add(cb), () => listeners.delete(cb)),
    () => rate,
  );

export async function toApiError(response) {
  const data = await response.json().catch(() => ({}));
  const e = data.error || {};
  return new ApiError(e.code || "REQUEST_FAILED", e.message || "A requisição falhou.", response.status, e);
}

// Cold start (Fase 3): o servidor gratuito dorme sem uso e a primeira
// chamada pode falhar ou voltar 502/503 enquanto ele acorda. Leitura (GET)
// tenta de novo com espera crescente; escrita nunca repete sozinha.
export const RETRY_DELAYS_MS = [1500, 4000];

const sleep = (ms, signal) =>
  new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(signal.reason ?? new DOMException("Aborted", "AbortError"));
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener(
      "abort",
      () => {
        clearTimeout(timer);
        reject(signal.reason ?? new DOMException("Aborted", "AbortError"));
      },
      { once: true },
    );
  });

export async function request(path, { method = "GET", body, signal } = {}) {
  const attempts = method === "GET" ? RETRY_DELAYS_MS.length + 1 : 1;
  for (let attempt = 0; ; attempt++) {
    let response;
    try {
      response = await fetch(`${BASE}${path}`, {
        method,
        signal,
        credentials: "include",
        headers: body ? { "Content-Type": "application/json" } : undefined,
        body: body ? JSON.stringify(body) : undefined,
      });
    } catch (err) {
      if (err.name === "AbortError") throw err;
      if (attempt < attempts - 1) {
        await sleep(RETRY_DELAYS_MS[attempt], signal);
        continue;
      }
      throw new ApiError("NETWORK", "Não foi possível falar com o servidor.");
    }
    if (!response.ok) {
      const waking = [502, 503, 504].includes(response.status);
      if (waking && attempt < attempts - 1) {
        await sleep(RETRY_DELAYS_MS[attempt], signal);
        continue;
      }
      throw await toApiError(response);
    }
    const data = await response.json().catch(() => ({}));
    if (data?.meta?.rate) setRate(data.meta.rate);
    return data;
  }
}

const enc = encodeURIComponent;
const qs = (o) => {
  const p = new URLSearchParams(Object.entries(o).filter(([, v]) => v !== undefined && v !== null));
  return p.size ? `?${p}` : "";
};

export const api = {
  config: () => request("/auth/config"),
  me: () => request("/auth/me"),
  register: (email, password, acceptance) =>
    request("/auth/register", { method: "POST", body: { email, password, ...acceptance } }),
  acceptLegal: (acceptance) => request("/auth/legal-acceptance", { method: "POST", body: acceptance }),
  login: (email, password) => request("/auth/login", { method: "POST", body: { email, password } }),
  devLogin: (login) => request("/auth/dev-login", { method: "POST", body: { login } }),
  updateProfile: (name) => request("/auth/profile", { method: "PATCH", body: { name } }),
  changePassword: (current, next) => request("/auth/password", { method: "POST", body: { current, new: next } }),
  logout: () => request("/auth/logout", { method: "POST" }),

  profile: (login, opts) => request(`/profiles/${enc(login)}${qs({ force: opts?.force })}`, opts),
  repos: (login, s) => request(`/profiles/${enc(login)}/repos`, { signal: s }),
  overview: (login, includeForks, s) => request(`/profiles/${enc(login)}/overview${qs({ include_forks: includeForks })}`, { signal: s }),
  activity: (login, s) => request(`/profiles/${enc(login)}/activity`, { signal: s }),
  history: (login, days = 180, s) => request(`/profiles/${enc(login)}/history${qs({ days })}`, { signal: s }),
  review: (login, s) => request(`/profiles/${enc(login)}/review`, { signal: s }),
  stack: (login, s) => request(`/profiles/${enc(login)}/stack`, { signal: s }),
  report: (login, period, s) => request(`/profiles/${enc(login)}/report${qs({ period })}`, { signal: s }),
  repoAnalysis: (owner, name, s) => request(`/repos/${enc(owner)}/${enc(name)}/analysis`, { signal: s }),
  compareProfiles: (a, b, s) => request(`/compare/profiles${qs({ a, b })}`, { signal: s }),
  compareRepos: (a, b, s) => request(`/compare/repos${qs({ a, b })}`, { signal: s }),

  favorites: () => request("/me/favorites"),
  addFavorite: (id) => request(`/me/favorites/${id}`, { method: "PUT" }),
  removeFavorite: (id) => request(`/me/favorites/${id}`, { method: "DELETE" }),
  importFavorites: (items) => request("/me/favorites/import", { method: "POST", body: { items } }),
  searches: () => request("/me/searches"),
  clearSearches: () => request("/me/searches", { method: "DELETE" }),
  watchlist: () => request("/me/watchlist"),
  watch: (login) => request(`/me/watchlist/${enc(login)}`, { method: "PUT" }),
  unwatch: (login) => request(`/me/watchlist/${enc(login)}`, { method: "DELETE" }),
  seen: (login) => request(`/me/watchlist/${enc(login)}/seen`, { method: "POST" }),
  goals: () => request("/me/goals"),
  createGoal: (body) => request("/me/goals", { method: "POST", body }),
  updateGoal: (id, body) => request(`/me/goals/${id}`, { method: "PATCH", body }),
  deleteGoal: (id) => request(`/me/goals/${id}`, { method: "DELETE" }),
  preferences: () => request("/me/preferences"),
  savePreferences: (p) => request("/me/preferences", { method: "PUT", body: p }),
  exportData: () => request("/me/export"),
  deleteAccount: (password) =>
    request("/me/", { method: "DELETE", body: { confirm: "EXCLUIR", password: password || undefined } }),

  aiPresets: () => request("/ai/presets"),
  aiQuota: () => request("/ai/quota"),
};

// Mensagens por código de erro (o servidor também manda `message`; estas cobrem o que merece texto próprio).
export const ERROR_TEXT = {
  NOT_FOUND: ["Não encontrado", "Verifique o nome e tente novamente."],
  GITHUB_RATE_LIMIT: ["Limite da API do GitHub atingido", "Aguarde um pouco ou configure um token no servidor."],
  GITHUB_UNAVAILABLE: ["GitHub indisponível", "Não foi possível falar com o GitHub agora."],
  RATE_LIMITED: ["Muitas requisições", "Aguarde um instante e tente de novo."],
  NETWORK: ["Servidor inacessível", "O backend está rodando? Confira a conexão."],
  VALIDATION_ERROR: ["Dados inválidos", "Confira o que foi digitado."],
};

export function describeError(err) {
  const known = ERROR_TEXT[err?.code];
  if (known) return known;
  return ["Não foi possível carregar", err?.message || "Confira sua conexão e tente novamente."];
}
