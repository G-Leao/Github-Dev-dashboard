import { useCallback, useEffect, useState } from "react";
import { supabase } from "../lib/supabaseClient";

const LIMIT = 15;
const COLUMNS = "id, username, searched_at";

// Histórico individual: só existe para usuários logados.
export default function useSearchHistory(userId) {
  const [state, setState] = useState({ userId: null, items: [] });
  const items = state.userId === userId ? state.items : [];

  useEffect(() => {
    if (!supabase || !userId) return;
    let cancelled = false;
    supabase
      .from("search_history")
      .select(COLUMNS)
      .order("searched_at", { ascending: false })
      .limit(LIMIT)
      .then(({ data }) => {
        if (!cancelled) setState({ userId, items: data || [] });
      });
    return () => {
      cancelled = true;
    };
  }, [userId]);

  // Mantém cada usuário uma vez só, sempre o mais recente no topo.
  const add = useCallback(
    async (username) => {
      if (!supabase || !userId) return;
      await supabase.from("search_history").delete().eq("username", username);
      const { data, error } = await supabase
        .from("search_history")
        .insert({ username })
        .select(COLUMNS)
        .single();
      if (error) return;
      setState((s) => {
        const previous = s.userId === userId ? s.items : [];
        return {
          userId,
          items: [data, ...previous.filter((i) => i.username !== username)].slice(0, LIMIT),
        };
      });
    },
    [userId],
  );

  const clear = useCallback(async () => {
    if (!supabase || !userId) return;
    const { error } = await supabase.from("search_history").delete().eq("user_id", userId);
    if (!error) setState({ userId, items: [] });
  }, [userId]);

  return { items, add, clear };
}
