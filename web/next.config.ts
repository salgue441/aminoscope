import type { NextConfig } from "next";

const staticExport = process.env.NEXT_PUBLIC_DATA_MODE === "static";
const gateway = process.env.GATEWAY_URL ?? "http://127.0.0.1:8080";

const shared: NextConfig = {
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

const nextConfig: NextConfig = staticExport
  ? {
      ...shared,
      // Backend-free showcase: pre-rendered pages plus /demo-data.json. Cache Components do not
      // support static export yet.
      output: "export",
      images: { unoptimized: true },
    }
  : {
      ...shared,
      cacheComponents: true,
      partialPrefetching: true,
      // The browser only ever talks to Next; Next forwards to the Go gateway.
      async rewrites() {
        return [{ source: "/api/gateway/:path*", destination: `${gateway}/api/v1/:path*` }];
      },
    };

export default nextConfig;
