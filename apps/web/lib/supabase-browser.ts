import { createClient, type SupabaseClient } from "@supabase/supabase-js";

let client: SupabaseClient | null = null;

function getEnv() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  return { url, anonKey };
}

export function hasSupabaseBrowserEnv(): boolean {
  const { url, anonKey } = getEnv();
  return Boolean(url && anonKey);
}

export function getSupabaseBrowserClient(): SupabaseClient {
  const { url, anonKey } = getEnv();
  if (!url || !anonKey) {
    throw new Error("Supabase env is missing. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY.");
  }

  if (!client) {
    client = createClient(url, anonKey);
  }

  return client;
}
