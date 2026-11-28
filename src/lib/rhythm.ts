import { diffDays, parseDay } from "./dates";

export type ShiftKind = "F" | "S" | "N" | "F12" | "N12" | "-";

export const SHIFT_LABEL: Record<ShiftKind, string> = {
  F: "Früh",
  S: "Spät",
  N: "Nacht",
  F12: "Früh 12h",
  N12: "Nacht 12h",
  "-": "Frei",
};

export const SHIFT_COLOR: Record<ShiftKind, string> = {
  F: "bg-amber-100 text-amber-900",
  S: "bg-sky-100 text-sky-900",
  N: "bg-indigo-200 text-indigo-950",
  F12: "bg-amber-200 text-amber-950",
  N12: "bg-indigo-300 text-indigo-950",
  "-": "bg-gray-100 text-gray-500",
};

/**
 * 28-Tage-Rhythmus der Schicht Gelb, abgelesen aus "Urlaubsplan Gelb" 2026, Zeile 3.
 * Im Excel: FS = Früh, SS = Spät, NS = Nacht, FSS = Früh 12h, NSS = Nacht 12h.
 * Tag 0 ist der 02.01.2026.
 */
export const DEFAULT_PATTERN: ShiftKind[] = [
  "F", "F", "F12", "S", "S", "N", "N", "-", "-", "-",
  "F", "F", "S", "S", "N", "N", "N12", "-", "-",
  "F", "F", "S", "S", "-", "N", "N", "-", "-",
];
export const DEFAULT_ANCHOR = "2026-01-02";

export type Rhythm = { anchor: Date; pattern: ShiftKind[] };

export const DEFAULT_RHYTHM: Rhythm = {
  anchor: parseDay(DEFAULT_ANCHOR),
  pattern: DEFAULT_PATTERN,
};

export function shiftOn(day: Date, rhythm: Rhythm = DEFAULT_RHYTHM): ShiftKind {
  const n = rhythm.pattern.length;
  const idx = ((diffDays(day, rhythm.anchor) % n) + n) % n;
  return rhythm.pattern[idx];
}

export function isWorkday(kind: ShiftKind): boolean {
  return kind !== "-";
}

export function parsePattern(text: string): ShiftKind[] {
  const valid = new Set<string>(Object.keys(SHIFT_LABEL));
  const parts = text.split(/[\s,]+/).filter(Boolean);
  if (parts.length === 0) throw new Error("Rhythmus ist leer");
  for (const p of parts) if (!valid.has(p)) throw new Error(`Unbekannte Schicht: ${p}`);
  return parts as ShiftKind[];
}
