"""Änderungen (POST /aktion/<name>). Nur für Schichtführer (admin)."""
from __future__ import annotations

import datetime as dt
import sqlite3

from collections import Counter

from .autoplan import Person, Pos, plan_day
from .dates import parse_day
from .rhythm import parse_pattern


class Form:
    """Formularfelder; mehrfach vorkommende Namen bleiben erhalten."""

    def __init__(self, pairs: list[tuple[str, str]]):
        self.pairs = pairs

    def get(self, name: str, default: str = "") -> str:
        for k, v in self.pairs:
            if k == name:
                return v.strip()
        return default

    def opt(self, name: str) -> str | None:
        v = self.get(name)
        return v or None

    def all(self, name: str) -> list[str]:
        return [v for k, v in self.pairs if k == name]

    def int(self, name: str) -> int:
        try:
            return int(self.get(name))
        except ValueError:
            raise ValueError(f"Ungültige Zahl im Feld '{name}'") from None

    def day(self, name: str) -> dt.date:
        try:
            return parse_day(self.get(name))
        except ValueError:
            raise ValueError(f"Ungültiges Datum im Feld '{name}'") from None

    def checked(self, name: str) -> bool:
        return self.get(name) == "on"


# ---------------------------------------------------------------- Mitarbeiter

def save_employee(conn: sqlite3.Connection, f: Form) -> str:
    last = f.get("last_name")
    if not last:
        raise ValueError("Nachname fehlt")
    entry = f.day("entry_date")
    exit_ = f.day("exit_date") if f.get("exit_date") else None
    if exit_ and exit_ < entry:
        raise ValueError("Austritt liegt vor dem Eintritt")
    values = (f.opt("first_name"), last, f.opt("personnel_no"), f.int("role_id"),
              int(f.checked("breathing_protection")), entry.isoformat(),
              exit_.isoformat() if exit_ else None, int(f.get("sort_order") or 0),
              f.get("warte") if f.get("warte") in ("normal", "wenig", "dauer") else "normal")
    if f.get("id"):
        conn.execute("UPDATE employee SET first_name=?, last_name=?, personnel_no=?, role_id=?, breathing_protection=?, "
                     "entry_date=?, exit_date=?, sort_order=?, warte=? WHERE id=?", values + (f.int("id"),))
        return "Gespeichert."
    conn.execute("INSERT INTO employee(first_name, last_name, personnel_no, role_id, breathing_protection, entry_date, "
                 "exit_date, sort_order, warte) VALUES (?,?,?,?,?,?,?,?,?)", values)
    return f"{last} angelegt."


def delete_employee(conn: sqlite3.Connection, f: Form) -> str:
    if not f.checked("confirm"):
        raise ValueError("Bitte Löschen bestätigen")
    conn.execute("DELETE FROM employee WHERE id = ?", (f.int("id"),))
    return "Mitarbeiter gelöscht."


def add_role(conn: sqlite3.Connection, f: Form) -> str:
    name = f.get("name")
    if not name:
        raise ValueError("Name der Rolle fehlt")
    n = conn.execute("SELECT COUNT(*) FROM role").fetchone()[0]
    conn.execute("INSERT INTO role(name, sort_order) VALUES (?, ?)", (name, n))
    return f"Rolle {name} angelegt."


def save_rhythm(conn: sqlite3.Connection, f: Form) -> str:
    anchor = f.day("anchor")
    pattern = " ".join(parse_pattern(f.get("pattern")))
    conn.execute("INSERT OR REPLACE INTO setting VALUES ('rhythm.anchor', ?)", (anchor.isoformat(),))
    conn.execute("INSERT OR REPLACE INTO setting VALUES ('rhythm.pattern', ?)", (pattern,))
    return "Rhythmus gespeichert."


# ---------------------------------------------------------------- Urlaubsplan

def save_day_entries(conn: sqlite3.Connection, f: Form) -> str:
    """Feldnamen: c_<mitarbeiterId>_<YYYY-MM-DD>"""
    for key, code in f.pairs:
        if not key.startswith("c_"):
            continue
        _, emp, day = key.split("_", 2)
        date = parse_day(day).isoformat()
        code = code.strip()
        if code:
            conn.execute("INSERT INTO day_entry(employee_id, date, code) VALUES (?,?,?) "
                         "ON CONFLICT(employee_id, date) DO UPDATE SET code = excluded.code", (int(emp), date, code))
        else:
            conn.execute("DELETE FROM day_entry WHERE employee_id = ? AND date = ?", (int(emp), date))
    return "Monat gespeichert."


def add_period(conn: sqlite3.Connection, f: Form) -> str:
    start, end = f.day("start"), f.day("end")
    if end < start:
        raise ValueError("Ende liegt vor dem Anfang")
    conn.execute('INSERT INTO period(kind, start, "end", note) VALUES (?,?,?,?)',
                 (f.get("kind") or "Zeitraum", start.isoformat(), end.isoformat(), f.opt("note")))
    return "Zeitraum hinzugefügt."


def delete_period(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("DELETE FROM period WHERE id = ?", (f.int("id"),))
    return "Zeitraum entfernt."


# ---------------------------------------------------------------- Einteilung

def save_assignments(conn: sqlite3.Connection, f: Form) -> str:
    """Feldnamen: p_<positionId>, mehrfach möglich"""
    date = f.day("date").isoformat()
    rows = []
    for key, value in f.pairs:
        if key.startswith("p_") and value:
            row = (date, int(key[2:]), int(value))
            if row not in rows:
                rows.append(row)
    conn.execute("DELETE FROM assignment WHERE date = ?", (date,))
    conn.executemany("INSERT INTO assignment(date, position_id, employee_id) VALUES (?,?,?)", rows)
    conn.execute("DELETE FROM standstill WHERE date = ?", (date,))
    if f.get("stillstand"):
        conn.execute("INSERT INTO standstill(date, employee_id) VALUES (?, ?)", (date, f.int("stillstand")))
    sync_day_codes(conn, f.day("date"))
    return "Einteilung gespeichert und in den Urlaubsplan übertragen."


# Kürzel, die aus der Einteilung entstehen und daher überschrieben werden dürfen
DUTY_CODES = ("A", "W", "M", "R")


def sync_day_codes(conn: sqlite3.Connection, day: dt.date) -> None:
    """Überträgt die Einteilung eines Tages in den Urlaubsplan (W, M, R, A wie im Excel).

    Abwesenheiten (U, K, AZ ...) und andere von Hand gesetzte Kürzel bleiben unangetastet.
    Wer da ist, aber keine Position hat (z. B. Meister), bekommt A.
    """
    from .planning import load_range
    date = day.isoformat()
    info = load_range(conn, day, 1)[0]
    placeholders = ",".join("?" * len(DUTY_CODES))
    if not info.assignments:
        conn.execute(f"DELETE FROM day_entry WHERE date = ? AND code IN ({placeholders})", (date, *DUTY_CODES))
        return
    pos_code = dict(conn.execute("SELECT id, COALESCE(day_code, 'A') FROM position").fetchall())
    wanted: dict[int, str] = {}
    for pid, eid in info.assignments:
        code = pos_code.get(pid, "A")
        # W/M/R hat Vorrang vor A, falls jemand mehrfach eingeteilt ist
        if wanted.get(eid) in (None, "A"):
            wanted[eid] = code
    for e in info.present:
        wanted.setdefault(e.id, "A")
    for e in info.active:
        current = info.codes.get(e.id)
        if current and current not in DUTY_CODES:
            continue  # Urlaub, Krank usw. nicht anfassen
        code = wanted.get(e.id)
        if code:
            conn.execute("INSERT INTO day_entry(employee_id, date, code) VALUES (?,?,?) "
                         "ON CONFLICT(employee_id, date) DO UPDATE SET code = excluded.code", (e.id, date, code))
        elif current:
            conn.execute("DELETE FROM day_entry WHERE employee_id = ? AND date = ?", (e.id, date))


def copy_assignments(conn: sqlite3.Connection, f: Form) -> str:
    src, dst = f.day("from").isoformat(), f.day("to").isoformat()
    conn.execute("DELETE FROM assignment WHERE date = ?", (dst,))
    conn.execute("INSERT INTO assignment(date, position_id, employee_id) "
                 "SELECT ?, position_id, employee_id FROM assignment WHERE date = ?", (dst, src))
    sync_day_codes(conn, f.day("to"))
    return "Einteilung übernommen."


HISTORY_DAYS = 84  # 12 Wochen Rückblick für die faire Verteilung


def auto_assign_day(conn: sqlite3.Connection, day: dt.date) -> int:
    """Teilt einen Tag automatisch ein (ersetzt die bisherige Einteilung). Liefert Anzahl Einträge."""
    from .planning import load_positions, load_range
    info = load_range(conn, day - dt.timedelta(days=1), 2)
    prev_day, today_ = info[0], info[1]
    positions = [Pos(p.id, p.name, p.multiple, p.allowed_roles) for p in load_positions(conn)]
    present = [Person(e.id, e.name, e.role_id, e.warte) for e in today_.present]
    previous = None
    if prev_day.shift != "-" and prev_day.assignments:
        previous = {}
        for pid, eid in prev_day.assignments:
            previous.setdefault(pid, []).append(eid)
    history: Counter = Counter()
    for r in conn.execute("SELECT employee_id, position_id FROM assignment WHERE date >= ? AND date < ?",
                          ((day - dt.timedelta(days=HISTORY_DAYS)).isoformat(), day.isoformat())):
        history[(r[0], r[1])] += 1
    rows = plan_day(positions, present, previous, history)
    conn.execute("DELETE FROM assignment WHERE date = ?", (day.isoformat(),))
    conn.executemany("INSERT INTO assignment(date, position_id, employee_id) VALUES (?,?,?)",
                     [(day.isoformat(), pid, eid) for pid, eid in rows])
    sync_day_codes(conn, day)
    return len(rows)


def auto_assign(conn: sqlite3.Connection, f: Form) -> str:
    """Einzelner Tag (Feld 'date') oder alle noch leeren Schichttage einer Woche (Feld 'woche')."""
    from .planning import get_rhythm
    from .rhythm import shift_on
    if f.get("date"):
        auto_assign_day(conn, f.day("date"))
        return "Tag automatisch eingeteilt. Bitte prüfen und bei Bedarf anpassen."
    monday = f.day("woche")
    anchor, pattern = get_rhythm(conn)
    overwrite = f.checked("ueberschreiben")
    count = 0
    for i in range(7):
        day = monday + dt.timedelta(days=i)
        if shift_on(day, anchor, pattern) == "-":
            continue
        has = conn.execute("SELECT 1 FROM assignment WHERE date = ? LIMIT 1", (day.isoformat(),)).fetchone()
        if has and not overwrite:
            continue
        auto_assign_day(conn, day)
        count += 1
    if not count:
        return "Alle Schichttage dieser Schichtwoche sind schon eingeteilt."
    return f"{count} Tage automatisch eingeteilt. Bitte prüfen und bei Bedarf anpassen."


def delete_logo(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("DELETE FROM setting WHERE key = 'print.logo'")
    return "Logo entfernt."


def save_position_roles(conn: sqlite3.Connection, f: Form) -> str:
    """Feldnamen: r_<positionId> mit Rollen-IDs (mehrfach)"""
    for (pid,) in conn.execute("SELECT id FROM position").fetchall():
        roles = [int(v) for v in f.all(f"r_{pid}")]
        if f.get(f"code_{pid}"):
            conn.execute("UPDATE position SET day_code = ? WHERE id = ?", (f.get(f"code_{pid}"), pid))
        conn.execute("DELETE FROM position_role WHERE position_id = ?", (pid,))
        conn.executemany("INSERT INTO position_role(position_id, role_id) VALUES (?, ?)", [(pid, r) for r in roles])
    return "Positionen gespeichert."


# ---------------------------------------------------------------- Aufgaben

def save_task_type(conn: sqlite3.Connection, f: Form) -> str:
    name = f.get("name")
    if not name:
        raise ValueError("Name fehlt")
    quota = f.int("yearly_quota") if f.get("yearly_quota") else None
    values = (name, f.opt("description"), quota, int(f.checked("only_breathing_protection")))
    if f.get("id"):
        conn.execute("UPDATE task_type SET name=?, description=?, yearly_quota=?, only_breathing_protection=? WHERE id=?",
                     values + (f.int("id"),))
    else:
        conn.execute("INSERT INTO task_type(name, description, yearly_quota, only_breathing_protection) VALUES (?,?,?,?)",
                     values)
    return "Aufgabenart gespeichert."


def delete_task_type(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("DELETE FROM task_type WHERE id = ?", (f.int("id"),))
    return "Aufgabenart gelöscht."


def add_completions(conn: sqlite3.Connection, f: Form) -> str:
    ids = [int(i) for i in f.all("employee_ids")]
    if not ids:
        raise ValueError("Bitte mindestens einen Mitarbeiter auswählen")
    tid, date, note = f.int("task_type_id"), f.day("date").isoformat(), f.opt("note")
    conn.executemany("INSERT INTO task_completion(task_type_id, employee_id, date, note) VALUES (?,?,?,?)",
                     [(tid, i, date, note) for i in ids])
    return f"{len(ids)} eingetragen."


def delete_completion(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("DELETE FROM task_completion WHERE id = ?", (f.int("id"),))
    return "Eintrag entfernt."


def add_shift_task(conn: sqlite3.Connection, f: Form) -> str:
    title = f.get("title")
    if not title:
        raise ValueError("Bitte einen Text für die Aufgabe eingeben")
    conn.execute("INSERT INTO shift_task(date, title) VALUES (?, ?)", (f.day("date").isoformat(), title))
    return "Aufgabe hinzugefügt."


def toggle_shift_task(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("UPDATE shift_task SET done = 1 - done WHERE id = ?", (f.int("id"),))
    return ""


def delete_shift_task(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("DELETE FROM shift_task WHERE id = ?", (f.int("id"),))
    return "Aufgabe entfernt."


ACTIONS = {
    "logo-loeschen": delete_logo,
    "mitarbeiter": save_employee,
    "mitarbeiter-loeschen": delete_employee,
    "rolle-neu": add_role,
    "rhythmus": save_rhythm,
    "urlaub": save_day_entries,
    "zeitraum-neu": add_period,
    "zeitraum-loeschen": delete_period,
    "einteilung": save_assignments,
    "einteilung-kopieren": copy_assignments,
    "einteilung-auto": auto_assign,
    "positionen": save_position_roles,
    "aufgabenart": save_task_type,
    "aufgabenart-loeschen": delete_task_type,
    "erledigt": add_completions,
    "erledigt-loeschen": delete_completion,
    "aufgabe-neu": add_shift_task,
    "aufgabe-umschalten": toggle_shift_task,
    "aufgabe-loeschen": delete_shift_task,
}


def _register_import():
    from .import_page import discard, run_import
    ACTIONS["import-ausfuehren"] = run_import
    ACTIONS["import-verwerfen"] = discard


_register_import()
