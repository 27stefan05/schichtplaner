import type { PrismaClient } from "@prisma/client";
import { createClient } from "./dbclient";

// Eine einzige Verbindung pro Serverprozess. Bei der lokalen Ordner-Datenbank ist das
// Pflicht, denn zwei gleichzeitige Zugriffe auf denselben Ordner würden ihn beschädigen.
const g = globalThis as unknown as { __schichtplanerDb?: Promise<PrismaClient> };

export const db: PrismaClient = await (g.__schichtplanerDb ??= createClient());
