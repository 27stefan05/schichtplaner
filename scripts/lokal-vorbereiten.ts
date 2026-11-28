// Bereitet den lokalen Betrieb vor (wird von start.bat aufgerufen):
// 1. legt .env mit Standardwerten an, falls sie fehlt
// 2. legt die Datenbank im Ordner "daten" an bzw. bringt sie auf den neuesten Stand
// 3. trägt die Grunddaten ein (Rollen, Positionen, Codes, Rhythmus)
// 4. löscht einen veralteten Build, damit start.bat neu baut
import { createHash, randomBytes } from "node:crypto";
import { existsSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const root = process.cwd();
const envFile = join(root, ".env");

if (!existsSync(envFile)) {
  writeFileSync(
    envFile,
    [
      "# Lokaler Betrieb: Datenbank liegt im Ordner ./daten",
      'DATABASE_URL="file:./daten"',
      "# Passwort zum Bearbeiten (bitte ändern)",
      'ADMIN_PASSWORD="gelb"',
      "# Passwort nur zum Lesen",
      'TEAM_PASSWORD="team"',
      `SESSION_SECRET="${randomBytes(32).toString("hex")}"`,
      "",
    ].join("\n"),
  );
  console.log("Einstellungsdatei .env angelegt (Passwort zum Bearbeiten: gelb).");
}
process.loadEnvFile(envFile);

function hashTree(paths: string[]): string {
  const h = createHash("sha256");
  const walk = (p: string) => {
    if (!existsSync(p)) return;
    const st = statSync(p);
    if (st.isDirectory()) for (const f of readdirSync(p).sort()) walk(join(p, f));
    else h.update(p).update(readFileSync(p));
  };
  paths.forEach((p) => walk(join(root, p)));
  return h.digest("hex");
}

/** Läuft der Schichtplaner schon? Dann nicht ein zweites Mal auf die Datenbank zugreifen. */
async function alreadyRunning(): Promise<boolean> {
  const { connect } = await import("node:net");
  return new Promise((resolve) => {
    const sock = connect(Number(process.env.PORT ?? 3000), "127.0.0.1");
    sock.once("connect", () => (sock.destroy(), resolve(true)));
    sock.once("error", () => resolve(false));
  });
}

async function main() {
  if (await alreadyRunning()) {
    console.log("Der Schichtplaner läuft bereits.");
    process.exit(2);
  }
  const { localDataDir, openLocalDb } = await import("../src/lib/dbclient");
  const dir = localDataDir();
  if (dir) {
    const pg = await openLocalDb(dir);
    await pg.exec('CREATE TABLE IF NOT EXISTS "_lokale_migrationen" (name TEXT PRIMARY KEY, am TIMESTAMPTZ DEFAULT now())');
    const done = new Set(
      (await pg.query<{ name: string }>('SELECT name FROM "_lokale_migrationen"')).rows.map((r) => r.name),
    );
    const migDir = join(root, "prisma", "migrations");
    for (const name of readdirSync(migDir).sort()) {
      const file = join(migDir, name, "migration.sql");
      if (!existsSync(file) || done.has(name)) continue;
      console.log(`Datenbank: ${name}`);
      await pg.transaction(async (tx) => {
        await tx.exec(readFileSync(file, "utf8"));
        await tx.query('INSERT INTO "_lokale_migrationen"(name) VALUES ($1)', [name]);
      });
    }
    const { PrismaClient } = await import("@prisma/client");
    const { PrismaPGlite } = await import("pglite-prisma-adapter");
    const { seed } = await import("../prisma/seed");
    const db = new PrismaClient({ adapter: new PrismaPGlite(pg) });
    await seed(db);
    await db.$disconnect();
    await pg.close();
  }

  // Build veraltet? Dann löschen, start.bat baut neu.
  const stamp = hashTree(["src", "prisma/schema.prisma", "package-lock.json", "next.config.ts", "public"]);
  const stampFile = join(root, ".next", "QUELLSTAND");
  if (existsSync(join(root, ".next")) && (!existsSync(stampFile) || readFileSync(stampFile, "utf8") !== stamp)) {
    console.log("Programm wurde geändert, wird neu gebaut ...");
    rmSync(join(root, ".next"), { recursive: true, force: true });
  }
  writeFileSync(join(root, ".quellstand"), stamp);
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
