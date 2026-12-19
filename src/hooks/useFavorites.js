import { useEffect, useState } from "react";
import { supabase } from "../lib/supabaseClient";

const KEY = "devdash:favorites";

function loadLocal() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || [];
  } catch {
    return [];
  }
}

function snapshot(repo) {
  return {
    id: repo.id,
    name: repo.name,
    description: repo.description,
    html_url: repo.html_url,
    language: repo.language,
    stargazers_count: repo.stargazers_count,
    forks_count: repo.forks_count,
    owner_login: repo.owner?.login ?? repo.owner_login ?? null,
  };
}

async function fetchRemote() {
  const { data } = await supabase
    .from("favorites")
    .select("repo")
    .order("created_at", { ascending: false });
  return (data || []).map((row) => row.repo);
}

// Visitante: favoritos no localStorage (como antes).
// Logado: favoritos na tabela "favorites" do Supabase.
export default function useFavorites(userId) {
  const [local, setLocal] = useState(loadLocal);
  const [remote, setRemote] = useState({ userId: null, items: [] });
  const useRemote = Boolean(supabase && userId);
  const remoteItems = remote.userId === userId ? remote.items : [];
  const favorites = useRemote ? remoteItems : local;

  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(local));
    } catch {
      /* ignora */
    }
  }, [local]);

  // Ao logar: importa os favoritos locais para a conta (uma vez) e carrega a lista.
  useEffect(() => {
    if (!supabase || !userId) return;
    let cancelled = false;

    async function sync() {
      const pending = loadLocal().filter((r) => typeof r?.id === "number");
      let imported = true;
      if (pending.length) {
        const { error } = await supabase.from("favorites").upsert(
          pending.map((r) => ({ repo_id: r.id, repo: r })),
          { onConflict: "user_id,repo_id", ignoreDuplicates: true },
        );
        imported = !error;
      }
      const items = await fetchRemote();
      if (!cancelled) setRemote({ userId, items });
      if (pending.length && imported) setLocal([]);
    }

    sync();
    return () => {
      cancelled = true;
    };
  }, [userId]);

  const isFavorite = (id) => favorites.some((f) => f.id === id);

  const toggle = (repo) => {
    if (!useRemote) {
      setLocal((list) =>
        list.some((f) => f.id === repo.id)
          ? list.filter((f) => f.id !== repo.id)
          : [...list, snapshot(repo)],
      );
      return;
    }

    const exists = remoteItems.some((f) => f.id === repo.id);
    setRemote({
      userId,
      items: exists
        ? remoteItems.filter((f) => f.id !== repo.id)
        : [snapshot(repo), ...remoteItems],
    });

    const request = exists
      ? supabase.from("favorites").delete().eq("repo_id", repo.id)
      : supabase.from("favorites").insert({ repo_id: repo.id, repo: snapshot(repo) });

    // Se o banco recusar, volta para o estado real salvo.
    request.then(({ error }) => {
      if (error) fetchRemote().then((items) => setRemote({ userId, items }));
    });
  };

  return { favorites, isFavorite, toggle };
}
