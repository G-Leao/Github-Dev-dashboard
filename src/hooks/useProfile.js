import { useEffect, useState } from "react";
import { supabase } from "../lib/supabaseClient";

export default function useProfile(userId) {
  const [state, setState] = useState({ userId: null, displayName: "" });
  const loading = Boolean(userId) && state.userId !== userId;
  const displayName = state.userId === userId ? state.displayName : "";

  useEffect(() => {
    if (!supabase || !userId) return;
    let cancelled = false;
    supabase
      .from("profiles")
      .select("display_name")
      .eq("id", userId)
      .maybeSingle()
      .then(({ data }) => {
        if (!cancelled) setState({ userId, displayName: data?.display_name ?? "" });
      });
    return () => {
      cancelled = true;
    };
  }, [userId]);

  async function save(name) {
    const value = name.trim();
    const { error } = await supabase
      .from("profiles")
      .upsert({ id: userId, display_name: value || null });
    if (!error) setState({ userId, displayName: value });
    return { error };
  }

  return { displayName, loading, save };
}
