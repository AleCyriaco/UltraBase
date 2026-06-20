// Shared auth cookie name. Pinned so the browser client (which uses the public
// URL host, e.g. "localhost") and the server/middleware clients (which use the
// internal URL host, e.g. "kong") read and write the SAME cookie. Without this,
// @supabase/ssr derives the cookie name from the URL host (sb-<host>-auth-token),
// so a localhost-vs-kong mismatch makes the server never see the session,
// causing a redirect loop / stuck "Signing in…".
export const AUTH_COOKIE_NAME = "sb-ultrabase-auth-token";
