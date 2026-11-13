import type { NextConfig } from "next";

// The browser only ever talks to this Next.js server. Anything under /api/ is
// forwarded to FastAPI, so the API needs no CORS settings.
const nextConfig: NextConfig = {
  async rewrites() {
    return [
      { source: "/api/:path*", destination: "http://127.0.0.1:8000/:path*" },
    ];
  },
};

export default nextConfig;
