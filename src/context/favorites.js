import { createContext, useContext } from "react";

const KEY = "devdash:favorites";
export const FavoritesCtx = createContext(null);
export const useFavorites = () => useContext(FavoritesCtx);

export const readLocal = () => {
  try {
    const v = JSON.parse(localStorage.getItem(KEY));
    return Array.isArray(v) ? v : [];
  } catch {
    return [];
  }
};
export const writeLocal = (list) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(list));
  } catch {
    /* armazenamento indisponível */
  }
};

// Normaliza os dois formatos (localStorage antigo em formato GitHub e resposta da API).
export const toFav = (r) => ({
  id: r.id,
  name: r.name,
  description: r.description,
  html_url: r.html_url,
  language: r.language,
  stars: r.stars ?? r.stargazers_count ?? 0,
  forks: r.forks ?? r.forks_count ?? 0,
  owner: r.owner,
  full_name: r.full_name,
});

