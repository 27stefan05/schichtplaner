"""Änderungen (POST /aktion/<name>). Nur für Schichtführer (admin)."""
from __future__ import annotations

import datetime as dt
import sqlite3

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
              exit_.isoformat() if exit_ else None, int(f.get("sort_order") or 0))
    if f.get("id"):
        conn.execute("UPDATE employee SET first_name=?, last_name=?, personnel_no=?, role_id=?, breathing_protection=?, "
                     "entry_date=?, exit_date=?, sort_order=? WHERE id=?", values + (f.int("id"),))
        return "Gespeichert."
    conn.execute("INSERT INTO employee(first_name, last_name, personnel_no, role_id, breathing_protection, entry_date, "
                 "exit_date, sort_order) VALUES (?,?,?,?,?,?,?,?)", values)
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
    return "Einteilung gespeichert."


def copy_assignments(conn: sqlite3.Connection, f: Form) -> str:
    src, dst = f.day("from").isoformat(), f.day("to").isoformat()
    conn.execute("DELETE FROM assignment WHERE date = ?", (dst,))
    conn.execute("INSERT INTO assignment(date, position_id, employee_id) "
                 "SELECT ?, position_id, employee_id FROM assignment WHERE date = ?", (dst, src))
    return "Einteilung übernommen."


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
    "mitarbeiter": save_employee,
    "mitarbeiter-loeschen": delete_employee,
    "rolle-neu": add_role,
    "rhythmus": save_rhythm,
    "urlaub": save_day_entries,
    "zeitraum-neu": add_period,
    "zeitraum-loeschen": delete_period,
    "einteilung": save_assignments,
    "einteilung-kopieren": copy_assignments,
    "aufgabenart": save_task_type,
    "aufgabenart-loeschen": delete_task_type,
    "erledigt": add_completions,
    "erledigt-loeschen": delete_completion,
    "aufgabe-neu": add_shift_task,
    "aufgabe-umschalten": toggle_shift_task,
    "aufgabe-loeschen": delete_shift_task,
}
