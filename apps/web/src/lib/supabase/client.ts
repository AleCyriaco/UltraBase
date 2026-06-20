"use client";

import { createBrowserClient } from "@supabase/ssr";
import { AUTH_COOKIE_NAME } from "./cookies";

let client: ReturnType<typeof createBrowserClient> | undefined;

export function createClient() {
  if (client) return client;

  const url = process.env.NEXT_PUBLIC_SUPABASE_URL || "http://localhost:8000";
  const key =
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "placeholder-anon-key";

  client = createBrowserClient(url, key, {
    cookieOptions: { name: AUTH_COOKIE_NAME },
  });
  return client;
}
