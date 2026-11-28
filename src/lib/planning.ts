import { db } from "./db";
import { addDays, toDayString } from "./dates";
import { isActiveOn } from "./quota";
import { getRhythm } from "./settings";
import { shiftOn, type ShiftKind } from "./rhythm";

export type EmployeeRow = Awaited<ReturnType<typeof loadEmployees>>[number];

export async function loadEmployees() {
  return db.employee.findMany({
    include: { role: true },
    orderBy: [{ role: { sortOrder: "asc" } }, { sortOrder: "asc" }, { lastName: "asc" }],
  });
}

export function displayName(e: { firstName: string | null; lastName: string }) {
  return e.firstName ? `${e.lastName}, ${e.firstName}` : e.lastName;
}

export type DayInfo = {
  date: Date;
  key: string;
  shift: ShiftKind;
  /** employeeId -> Code */
  codes: Map<number, string>;
  active: EmployeeRow[];
  present: EmployeeRow[];
  absent: { employee: EmployeeRow; code: string }[];
  breathingPresent: number;
};

/** Lädt alles, was für einen Zeitraum an Planungsdaten gebraucht wird. */
export async function loadRange(start: Date, days: number) {
  const end = addDays(start, days - 1);
  const [rhythm, employees, entries, codes, assignments, positions, shiftTasks, periods] =
    await Promise.all([
      getRhythm(),
      loadEmployees(),
      db.dayEntry.findMany({ where: { date: { gte: start, lte: end } } }),
      db.dayCode.findMany({ orderBy: { sortOrder: "asc" } }),
      db.assignment.findMany({ where: { date: { gte: start, lte: end } } }),
      db.position.findMany({ include: { allowedRoles: true }, orderBy: { sortOrder: "asc" } }),
      db.shiftTask.findMany({ where: { date: { gte: start, lte: end } }, orderBy: { id: "asc" } }),
      db.period.findMany({ where: { start: { lte: end }, end: { gte: start } }, orderBy: { start: "asc" } }),
    ]);

  const absentCodes = new Set(codes.filter((c) => c.countsAsAbsent).map((c) => c.code));
  const byDay = new Map<string, Map<number, string>>();
  for (const e of entries) {
    const k = toDayString(e.date);
    if (!byDay.has(k)) byDay.set(k, new Map());
    byDay.get(k)!.set(e.employeeId, e.code);
  }

  const dayInfos: DayInfo[] = [];
  for (let i = 0; i < days; i++) {
    const date = addDays(start, i);
    const key = toDayString(date);
    const dayCodes = byDay.get(key) ?? new Map<number, string>();
    const active = employees.filter((e) => isActiveOn(date, e.entryDate, e.exitDate));
    const present = active.filter((e) => !absentCodes.has(dayCodes.get(e.id) ?? ""));
    const absent = active
      .filter((e) => absentCodes.has(dayCodes.get(e.id) ?? ""))
      .map((e) => ({ employee: e, code: dayCodes.get(e.id)! }));
    dayInfos.push({
      date,
      key,
      shift: shiftOn(date, rhythm),
      codes: dayCodes,
      active,
      present,
      absent,
      breathingPresent: present.filter((e) => e.breathingProtection).length,
    });
  }

  const assignmentsByDay = new Map<string, typeof assignments>();
  for (const a of assignments) {
    const k = toDayString(a.date);
    if (!assignmentsByDay.has(k)) assignmentsByDay.set(k, []);
    assignmentsByDay.get(k)!.push(a);
  }

  return { rhythm, employees, codes, positions, dayInfos, assignmentsByDay, shiftTasks, periods };
}

export function canHold(
  position: { allowedRoles: { id: number }[] },
  employee: { roleId: number },
): boolean {
  return position.allowedRoles.length === 0 || position.allowedRoles.some((r) => r.id === employee.roleId);
}
