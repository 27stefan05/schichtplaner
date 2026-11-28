import { diffDays } from "./dates";

/**
 * Pflichtanzahl für ein Jahr, anteilig für Mitarbeiter, die mitten im Jahr
 * kommen oder gehen. Kaufmännisch gerundet.
 */
export function proratedQuota(
  yearlyQuota: number,
  year: number,
  entryDate: Date,
  exitDate: Date | null,
): number {
  const yearStart = new Date(Date.UTC(year, 0, 1));
  const yearEnd = new Date(Date.UTC(year, 11, 31));
  const start = entryDate > yearStart ? entryDate : yearStart;
  const end = exitDate && exitDate < yearEnd ? exitDate : yearEnd;
  if (end < start) return 0;
  const daysInYear = diffDays(yearEnd, yearStart) + 1;
  const activeDays = diffDays(end, start) + 1;
  if (activeDays >= daysInYear) return yearlyQuota;
  return Math.round((yearlyQuota * activeDays) / daysInYear);
}

export function isActiveOn(day: Date, entryDate: Date, exitDate: Date | null): boolean {
  return entryDate <= day && (!exitDate || day <= exitDate);
}
