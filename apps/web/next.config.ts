import type { NextConfig } from "next";

// The browser calls the app's own origin at /api/* (e.g. /api/projects).
// Proxy those to the FastAPI service. This rewrite runs server-side inside the
// web container, so it can reach the API over the Docker network. FastAPI mounts
// its routers under the /api prefix, so the destination keeps /api intact
// (going direct to the API avoids Kong's strip_path stripping /api).
const API_PROXY_URL = process.env.API_PROXY_URL || "http://api:8000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${API_PROXY_URL}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
