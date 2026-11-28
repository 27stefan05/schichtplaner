import { ActionForm } from "@/components/ActionForm";
import { getAccess } from "@/lib/auth";
import { addDays, formatDay, isoWeek, parseDayOr, startOfWeek, toDayString, today } from "@/lib/dates";
import { canHold, displayName, loadRange } from "@/lib/planning";
import { isWorkday } from "@/lib/rhythm";
import { PeriodNav, ShiftBadge, Warning } from "@/components/ui";
import { copyAssignments, saveAssignments } from "../actions";

export const dynamic = "force-dynamic";

export default async function Einteilung({ searchParams }: { searchParams: Promise<{ woche?: string }> }) {
  const { woche } = await searchParams;
  const access = await getAccess();
  const isAdmin = access === "admin";
  // Standard: kommende Woche planen, solange die aktuelle schon läuft
  const fallback = startOfWeek(addDays(today(), 7));
  const monday = startOfWeek(parseDayOr(woche, fallback));
  const { dayInfos, positions, assignmentsByDay, employees, rhythm } = await loadRange(monday, 7);
  const nameOf = new Map(employees.map((e) => [e.id, displayName(e)]));
  const cycle = rhythm.pattern.length;

  return (
    <div>
      <PeriodNav
        prevHref={`/einteilung?woche=${toDayString(addDays(monday, -7))}`}
        nextHref={`/einteilung?woche=${toDayString(addDays(monday, 7))}`}
        todayHref="/einteilung"
        title={`Einteilung KW ${isoWeek(monday)} (${formatDay(monday)} bis ${formatDay(addDays(monday, 6))})`}
      />
      <div className="space-y-3">
        {dayInfos.map((d) => {
          if (!isWorkday(d.shift)) {
            return (
              <div key={d.key} className="flex items-center gap-3 rounded-lg border border-dashed border-slate-300 px-4 py-2 text-sm text-slate-500">
                <span className="font-medium">{formatDay(d.date)}</span> <ShiftBadge kind={d.shift} />
              </div>
            );
          }
          const assigned = assignmentsByDay.get(d.key) ?? [];
          const presentIds = new Set(d.present.map((e) => e.id));
          const assignedIds = assigned.map((a) => a.employeeId);
          const doubles = [...new Set(assignedIds.filter((id, i) => assignedIds.indexOf(id) !== i))];
          const absentAssigned = [...new Set(assignedIds.filter((id) => !presentIds.has(id)))];
          const missing = positions.filter((p) => p.required && !assigned.some((a) => a.positionId === p.id));
          const unassigned = d.present.filter((e) => !assignedIds.includes(e.id));
          return (
            <section key={d.key} className="card">
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <h2 className="font-semibold">{formatDay(d.date)}</h2>
                <ShiftBadge kind={d.shift} />
                <span className="text-xs text-slate-500">
                  Anwesend {d.present.length} · Atemschutz {d.breathingPresent}
                </span>
                {assigned.length > 0 && missing.length > 0 && <Warning>Unbesetzt: {missing.map((p) => p.name).join(", ")}</Warning>}
                {doubles.length > 0 && <Warning>Doppelt: {doubles.map((id) => nameOf.get(id)).join(", ")}</Warning>}
                {absentAssigned.length > 0 && (
                  <Warning>Eingeteilt, aber abwesend: {absentAssigned.map((id) => nameOf.get(id)).join(", ")}</Warning>
                )}
              </div>
              <ActionForm action={saveAssignments} key={assigned.map((a) => `${a.positionId}:${a.employeeId}`).join()}>
                <input type="hidden" name="date" value={d.key} />
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
                  {positions.map((p) => {
                    const current = assigned.filter((a) => a.positionId === p.id).map((a) => a.employeeId);
                    const slots = p.multiple ? Math.max(2, current.length) : 1;
                    const candidates = d.active.filter(
                      (e) => canHold(p, e) && (presentIds.has(e.id) || current.includes(e.id)),
                    );
                    return (
                      <label key={p.id} className="text-sm">
                        <span className="text-slate-500">
                          {p.name}
                          {p.required ? " *" : ""}
                        </span>
                        {isAdmin ? (
                          Array.from({ length: slots }, (_, i) => (
                            <select
                              key={i}
                              name={`p_${p.id}`}
                              defaultValue={current[i] ?? ""}
                              className="input mt-1 block w-full"
                            >
                              <option value="">-</option>
                              {candidates.map((e) => (
                                <option key={e.id} value={e.id}>
                                  {displayName(e)}
                                  {presentIds.has(e.id) ? "" : " (abwesend)"}
                                </option>
                              ))}
                            </select>
                          ))
                        ) : (
                          <div className="mt-1">{current.map((id) => nameOf.get(id)).join(", ") || "-"}</div>
                        )}
                      </label>
                    );
                  })}
                </div>
                {unassigned.length > 0 && (
                  <p className="mt-2 text-xs text-slate-500">Noch frei: {unassigned.map(displayName).join(", ")}</p>
                )}
                {isAdmin && <button className="btn mt-3">Speichern</button>}
              </ActionForm>
              {isAdmin && (
                <ActionForm action={copyAssignments} className="mt-2">
                  <input type="hidden" name="from" value={toDayString(addDays(d.date, -cycle))} />
                  <input type="hidden" name="to" value={d.key} />
                  <button className="btn-secondary" title={`Einteilung vom ${formatDay(addDays(d.date, -cycle))} übernehmen`}>
                    Wie vor {cycle} Tagen ({formatDay(addDays(d.date, -cycle))})
                  </button>
                </ActionForm>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
