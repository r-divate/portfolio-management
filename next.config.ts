import type { NextConfig } from "next";
import fs from "node:fs";
import path from "node:path";

function loadRootEnvFallback() {
  const rootEnvPath = path.resolve(__dirname, ".env");
  if (!fs.existsSync(rootEnvPath)) return;

  const content = fs.readFileSync(rootEnvPath, "utf8");
  for (const line of content.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const eqIndex = trimmed.indexOf("=");
    if (eqIndex < 1) continue;
    const key = trimmed.slice(0, eqIndex).trim();
    const value = trimmed.slice(eqIndex + 1).trim().replace(/^['"]|['"]$/g, "");
    if (!process.env[key]) {
      process.env[key] = value;
    }
  }
}

loadRootEnvFallback();

const nextConfig: NextConfig = {
  reactStrictMode: true,
  outputFileTracingRoot: __dirname
};

export default nextConfig;
