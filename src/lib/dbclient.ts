import { PrismaClient } from "@prisma/client";

/**
 * Zwei Betriebsarten:
 * - DATABASE_URL="file:./daten"  -> lokale Datenbank als Ordner (PGlite), ohne Installation
 * - DATABASE_URL="postgresql://..." -> normaler PostgreSQL-Server (z. B. Supabase)
 */
export function localDataDir(): string | null {
  const url = process.env.DATABASE_URL ?? "";
  return url.startsWith("file:") ? url.slice("file:".length) : null;
}

export async function openLocalDb(dir: string) {
  const { PGlite } = await import("@electric-sql/pglite");
  return PGlite.create(dir);
}

export async function createClient(): Promise<PrismaClient> {
  const dir = localDataDir();
  if (!dir) return new PrismaClient();
  const { PrismaPGlite } = await import("pglite-prisma-adapter");
  const pglite = await openLocalDb(dir);
  return new PrismaClient({ adapter: new PrismaPGlite(pglite) });
}
