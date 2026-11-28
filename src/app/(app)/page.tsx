import { getAccess } from "@/lib/auth";
import { formatDay, today } from "@/lib/dates";
import { displayName, loadRange } from "@/lib/planning";
import { isWorkday } from "@/lib/rhythm";
import { ShiftBadge, Warning } from "@/components/ui";
import { addShiftTask, deleteShiftTask, toggleShiftTask } from "./actions";

export const dynamic = "force-dynamic";

export default async function Overview() {
  const access = await getAccess();
  const start = today();
  const { dayInfos, positions, assignmentsByDay, shiftTasks, codes, periods, employees } = await loadRange(start, 7);
  const codeLabel = new Map(codes.map((c) => [c.code, c.label]));
  const nameOf = new Map(employees.map((e) => [e.id, displayName(e)]));

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Die nächsten 7 Tage</h1>
      {periods.length > 0 && (
        <div className="flex flex-wrap gap-2 text-sm">
          {periods.map((p) => (
            <span key={p.id} className="rounded bg-orange-100 px-2 py-1">
              {p.kind}
              {p.note ? `: ${p.note}` : ""}
            </span>
          ))}
        </div>
      )}
      <div className="grid gap-3 md:grid-cols-2">
        {dayInfos.map((d) => {
          const assigned = assignmentsByDay.get(d.key) ?? [];
          const tasks = shiftTasks.filter((t) => t.date.getTime() === d.date.getTime());
          const missing = positions.filter((p) => p.required && !assigned.some((a) => a.positionId === p.id));
          return (
            <section key={d.key} className="card space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold">{formatDay(d.date)}</h2>
                <ShiftBadge kind={d.shift} />
              </div>
              {isWorkday(d.shift) ? (
                <>
                  <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                    {positions.map((p) => {
                      const names = assigned.filter((a) => a.positionId === p.id).map((a) => nameOf.get(a.employeeId));
                      if (names.length === 0 && !p.required) return null;
                      return (
                        <div key={p.id} className="contents">
                          <dt className="text-slate-500">{p.name}</dt>
                          <dd>{names.length ? names.join(", ") : <span className="text-slate-400">offen</span>}</dd>
                        </div>
                      );
                    })}
                  </dl>
                  <p className="text-xs text-slate-500">
                    Anwesend {d.present.length} · Atemschutz {d.breathingPresent}
                  </p>
                  {assigned.length > 0 && missing.length > 0 && <Warning>Unbesetzt: {missing.map((p) => p.name).join(", ")}</Warning>}
                </>
              ) : (
                <p className="text-sm text-slate-500">Schicht Gelb hat frei.</p>
              )}
              {d.absent.length > 0 && (
                <p className="text-xs text-slate-600">
                  Abwesend: {d.absent.map((a) => `${displayName(a.employee)} (${codeLabel.get(a.code) ?? a.code})`).join(", ")}
                </p>
              )}
              {(tasks.length > 0 || access === "admin") && (
                <div className="border-t border-slate-100 pt-2">
                  <h3 className="text-xs font-semibold uppercase text-slate-500">Aufgaben</h3>
                  <ul className="space-y-1 text-sm">
                    {tasks.map((t) => (
                      <li key={t.id} className="flex items-center gap-2">
                        {access === "admin" ? (
                          <form action={toggleShiftTask}>
                            <input type="hidden" name="id" value={t.id} />
                            <button aria-label="Erledigt umschalten">{t.done ? "☑" : "☐"}</button>
                          </form>
                        ) : (
                          <span>{t.done ? "☑" : "☐"}</span>
                        )}
                        <span className={t.done ? "text-slate-400 line-through" : ""}>{t.title}</span>
                        {access === "admin" && (
                          <form action={deleteShiftTask} className="ml-auto">
                            <input type="hidden" name="id" value={t.id} />
                            <button className="text-xs text-slate-400 hover:text-red-600">entfernen</button>
                          </form>
                        )}
                      </li>
                    ))}
                  </ul>
                  {access === "admin" && (
                    <form action={addShiftTask} className="mt-2 flex gap-2">
                      <input type="hidden" name="date" value={d.key} />
                      <input name="title" placeholder="Neue Aufgabe" className="input flex-1" />
                      <button className="btn-secondary">+</button>
                    </form>
                  )}
                </div>
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}
