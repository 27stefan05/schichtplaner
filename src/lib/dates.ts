// Alle Tage werden als reine Kalenderdaten behandelt (UTC Mitternacht),
// damit es keine Verschiebungen durch Zeitzonen oder Sommerzeit gibt.

export const WEEKDAYS_SHORT = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
export const MONTHS = [
  "Januar", "Februar", "März", "April", "Mai", "Juni",
  "Juli", "August", "September", "Oktober", "November", "Dezember",
];

/** "2026-11-28" -> Date (UTC Mitternacht). Wirft bei ungültiger Eingabe. */
export function parseDay(value: string): Date {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!m) throw new Error(`Ungültiges Datum: ${value}`);
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  if (toDayString(d) !== value) throw new Error(`Ungültiges Datum: ${value}`);
  return d;
}

/** Wie parseDay, aber mit Ersatzwert statt Fehler. */
export function parseDayOr(value: string | undefined | null, fallback: Date): Date {
  if (!value) return fallback;
  try {
    return parseDay(value);
  } catch {
    return fallback;
  }
}

export function toDayString(d: Date): string {
  return d.toISOString().slice(0, 10);
}

export function addDays(d: Date, n: number): Date {
  return new Date(d.getTime() + n * 86_400_000);
}

export function diffDays(a: Date, b: Date): number {
  return Math.round((a.getTime() - b.getTime()) / 86_400_000);
}

/** Heute in deutscher Zeit, als Kalendertag. */
export function today(): Date {
  const s = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Berlin",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
  return parseDay(s);
}

/** Montag der Woche, in der d liegt. */
export function startOfWeek(d: Date): Date {
  const wd = d.getUTCDay(); // 0 = So
  return addDays(d, wd === 0 ? -6 : 1 - wd);
}

export function daysInRange(start: Date, count: number): Date[] {
  return Array.from({ length: count }, (_, i) => addDays(start, i));
}

export function monthDays(year: number, month0: number): Date[] {
  const first = new Date(Date.UTC(year, month0, 1));
  const n = new Date(Date.UTC(year, month0 + 1, 0)).getUTCDate();
  return daysInRange(first, n);
}

export function formatDay(d: Date): string {
  return `${WEEKDAYS_SHORT[d.getUTCDay()]} ${String(d.getUTCDate()).padStart(2, "0")}.${String(
    d.getUTCMonth() + 1,
  ).padStart(2, "0")}.`;
}

export function formatDate(d: Date): string {
  return `${String(d.getUTCDate()).padStart(2, "0")}.${String(d.getUTCMonth() + 1).padStart(2, "0")}.${d.getUTCFullYear()}`;
}

export function isWeekend(d: Date): boolean {
  const wd = d.getUTCDay();
  return wd === 0 || wd === 6;
}

/** ISO-Kalenderwoche */
export function isoWeek(d: Date): number {
  const t = new Date(d.getTime());
  const wd = t.getUTCDay() || 7;
  t.setUTCDate(t.getUTCDate() + 4 - wd);
  const yearStart = new Date(Date.UTC(t.getUTCFullYear(), 0, 1));
  return Math.ceil((diffDays(t, yearStart) + 1) / 7);
}
