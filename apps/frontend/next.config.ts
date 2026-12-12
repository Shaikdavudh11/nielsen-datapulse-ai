import type { NextConfig } from "next";
import { getApiBaseUrl } from "./src/lib/api/config";

const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
  reactStrictMode: true,
  turbopack: { root: process.cwd() },
  env: { NEXT_PUBLIC_API_BASE_URL: getApiBaseUrl() },
};

export default nextConfig;
