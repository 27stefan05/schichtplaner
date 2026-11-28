// Grunddaten für Schicht Gelb. Fehlende Einträge werden angelegt, vorhandene nie überschrieben. Echte Namen werden bewusst NICHT im Repository
// gespeichert: Mitarbeiter legst du in der App unter "Mitarbeiter" an.
// Mit SEED_BEISPIEL=1 werden Beispiel-Mitarbeiter zum Ausprobieren angelegt.
import type { PrismaClient } from "@prisma/client";
import { DEFAULT_ANCHOR, DEFAULT_PATTERN } from "../src/lib/rhythm";

const ROLES = ["Kraftwerker", "Elektriker", "Meister"];

// Legende aus "Urlaubsplan Gelb". countsAsAbsent entspricht der Excel-Formel "Anwesende MA".
const CODES: [string, string, boolean, string][] = [
  ["A", "Anwesend", false, "#dcfce7"],
  ["W", "Warte", false, "#bbf7d0"],
  ["M", "Maschine", false, "#bbf7d0"],
  ["R", "REA", false, "#bbf7d0"],
  ["TD", "Tagdienst", false, "#e0f2fe"],
  ["U", "Urlaub", true, "#fde68a"],
  ["X", "Geplant", true, "#fef3c7"],
  ["V", "Vielleicht", true, "#fef9c3"],
  ["F", "Flexitag", true, "#fed7aa"],
  ["AZ", "AZV-Tag", true, "#fdba74"],
  ["SU", "Sonderurlaub", true, "#fcd34d"],
  ["MA", "Mehrarbeit", true, "#e9d5ff"],
  ["FS", "Vertretung Früh", true, "#bae6fd"],
  ["SS", "Vertretung Spät", true, "#7dd3fc"],
  ["NS", "Vertretung Nacht", true, "#a5b4fc"],
  ["EH", "Erste-Hilfe-Kurs", true, "#c7d2fe"],
  ["SEM", "Seminar", true, "#c4b5fd"],
  ["RU", "Ruhestunden", true, "#e5e7eb"],
  ["TZ", "Teilzeit", true, "#e5e7eb"],
  ["K", "Krank", true, "#fecaca"],
];

// Positionen aus "Einteilung Schicht": [Name, Pflicht, mehrere Personen, erlaubte Rollen]
const POSITIONS: [string, boolean, boolean, string[]][] = [
  ["Warte 1", true, false, []],
  ["Warte 2", false, false, []],
  ["Innenläufer", true, false, []],
  ["REA-Läufer", true, false, []],
  ["SE", true, true, ["Elektriker"]],
  ["6. Mann", false, false, []],
  ["Zusatz", false, true, []],
];

const EXAMPLE_EMPLOYEES: [string, string, boolean][] = [
  ["Beispiel 1", "Kraftwerker", false],
  ["Beispiel 2", "Kraftwerker", true],
  ["Beispiel 3", "Kraftwerker", false],
  ["Beispiel 4", "Kraftwerker", false],
  ["Beispiel 5", "Kraftwerker", true],
  ["Beispiel 6", "Elektriker", false],
  ["Beispiel 7", "Elektriker", true],
  ["Beispiel 8", "Meister", true],
  ["Beispiel 9", "Meister", true],
];

export async function seed(db: PrismaClient, beispiel = process.env.SEED_BEISPIEL === "1") {
  for (const [i, name] of ROLES.entries()) {
    await db.role.upsert({ where: { name }, update: {}, create: { name, sortOrder: i } });
  }
  for (const [i, [code, label, countsAsAbsent, color]] of CODES.entries()) {
    await db.dayCode.upsert({
      where: { code },
      update: {},
      create: { code, label, countsAsAbsent, color, sortOrder: i },
    });
  }
  for (const [i, [name, required, multiple, roles]] of POSITIONS.entries()) {
    await db.position.upsert({
      where: { name },
      update: {},
      create: { name, sortOrder: i, required, multiple, allowedRoles: { connect: roles.map((r) => ({ name: r })) } },
    });
  }
  await db.taskType.upsert({
    where: { name: "Feuerwehrübung" },
    update: {},
    create: { name: "Feuerwehrübung", yearlyQuota: 6, description: "Pflichtübung pro Jahr" },
  });
  await db.setting.upsert({
    where: { key: "rhythm.anchor" },
    update: {},
    create: { key: "rhythm.anchor", value: DEFAULT_ANCHOR },
  });
  await db.setting.upsert({
    where: { key: "rhythm.pattern" },
    update: {},
    create: { key: "rhythm.pattern", value: DEFAULT_PATTERN.join(" ") },
  });

  if (beispiel && (await db.employee.count()) === 0) {
    for (const [i, [lastName, role, bp]] of EXAMPLE_EMPLOYEES.entries()) {
      await db.employee.create({
        data: {
          lastName,
          role: { connect: { name: role } },
          breathingProtection: bp,
          entryDate: new Date(Date.UTC(2026, 0, 1)),
          sortOrder: i,
        },
      });
    }
  }
  console.log("Grunddaten angelegt.");
}

// Direkt aufgerufen (npm run db:seed)
if (process.argv[1]?.endsWith("seed.ts")) {
  (async () => {
    const { createClient } = await import("../src/lib/dbclient");
    const db = await createClient();
    try {
      await seed(db);
    } finally {
      await db.$disconnect();
    }
  })().catch((e) => {
    console.error(e);
    process.exit(1);
  });
}
