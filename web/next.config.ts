import type { NextConfig } from "next";

// The browser talks only to this app; /api is passed on to the Python API.
const config: NextConfig = {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${process.env.AUTOPILOT_API ?? "http://127.0.0.1:8765"}/api/:path*` }];
  },
};

export default config;
