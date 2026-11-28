import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // PGlite bringt eigene WebAssembly-Dateien mit und darf nicht gebündelt werden
  serverExternalPackages: ["@electric-sql/pglite", "pglite-prisma-adapter"],
};

export default nextConfig;
