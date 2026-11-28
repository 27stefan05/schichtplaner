"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { clearSession, requireAdmin } from "@/lib/auth";
import { db } from "@/lib/db";
import { parseDay } from "@/lib/dates";
import { parsePattern } from "@/lib/rhythm";

function str(fd: FormData, key: string): string {
  return String(fd.get(key) ?? "").trim();
}
function optStr(fd: FormData, key: string): string | null {
  const v = str(fd, key);
  return v === "" ? null : v;
}
function int(fd: FormData, key: string): number {
  const n = Number(str(fd, key));
  if (!Number.isInteger(n)) throw new Error(`Ungültige Zahl: ${key}`);
  return n;
}

export async function logout() {
  await clearSession();
  redirect("/login");
}

// ---------- Mitarbeiter ----------

export async function saveEmployee(fd: FormData) {
  await requireAdmin();
  const id = optStr(fd, "id");
  const exit = optStr(fd, "exitDate");
  const data = {
    firstName: optStr(fd, "firstName"),
    lastName: str(fd, "lastName"),
    personnelNo: optStr(fd, "personnelNo"),
    roleId: int(fd, "roleId"),
    breathingProtection: fd.get("breathingProtection") === "on",
    entryDate: parseDay(str(fd, "entryDate")),
    exitDate: exit ? parseDay(exit) : null,
    sortOrder: Number(str(fd, "sortOrder") || 0),
  };
  if (!data.lastName) throw new Error("Nachname fehlt");
  if (data.exitDate && data.exitDate < data.entryDate) throw new Error("Austritt liegt vor dem Eintritt");
  if (id) await db.employee.update({ where: { id: Number(id) }, data });
  else await db.employee.create({ data });
  revalidatePath("/", "layout");
}

export async function deleteEmployee(fd: FormData) {
  await requireAdmin();
  if (fd.get("confirm") !== "on") throw new Error("Bitte Löschen bestätigen");
  await db.employee.delete({ where: { id: int(fd, "id") } });
  revalidatePath("/", "layout");
}

export async function addRole(fd: FormData) {
  await requireAdmin();
  const name = str(fd, "name");
  if (!name) return;
  const count = await db.role.count();
  await db.role.create({ data: { name, sortOrder: count } });
  revalidatePath("/mitarbeiter");
}

// ---------- Urlaubsplan ----------

/** Speichert alle Zellen eines Monats. Feldnamen: c_<mitarbeiterId>_<YYYY-MM-DD> */
export async function saveDayEntries(fd: FormData) {
  await requireAdmin();
  const ops = [];
  for (const [key, raw] of fd.entries()) {
    const m = /^c_(\d+)_(\d{4}-\d{2}-\d{2})$/.exec(key);
    if (!m) continue;
    const employeeId = Number(m[1]);
    const date = parseDay(m[2]);
    const code = String(raw);
    if (code === "") {
      ops.push(db.dayEntry.deleteMany({ where: { employeeId, date } }));
    } else {
      ops.push(
        db.dayEntry.upsert({
          where: { employeeId_date: { employeeId, date } },
          update: { code },
          create: { employeeId, date, code },
        }),
      );
    }
  }
  await db.$transaction(ops);
  revalidatePath("/", "layout");
}

export async function addPeriod(fd: FormData) {
  await requireAdmin();
  const start = parseDay(str(fd, "start"));
  const end = parseDay(str(fd, "end"));
  if (end < start) throw new Error("Ende liegt vor dem Anfang");
  await db.period.create({ data: { kind: str(fd, "kind"), start, end, note: optStr(fd, "note") } });
  revalidatePath("/", "layout");
}

export async function deletePeriod(fd: FormData) {
  await requireAdmin();
  await db.period.delete({ where: { id: int(fd, "id") } });
  revalidatePath("/", "layout");
}

// ---------- Einteilung ----------

/** Speichert die Einteilung eines Tages. Feldnamen: p_<positionId> (mehrfach möglich) */
export async function saveAssignments(fd: FormData) {
  await requireAdmin();
  const date = parseDay(str(fd, "date"));
  const rows: { date: Date; positionId: number; employeeId: number }[] = [];
  const seen = new Set<string>();
  for (const [key, raw] of fd.entries()) {
    const m = /^p_(\d+)$/.exec(key);
    if (!m || raw === "") continue;
    const positionId = Number(m[1]);
    const employeeId = Number(raw);
    const k = `${positionId}_${employeeId}`;
    if (seen.has(k)) continue;
    seen.add(k);
    rows.push({ date, positionId, employeeId });
  }
  await db.$transaction([
    db.assignment.deleteMany({ where: { date } }),
    db.assignment.createMany({ data: rows }),
  ]);
  revalidatePath("/", "layout");
}

/** Übernimmt die Einteilung vom gleichen Schichttag der Vorlage (z. B. 28 Tage vorher). */
export async function copyAssignments(fd: FormData) {
  await requireAdmin();
  const from = parseDay(str(fd, "from"));
  const to = parseDay(str(fd, "to"));
  const source = await db.assignment.findMany({ where: { date: from } });
  await db.$transaction([
    db.assignment.deleteMany({ where: { date: to } }),
    db.assignment.createMany({
      data: source.map((a) => ({ date: to, positionId: a.positionId, employeeId: a.employeeId })),
    }),
  ]);
  revalidatePath("/", "layout");
}

// ---------- Aufgaben ----------

export async function saveTaskType(fd: FormData) {
  await requireAdmin();
  const id = optStr(fd, "id");
  const quota = optStr(fd, "yearlyQuota");
  const data = {
    name: str(fd, "name"),
    description: optStr(fd, "description"),
    yearlyQuota: quota ? Number(quota) : null,
    onlyBreathingProtection: fd.get("onlyBreathingProtection") === "on",
  };
  if (!data.name) throw new Error("Name fehlt");
  if (id) await db.taskType.update({ where: { id: Number(id) }, data });
  else await db.taskType.create({ data });
  revalidatePath("/aufgaben");
}

export async function deleteTaskType(fd: FormData) {
  await requireAdmin();
  await db.taskType.delete({ where: { id: int(fd, "id") } });
  revalidatePath("/aufgaben");
}

export async function addCompletions(fd: FormData) {
  await requireAdmin();
  const taskTypeId = int(fd, "taskTypeId");
  const date = parseDay(str(fd, "date"));
  const note = optStr(fd, "note");
  const ids = fd.getAll("employeeIds").map((v) => Number(v));
  if (ids.length === 0) throw new Error("Bitte mindestens einen Mitarbeiter auswählen");
  await db.taskCompletion.createMany({ data: ids.map((employeeId) => ({ taskTypeId, employeeId, date, note })) });
  revalidatePath("/aufgaben");
}

export async function deleteCompletion(fd: FormData) {
  await requireAdmin();
  await db.taskCompletion.delete({ where: { id: int(fd, "id") } });
  revalidatePath("/aufgaben");
}

export async function addShiftTask(fd: FormData) {
  await requireAdmin();
  const title = str(fd, "title");
  if (!title) return;
  const taskTypeId = optStr(fd, "taskTypeId");
  await db.shiftTask.create({
    data: { date: parseDay(str(fd, "date")), title, taskTypeId: taskTypeId ? Number(taskTypeId) : null },
  });
  revalidatePath("/", "layout");
}

export async function toggleShiftTask(fd: FormData) {
  await requireAdmin();
  const id = int(fd, "id");
  const task = await db.shiftTask.findUniqueOrThrow({ where: { id } });
  await db.shiftTask.update({ where: { id }, data: { done: !task.done } });
  revalidatePath("/", "layout");
}

export async function deleteShiftTask(fd: FormData) {
  await requireAdmin();
  await db.shiftTask.delete({ where: { id: int(fd, "id") } });
  revalidatePath("/", "layout");
}

// ---------- Einstellungen ----------

export async function saveRhythm(fd: FormData) {
  await requireAdmin();
  const anchor = str(fd, "anchor");
  parseDay(anchor);
  const pattern = parsePattern(str(fd, "pattern")).join(" ");
  await db.$transaction([
    db.setting.upsert({ where: { key: "rhythm.anchor" }, update: { value: anchor }, create: { key: "rhythm.anchor", value: anchor } }),
    db.setting.upsert({ where: { key: "rhythm.pattern" }, update: { value: pattern }, create: { key: "rhythm.pattern", value: pattern } }),
  ]);
  revalidatePath("/", "layout");
}
