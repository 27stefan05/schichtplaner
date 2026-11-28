import { ActionForm } from "@/components/ActionForm";
import { getAccess } from "@/lib/auth";
import { db } from "@/lib/db";
import { formatDate, today, toDayString } from "@/lib/dates";
import { displayName, loadEmployees } from "@/lib/planning";
import { proratedQuota } from "@/lib/quota";
import { addCompletions, deleteCompletion, deleteTaskType, saveTaskType } from "../actions";

export const dynamic = "force-dynamic";

export default async function Aufgaben({ searchParams }: { searchParams: Promise<{ jahr?: string }> }) {
  const { jahr } = await searchParams;
  const isAdmin = (await getAccess()) === "admin";
  const t = today();
  const year = jahr && /^\d{4}$/.test(jahr) ? Number(jahr) : t.getUTCFullYear();
  const yearStart = new Date(Date.UTC(year, 0, 1));
  const yearEnd = new Date(Date.UTC(year, 11, 31));

  const [taskTypes, allEmployees, completions] = await Promise.all([
    db.taskType.findMany({ orderBy: { name: "asc" } }),
    loadEmployees(),
    db.taskCompletion.findMany({
      where: { date: { gte: yearStart, lte: yearEnd } },
      include: { employee: true, taskType: true },
      orderBy: { date: "desc" },
    }),
  ]);
  const employees = allEmployees.filter((e) => e.entryDate <= yearEnd && (!e.exitDate || e.exitDate >= yearStart));
  const withQuota = taskTypes.filter((tt) => tt.yearlyQuota);
  const done = (employeeId: number, taskTypeId: number) =>
    completions.filter((c) => c.employeeId === employeeId && c.taskTypeId === taskTypeId).length;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <a href={`/aufgaben?jahr=${year - 1}`} className="btn-secondary">‹</a>
        <a href={`/aufgaben?jahr=${year + 1}`} className="btn-secondary">›</a>
        <h1 className="text-lg font-semibold">Aufgaben und Pflichten {year}</h1>
      </div>

      {withQuota.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left">
                <th className="px-3 py-2">Mitarbeiter</th>
                {withQuota.map((tt) => (
                  <th key={tt.id} className="px-3 py-2">
                    {tt.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {employees.map((e) => (
                <tr key={e.id} className="border-b border-slate-100">
                  <td className="px-3 py-2">{displayName(e)}</td>
                  {withQuota.map((tt) => {
                    if (tt.onlyBreathingProtection && !e.breathingProtection)
                      return <td key={tt.id} className="px-3 py-2 text-slate-400">entfällt</td>;
                    const soll = proratedQuota(tt.yearlyQuota!, year, e.entryDate, e.exitDate);
                    const ist = done(e.id, tt.id);
                    const ok = ist >= soll;
                    return (
                      <td key={tt.id} className="px-3 py-2">
                        <span className={ok ? "text-green-700" : "text-red-700"}>
                          {ist} von {soll}
                        </span>
                        <div className="mt-1 h-1.5 w-24 rounded bg-slate-100">
                          <div
                            className={`h-1.5 rounded ${ok ? "bg-green-500" : "bg-yellow-500"}`}
                            style={{ width: `${soll ? Math.min(100, (ist / soll) * 100) : 100}%` }}
                          />
                        </div>
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {isAdmin && taskTypes.length > 0 && (
        <section className="card space-y-2 text-sm">
          <h2 className="font-semibold">Erledigung eintragen</h2>
          <ActionForm action={addCompletions} key={completions.length}>
            <div className="space-y-2">
            <div className="flex flex-wrap gap-2">
              <select name="taskTypeId" className="input">
                {taskTypes.map((tt) => (
                  <option key={tt.id} value={tt.id}>
                    {tt.name}
                  </option>
                ))}
              </select>
              <input type="date" name="date" required defaultValue={toDayString(t)} className="input" />
              <input name="note" placeholder="Notiz" className="input" />
            </div>
            <div className="flex flex-wrap gap-3">
              {employees.map((e) => (
                <label key={e.id} className="flex items-center gap-1">
                  <input type="checkbox" name="employeeIds" value={e.id} /> {displayName(e)}
                </label>
              ))}
            </div>
            <button className="btn">Eintragen</button>
            </div>
          </ActionForm>
        </section>
      )}

      <section className="card space-y-2 text-sm">
        <h2 className="font-semibold">Erledigt {year}</h2>
        <ul className="space-y-1">
          {completions.map((c) => (
            <li key={c.id} className="flex items-center gap-2">
              <span className="w-24 text-slate-500">{formatDate(c.date)}</span>
              <span>{c.taskType.name}</span>
              <span>{displayName(c.employee)}</span>
              {c.note && <span className="text-slate-500">{c.note}</span>}
              {isAdmin && (
                <form action={deleteCompletion} className="ml-auto">
                  <input type="hidden" name="id" value={c.id} />
                  <button className="text-xs text-slate-400 hover:text-red-600">entfernen</button>
                </form>
              )}
            </li>
          ))}
          {completions.length === 0 && <li className="text-slate-500">Noch nichts eingetragen.</li>}
        </ul>
      </section>

      {isAdmin && (
        <section className="card space-y-3 text-sm">
          <h2 className="font-semibold">Aufgabenarten</h2>
          {taskTypes.map((tt) => (
            <details key={tt.id}>
              <summary className="cursor-pointer">
                {tt.name}
                {tt.yearlyQuota ? `: ${tt.yearlyQuota} pro Jahr` : ""}
                {tt.onlyBreathingProtection ? " (nur Atemschutz)" : ""}
              </summary>
              <TaskTypeForm key={JSON.stringify(tt)} tt={tt} />
              <form action={deleteTaskType} className="mt-1">
                <input type="hidden" name="id" value={tt.id} />
                <button className="text-xs text-red-600 underline">Aufgabenart löschen</button>
              </form>
            </details>
          ))}
          <div>
            <h3 className="font-medium">Neue Aufgabenart</h3>
            <TaskTypeForm key={taskTypes.length} />
          </div>
        </section>
      )}
    </div>
  );
}

function TaskTypeForm({
  tt,
}: {
  tt?: { id: number; name: string; description: string | null; yearlyQuota: number | null; onlyBreathingProtection: boolean };
}) {
  return (
    <ActionForm action={saveTaskType} className="mt-2">
      <div className="flex flex-wrap items-end gap-2">
      {tt && <input type="hidden" name="id" value={tt.id} />}
      <input name="name" required placeholder="Name, z. B. Prüfung Pumpe" defaultValue={tt?.name} className="input" />
      <input name="description" placeholder="Beschreibung" defaultValue={tt?.description ?? ""} className="input" />
      <input
        type="number"
        min={0}
        name="yearlyQuota"
        placeholder="Pflicht pro Jahr"
        defaultValue={tt?.yearlyQuota ?? ""}
        className="input w-36"
      />
      <label className="flex items-center gap-1">
        <input type="checkbox" name="onlyBreathingProtection" defaultChecked={tt?.onlyBreathingProtection} /> nur Atemschutzträger
      </label>
      <button className="btn-secondary">{tt ? "Speichern" : "Anlegen"}</button>
      </div>
    </ActionForm>
  );
}
