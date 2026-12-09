import type { NextConfig } from "next";

// The browser only ever talks to this Next.js server; /api/* is proxied to FastAPI.
// One origin means no CORS and one URL to expose through a tunnel (docs/deploy.md).
// Rewrites are resolved at build time, so the Docker build passes BACKEND_URL.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // Self-contained server bundle for the Docker image.
  output: "standalone",
  experimental: {
    // Uploads go through the proxy: allow the backend's 20 MB file limit plus form overhead.
    proxyClientMaxBodySize: "25mb",
    // Streamed answers can run for minutes on a slow model.
    proxyTimeout: 300_000,
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
