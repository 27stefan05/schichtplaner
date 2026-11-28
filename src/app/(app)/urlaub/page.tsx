import { ActionForm } from "@/components/ActionForm";
import { getAccess } from "@/lib/auth";
import { db } from "@/lib/db";
import { MONTHS, WEEKDAYS_SHORT, formatDate, isWeekend, today, toDayString } from "@/lib/dates";
import { displayName, loadRange } from "@/lib/planning";
import { isActiveOn } from "@/lib/quota";
import { SHIFT_COLOR, type ShiftKind } from "@/lib/rhythm";
import { PeriodNav } from "@/components/ui";
import { addPeriod, deletePeriod, saveDayEntries } from "../actions";

export const dynamic = "force-dynamic";

const SHIFT_SHORT: Record<ShiftKind, string> = { F: "F", S: "S", N: "N", F12: "F12", N12: "N12", "-": "" };

function parseMonth(value: string | undefined): { year: number; month0: number } {
  const m = value ? /^(\d{4})-(\d{2})$/.exec(value) : null;
  if (m && Number(m[2]) >= 1 && Number(m[2]) <= 12) return { year: Number(m[1]), month0: Number(m[2]) - 1 };
  const t = today();
  return { year: t.getUTCFullYear(), month0: t.getUTCMonth() };
}

function monthParam(year: number, month0: number) {
  const d = new Date(Date.UTC(year, month0, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
}

export default async function Urlaub({ searchParams }: { searchParams: Promise<{ monat?: string }> }) {
  const { monat } = await searchParams;
  const isAdmin = (await getAccess()) === "admin";
  const { year, month0 } = parseMonth(monat);
  const first = new Date(Date.UTC(year, month0, 1));
  const days = new Date(Date.UTC(year, month0 + 1, 0)).getUTCDate();
  const { dayInfos, employees, codes, periods } = await loadRange(first, days);
  const last = dayInfos[dayInfos.length - 1].date;
  const visible = employees.filter((e) => isActiveOn(last, e.entryDate, null) && (!e.exitDate || e.exitDate >= first));
  const codeColor = new Map(codes.map((c) => [c.code, c.color]));

  const yearCounts = await db.dayEntry.groupBy({
    by: ["employeeId"],
    where: {
      code: "U",
      date: { gte: new Date(Date.UTC(year, 0, 1)), lte: new Date(Date.UTC(year, 11, 31)) },
    },
    _count: { _all: true },
  });
  const urlaubTage = new Map(yearCounts.map((c) => [c.employeeId, c._count._all]));
  const minPresent = Math.min(...dayInfos.filter((d) => d.shift !== "-").map((d) => d.present.length));

  const table = (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
      <table className="border-collapse text-xs">
        <thead>
          <tr>
            <th className="sticky left-0 z-10 bg-white px-2 text-left">Mitarbeiter</th>
            {dayInfos.map((d) => (
              <th key={d.key} className={`min-w-9 px-0.5 font-normal ${isWeekend(d.date) ? "bg-slate-100" : ""}`}>
                <div>{WEEKDAYS_SHORT[d.date.getUTCDay()]}</div>
                <div className="font-semibold">{d.date.getUTCDate()}</div>
              </th>
            ))}
            <th className="px-2" title={`Urlaubstage (U) ${year}`}>
              U {year}
            </th>
          </tr>
          <tr>
            <th className="sticky left-0 z-10 bg-white px-2 text-left font-normal text-slate-500">Schicht</th>
            {dayInfos.map((d) => (
              <th key={d.key} className={`px-0.5 font-medium ${SHIFT_COLOR[d.shift]}`}>
                {SHIFT_SHORT[d.shift]}
              </th>
            ))}
            <th />
          </tr>
        </thead>
        <tbody>
          {visible.map((e) => (
            <tr key={e.id} className="border-t border-slate-100">
              <th className="sticky left-0 z-10 whitespace-nowrap bg-white px-2 text-left font-normal">
                {displayName(e)}
                {e.breathingProtection && (
                  <span className="ml-1 rounded bg-orange-500 px-1 text-[10px] text-white" title="Atemschutzträger">
                    AS
                  </span>
                )}
              </th>
              {dayInfos.map((d) => {
                const active = isActiveOn(d.date, e.entryDate, e.exitDate);
                const code = d.codes.get(e.id) ?? "";
                const bg = code ? codeColor.get(code) : undefined;
                return (
                  <td
                    key={d.key}
                    className={`p-0 text-center ${!active ? "bg-slate-200" : isWeekend(d.date) && !code ? "bg-slate-50" : ""}`}
                    style={bg ? { backgroundColor: bg } : undefined}
                  >
                    {!active ? null : isAdmin ? (
                      <select
                        name={`c_${e.id}_${d.key}`}
                        defaultValue={code}
                        aria-label={`${displayName(e)} ${d.key}`}
                        className="w-9 appearance-none bg-transparent py-1 text-center"
                      >
                        <option value=""></option>
                        {codes.map((c) => (
                          <option key={c.code} value={c.code}>
                            {c.code}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className="block py-1">{code}</span>
                    )}
                  </td>
                );
              })}
              <td className="px-2 text-center">{urlaubTage.get(e.id) ?? 0}</td>
            </tr>
          ))}
          <tr className="border-t-2 border-slate-300">
            <th className="sticky left-0 z-10 bg-white px-2 text-left">Anwesende MA</th>
            {dayInfos.map((d) => (
              <td
                key={d.key}
                className={`text-center font-medium ${d.shift !== "-" && d.present.length === minPresent ? "text-red-700" : ""}`}
              >
                {d.shift === "-" ? "" : d.present.length}
              </td>
            ))}
            <td />
          </tr>
          <tr>
            <th className="sticky left-0 z-10 bg-white px-2 text-left">Atemschutz</th>
            {dayInfos.map((d) => (
              <td key={d.key} className="text-center">
                {d.shift === "-" ? "" : d.breathingPresent}
              </td>
            ))}
            <td />
          </tr>
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="space-y-4">
      <PeriodNav
        prevHref={`/urlaub?monat=${monthParam(year, month0 - 1)}`}
        nextHref={`/urlaub?monat=${monthParam(year, month0 + 1)}`}
        todayHref="/urlaub"
        title={`Urlaubsplan ${MONTHS[month0]} ${year}`}
      />
      {isAdmin ? (
        <ActionForm action={saveDayEntries} className="space-y-2" key={dayInfos.map((d) => [...d.codes].join()).join("|")}>
          {table}
          <button className="btn mt-2">Monat speichern</button>
        </ActionForm>
      ) : (
        table
      )}

      <details className="card text-sm">
        <summary className="cursor-pointer font-medium">Legende</summary>
        <div className="mt-2 flex flex-wrap gap-2">
          {codes.map((c) => (
            <span key={c.code} className="rounded px-2 py-0.5" style={{ backgroundColor: c.color }}>
              <b>{c.code}</b> {c.label}
              {c.countsAsAbsent ? "" : " (zählt als anwesend)"}
            </span>
          ))}
        </div>
      </details>

      <section className="card space-y-2 text-sm">
        <h2 className="font-semibold">Zeiträume (Ferien, Revision, Stillstand)</h2>
        <ul className="space-y-1">
          {periods.map((p) => (
            <li key={p.id} className="flex items-center gap-2">
              <span className="font-medium">{p.kind}</span>
              <span>
                {formatDate(p.start)} bis {formatDate(p.end)}
              </span>
              {p.note && <span className="text-slate-500">{p.note}</span>}
              {isAdmin && (
                <form action={deletePeriod} className="ml-auto">
                  <input type="hidden" name="id" value={p.id} />
                  <button className="text-xs text-slate-400 hover:text-red-600">entfernen</button>
                </form>
              )}
            </li>
          ))}
          {periods.length === 0 && <li className="text-slate-500">Keine in diesem Monat.</li>}
        </ul>
        {isAdmin && (
          <form action={addPeriod} className="flex flex-wrap items-end gap-2">
            <select name="kind" className="input">
              <option>Ferien</option>
              <option>Revision</option>
              <option>Stillstand</option>
            </select>
            <input type="date" name="start" required defaultValue={toDayString(first)} className="input" />
            <input type="date" name="end" required defaultValue={toDayString(first)} className="input" />
            <input name="note" placeholder="Notiz" className="input" />
            <button className="btn-secondary">Hinzufügen</button>
          </form>
        )}
      </section>
    </div>
  );
}
