"""Planungsdaten für einen Zeitraum laden."""
from __future__ import annotations

import datetime as dt
import sqlite3
from dataclasses import dataclass, field

from .dates import days_from
from .quota import is_active_on
from .rhythm import DEFAULT_ANCHOR, DEFAULT_PATTERN, parse_pattern, shift_on


@dataclass
class Employee:
    id: int
    first_name: str | None
    last_name: str
    personnel_no: str | None
    role_id: int
    role: str
    breathing_protection: bool
    entry: dt.date
    exit: dt.date | None
    sort_order: int
    warte: str = "normal"

    @property
    def name(self) -> str:
        return f"{self.last_name}, {self.first_name}" if self.first_name else self.last_name


@dataclass
class Position:
    id: int
    name: str
    required: bool
    multiple: bool
    allowed_roles: set[int]
    day_code: str = "A"

    def can_hold(self, e: Employee) -> bool:
        return not self.allowed_roles or e.role_id in self.allowed_roles


@dataclass
class Day:
    date: dt.date
    shift: str
    codes: dict[int, str] = field(default_factory=dict)
    active: list[Employee] = field(default_factory=list)
    present: list[Employee] = field(default_factory=list)
    absent: list[tuple[Employee, str]] = field(default_factory=list)
    assignments: list[tuple[int, int]] = field(default_factory=list)  # (position_id, employee_id)
    tasks: list[sqlite3.Row] = field(default_factory=list)

    @property
    def key(self) -> str:
        return self.date.isoformat()

    @property
    def breathing_present(self) -> int:
        return sum(1 for e in self.present if e.breathing_protection)


def get_rhythm(conn: sqlite3.Connection) -> tuple[dt.date, list[str]]:
    rows = dict(conn.execute("SELECT key, value FROM setting WHERE key LIKE 'rhythm.%'").fetchall())
    try:
        anchor = dt.date.fromisoformat(rows.get("rhythm.anchor", DEFAULT_ANCHOR.isoformat()))
        pattern = parse_pattern(rows.get("rhythm.pattern", " ".join(DEFAULT_PATTERN)))
        return anchor, pattern
    except ValueError:
        return DEFAULT_ANCHOR, DEFAULT_PATTERN


def load_employees(conn: sqlite3.Connection) -> list[Employee]:
    rows = conn.execute(
        "SELECT e.*, r.name AS role FROM employee e JOIN role r ON r.id = e.role_id "
        "ORDER BY r.sort_order, e.sort_order, e.last_name"
    ).fetchall()
    return [
        Employee(
            id=r["id"], first_name=r["first_name"], last_name=r["last_name"], personnel_no=r["personnel_no"],
            role_id=r["role_id"], role=r["role"], breathing_protection=bool(r["breathing_protection"]),
            entry=dt.date.fromisoformat(r["entry_date"]),
            exit=dt.date.fromisoformat(r["exit_date"]) if r["exit_date"] else None,
            sort_order=r["sort_order"], warte=r["warte"] or "normal",
        )
        for r in rows
    ]


def load_positions(conn: sqlite3.Connection) -> list[Position]:
    roles: dict[int, set[int]] = {}
    for r in conn.execute("SELECT position_id, role_id FROM position_role"):
        roles.setdefault(r[0], set()).add(r[1])
    return [
        Position(r["id"], r["name"], bool(r["required"]), bool(r["multiple"]), roles.get(r["id"], set()),
                 r["day_code"] or "A")
        for r in conn.execute("SELECT * FROM position ORDER BY sort_order")
    ]


def load_codes(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM day_code ORDER BY sort_order").fetchall()


def load_range(conn: sqlite3.Connection, start: dt.date, count: int) -> list[Day]:
    end = start + dt.timedelta(days=count - 1)
    s, e_ = start.isoformat(), end.isoformat()
    anchor, pattern = get_rhythm(conn)
    employees = load_employees(conn)
    absent_codes = {r["code"] for r in load_codes(conn) if r["counts_as_absent"]}

    entries: dict[str, dict[int, str]] = {}
    for r in conn.execute("SELECT * FROM day_entry WHERE date BETWEEN ? AND ?", (s, e_)):
        entries.setdefault(r["date"], {})[r["employee_id"]] = r["code"]
    assigns: dict[str, list[tuple[int, int]]] = {}
    for r in conn.execute("SELECT * FROM assignment WHERE date BETWEEN ? AND ? ORDER BY rowid", (s, e_)):
        assigns.setdefault(r["date"], []).append((r["position_id"], r["employee_id"]))
    tasks: dict[str, list[sqlite3.Row]] = {}
    for r in conn.execute("SELECT * FROM shift_task WHERE date BETWEEN ? AND ? ORDER BY id", (s, e_)):
        tasks.setdefault(r["date"], []).append(r)

    days = []
    for d in days_from(start, count):
        k = d.isoformat()
        codes = entries.get(k, {})
        active = [e for e in employees if is_active_on(d, e.entry, e.exit)]
        days.append(Day(
            date=d,
            shift=shift_on(d, anchor, pattern),
            codes=codes,
            active=active,
            present=[e for e in active if codes.get(e.id) not in absent_codes],
            absent=[(e, codes[e.id]) for e in active if codes.get(e.id) in absent_codes],
            assignments=assigns.get(k, []),
            tasks=tasks.get(k, []),
        ))
    return days


def load_periods(conn: sqlite3.Connection, start: dt.date, end: dt.date) -> list[sqlite3.Row]:
    return conn.execute(
        'SELECT * FROM period WHERE start <= ? AND "end" >= ? ORDER BY start', (end.isoformat(), start.isoformat())
    ).fetchall()
