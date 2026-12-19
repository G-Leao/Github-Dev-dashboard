import { createClient } from "@supabase/supabase-js";

const url = import.meta.env.VITE_SUPABASE_URL;
const key = import.meta.env.VITE_SUPABASE_ANON_KEY;

// Sem as variáveis, o app continua 100% público (supabase = null).
export const supabase = url && key ? createClient(url, key) : null;
