import { db } from "./db";
import { parseDay } from "./dates";
import { DEFAULT_RHYTHM, parsePattern, type Rhythm } from "./rhythm";

export async function getRhythm(): Promise<Rhythm> {
  const rows = await db.setting.findMany({ where: { key: { in: ["rhythm.anchor", "rhythm.pattern"] } } });
  const map = new Map(rows.map((r) => [r.key, r.value]));
  try {
    return {
      anchor: map.has("rhythm.anchor") ? parseDay(map.get("rhythm.anchor")!) : DEFAULT_RHYTHM.anchor,
      pattern: map.has("rhythm.pattern") ? parsePattern(map.get("rhythm.pattern")!) : DEFAULT_RHYTHM.pattern,
    };
  } catch {
    return DEFAULT_RHYTHM;
  }
}
