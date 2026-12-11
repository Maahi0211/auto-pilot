import type { NextConfig } from "next";

const API = process.env.AUTOPILOT_API_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  // Stops Next writing instructions for coding agents (AGENTS.md) into this folder.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // Compression would hold back server-sent events.
  compress: false,
  poweredByHeader: false,
  // The browser talks only to the portal, so the session cookie stays same-origin.
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${API}/api/v1/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Content-Type-Options", value: "nosniff" },
        ],
      },
    ];
  },
};

export default config;
