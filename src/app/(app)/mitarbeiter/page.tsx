import { ActionForm } from "@/components/ActionForm";
import { getAccess } from "@/lib/auth";
import { db } from "@/lib/db";
import { formatDate, today, toDayString } from "@/lib/dates";
import { displayName, loadEmployees, type EmployeeRow } from "@/lib/planning";
import { isActiveOn } from "@/lib/quota";
import { getRhythm } from "@/lib/settings";
import { addRole, deleteEmployee, saveEmployee, saveRhythm } from "../actions";

export const dynamic = "force-dynamic";

function EmployeeForm({ e, roles }: { e?: EmployeeRow; roles: { id: number; name: string }[] }) {
  return (
    <ActionForm action={saveEmployee}>
      <div className="grid gap-2 sm:grid-cols-4">
      {e && <input type="hidden" name="id" value={e.id} />}
      <label className="text-sm">
        Nachname
        <input name="lastName" required defaultValue={e?.lastName} className="input mt-1 w-full" />
      </label>
      <label className="text-sm">
        Vorname
        <input name="firstName" defaultValue={e?.firstName ?? ""} className="input mt-1 w-full" />
      </label>
      <label className="text-sm">
        Personalnummer
        <input name="personnelNo" defaultValue={e?.personnelNo ?? ""} className="input mt-1 w-full" />
      </label>
      <label className="text-sm">
        Rolle
        <select name="roleId" defaultValue={e?.roleId} className="input mt-1 w-full">
          {roles.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
      </label>
      <label className="text-sm">
        Eintritt
        <input
          type="date"
          name="entryDate"
          required
          defaultValue={e ? toDayString(e.entryDate) : toDayString(today())}
          className="input mt-1 w-full"
        />
      </label>
      <label className="text-sm">
        Austritt (leer = aktiv)
        <input type="date" name="exitDate" defaultValue={e?.exitDate ? toDayString(e.exitDate) : ""} className="input mt-1 w-full" />
      </label>
      <label className="text-sm">
        Reihenfolge
        <input type="number" name="sortOrder" defaultValue={e?.sortOrder ?? 0} className="input mt-1 w-full" />
      </label>
      <label className="flex items-center gap-2 self-end text-sm">
        <input type="checkbox" name="breathingProtection" defaultChecked={e?.breathingProtection} />
        Atemschutzträger
      </label>
      <div className="sm:col-span-4">
        <button className="btn">{e ? "Speichern" : "Mitarbeiter anlegen"}</button>
      </div>
      </div>
    </ActionForm>
  );
}

export default async function Mitarbeiter() {
  const isAdmin = (await getAccess()) === "admin";
  const [employees, roles, rhythm] = await Promise.all([
    loadEmployees(),
    db.role.findMany({ orderBy: { sortOrder: "asc" } }),
    getRhythm(),
  ]);
  const t = today();
  const active = employees.filter((e) => isActiveOn(t, e.entryDate, e.exitDate) || e.entryDate > t);
  const former = employees.filter((e) => !active.includes(e));

  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold">Mitarbeiter ({active.length})</h1>
      <div className="card divide-y divide-slate-100 p-0">
        {active.map((e) => (
          <details key={e.id} className="px-4 py-3">
            <summary className="flex cursor-pointer flex-wrap items-center gap-2">
              <span className="font-medium">{displayName(e)}</span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs">{e.role.name}</span>
              {e.breathingProtection && <span className="rounded bg-orange-500 px-2 py-0.5 text-xs text-white">Atemschutz</span>}
              {e.entryDate > t && <span className="text-xs text-slate-500">ab {formatDate(e.entryDate)}</span>}
              {e.exitDate && <span className="text-xs text-slate-500">bis {formatDate(e.exitDate)}</span>}
            </summary>
            {isAdmin && (
              <div className="mt-3 space-y-3">
                <EmployeeForm key={JSON.stringify(e)} e={e} roles={roles} />
                <ActionForm action={deleteEmployee} className="text-xs text-slate-500">
                  <div className="flex flex-wrap items-center gap-2">
                  <input type="hidden" name="id" value={e.id} />
                  <label className="flex items-center gap-1">
                    <input type="checkbox" name="confirm" required /> endgültig löschen, inklusive aller Einträge
                  </label>
                  <button className="text-red-600 underline">Löschen</button>
                  <span>Besser: Austrittsdatum setzen, dann bleiben alte Pläne erhalten.</span>
                  </div>
                </ActionForm>
              </div>
            )}
          </details>
        ))}
        {active.length === 0 && <p className="px-4 py-3 text-sm text-slate-500">Noch keine Mitarbeiter angelegt.</p>}
      </div>

      {isAdmin && (
        <section className="card space-y-2">
          <h2 className="font-semibold">Neuer Mitarbeiter</h2>
          <EmployeeForm key={employees.length} roles={roles} />
        </section>
      )}

      {former.length > 0 && (
        <section className="card text-sm">
          <h2 className="mb-2 font-semibold">Ehemalige</h2>
          <ul className="space-y-1">
            {former.map((e) => (
              <li key={e.id}>
                {displayName(e)} ({e.role.name}), bis {e.exitDate ? formatDate(e.exitDate) : "?"}
              </li>
            ))}
          </ul>
        </section>
      )}

      {isAdmin && (
        <section className="card space-y-3 text-sm">
          <h2 className="font-semibold">Rollen</h2>
          <p>{roles.map((r) => r.name).join(", ")}</p>
          <form action={addRole} className="flex gap-2">
            <input name="name" placeholder="Neue Rolle" className="input" />
            <button className="btn-secondary">Hinzufügen</button>
          </form>
          <h2 className="pt-2 font-semibold">Schichtrhythmus</h2>
          <p className="text-slate-500">
            F = Früh, S = Spät, N = Nacht, F12/N12 = 12 Stunden, - = frei. Der erste Eintrag gilt für den Starttag.
          </p>
          <ActionForm action={saveRhythm} className="space-y-2">
            <label className="block">
              Starttag
              <input type="date" name="anchor" defaultValue={toDayString(rhythm.anchor)} className="input ml-2" />
            </label>
            <textarea name="pattern" defaultValue={rhythm.pattern.join(" ")} rows={2} className="input w-full font-mono" />
            <button className="btn-secondary mt-2">Rhythmus speichern</button>
          </ActionForm>
        </section>
      )}
    </div>
  );
}
