import { useCallback, useEffect, useMemo, useState } from "react";
import { FavoritesCtx, readLocal, toFav, writeLocal } from "./favorites";
import { useAuth } from "./auth";
import { api } from "../services/api";
import { useToast } from "../context/toast";

/** Visitante: favoritos no navegador. Logado: favoritos na conta (com importação dos locais). */
export function FavoritesProvider({ children }) {
  const { user } = useAuth();
  const toast = useToast();
  const [local, setLocal] = useState(readLocal);
  const [remote, setRemote] = useState([]);

  useEffect(() => {
    if (!user) return;
    let alive = true;
    api
      .favorites()
      .then((d) => alive && setRemote(d.items.map((i) => ({ ...toFav(i), owner: i.owner }))))
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [user]);

  const favorites = user ? remote : local;
  const ids = useMemo(() => new Set(favorites.map((f) => f.id)), [favorites]);
  const isFavorite = useCallback((id) => ids.has(id), [ids]);

  const toggle = useCallback(
    async (repo) => {
      const on = ids.has(repo.id);
      if (!user) {
        setLocal((list) => {
          const next = on ? list.filter((f) => f.id !== repo.id) : [...list, toFav(repo)];
          writeLocal(next);
          return next;
        });
        return;
      }
      setRemote((list) => (on ? list.filter((f) => f.id !== repo.id) : [...list, toFav(repo)]));
      try {
        await (on ? api.removeFavorite(repo.id) : api.addFavorite(repo.id));
      } catch (err) {
        setRemote((list) => (on ? [...list, toFav(repo)] : list.filter((f) => f.id !== repo.id)));
        toast(err.message || "Não foi possível atualizar o favorito.", "error");
      }
    },
    [ids, user, toast],
  );

  const importLocal = useCallback(async () => {
    const res = await api.importFavorites(local.map((f) => ({ id: f.id, html_url: f.html_url })));
    const d = await api.favorites();
    setRemote(d.items.map((i) => ({ ...toFav(i), owner: i.owner })));
    writeLocal([]);
    setLocal([]);
    return res;
  }, [local]);

  const value = useMemo(
    () => ({ favorites, isFavorite, toggle, importLocal, localCount: user ? local.length : 0 }),
    [favorites, isFavorite, toggle, importLocal, local.length, user],
  );
  return <FavoritesCtx.Provider value={value}>{children}</FavoritesCtx.Provider>;
}
