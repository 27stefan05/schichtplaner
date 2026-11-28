"""Import aus der bisherigen Excel-Datei "Urlaubsplan Gelb".

Aufbau je Jahresblatt (Name = Jahreszahl):
- Spalte A Personalnummer, B Nachname, C "FW" (orange hinterlegt = Atemschutzträger)
- ab Spalte D ein Tag pro Spalte, D = 1. Januar; Zeile 4 enthält den Wochentag
- Gruppen getrennt durch eine Zeile "Vertretung": 1. Kraftwerker, 2. Elektriker, 3. Meister
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from dataclasses import dataclass, field

from .xlsx import Sheet

WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
GROUP_ROLES = ["Kraftwerker", "Elektriker", "Meister"]
FIRST_DAY_COL = 4  # Spalte D


def is_orange(rgb: str | None) -> bool:
    if not rgb or len(rgb) != 6:
        return False
    r, g, b = (int(rgb[i:i + 2], 16) for i in (0, 2, 4))
    return r > 190 and 70 <= g <= 160 and b < 80


@dataclass
class PersonRow:
    last_name: str
    personnel_no: str | None
    role: str
    breathing_protection: bool
    rows: dict[int, int] = field(default_factory=dict)  # Jahr -> Zeile
    entries: dict[dt.date, str] = field(default_factory=dict)


@dataclass
class Analysis:
    years: list[int]
    persons: dict[str, PersonRow]
    unknown: dict[str, int]
    problems: list[str]


def year_sheets(sheets: dict[str, Sheet]) -> list[int]:
    return sorted(int(n) for n in sheets if n.strip().isdigit() and len(n.strip()) == 4)


def _day_offset(sheet: Sheet, year: int) -> int | None:
    """Prüft über die Wochentagszeile, ob Spalte D wirklich der 1. Januar ist."""
    jan1 = dt.date(year, 1, 1)
    for col in range(FIRST_DAY_COL, FIRST_DAY_COL + 14):
        wd = sheet.get(4, col)
        if isinstance(wd, str) and wd.strip() in WEEKDAYS:
            expected = (jan1 + dt.timedelta(days=col - FIRST_DAY_COL)).weekday()
            return 0 if WEEKDAYS.index(wd.strip()) == expected else None
    return 0  # keine Wochentage gefunden: Standardaufbau annehmen


def analyze(sheets: dict[str, Sheet], years: list[int], known_codes: set[str]) -> Analysis:
    persons: dict[str, PersonRow] = {}
    unknown: dict[str, int] = {}
    problems: list[str] = []
    for year in sorted(years):
        sheet = sheets.get(str(year))
        if sheet is None:
            problems.append(f"Blatt {year} fehlt")
            continue
        if _day_offset(sheet, year) is None:
            problems.append(f"Blatt {year}: Wochentage passen nicht zum Kalender, übersprungen")
            continue
        group = 0
        jan1 = dt.date(year, 1, 1)
        for row in range(5, sheet.max_row + 1):
            name = sheet.get(row, 2)
            name = name.strip() if isinstance(name, str) else ""
            if name.lower() == "vertretung":
                group += 1
                continue
            first = sheet.get(row, 1)
            has_no = isinstance(first, str) and any(ch.isdigit() for ch in first)
            if not name or not has_no:
                continue
            key = name.lower()
            p = persons.get(key)
            if p is None:
                p = persons[key] = PersonRow(
                    last_name=name,
                    personnel_no=" ".join(str(first).split()),
                    role=GROUP_ROLES[min(group, len(GROUP_ROLES) - 1)],
                    breathing_protection=is_orange(sheet.fill(row, 3)),
                )
            else:  # neuere Jahre gewinnen
                p.role = GROUP_ROLES[min(group, len(GROUP_ROLES) - 1)]
                p.breathing_protection = is_orange(sheet.fill(row, 3))
            p.rows[year] = row
            for col in range(FIRST_DAY_COL, sheet.max_col + 1):
                v = sheet.get(row, col)
                if not isinstance(v, str) or not v.strip():
                    continue
                day = jan1 + dt.timedelta(days=col - FIRST_DAY_COL)
                if day.year != year:
                    continue  # Vorschau aufs Folgejahr kommt aus dem nächsten Blatt
                code = v.strip().upper()
                if code in known_codes:
                    p.entries[day] = code
                else:
                    unknown[code] = unknown.get(code, 0) + 1
    return Analysis(sorted(years), persons, unknown, problems)


def apply(conn: sqlite3.Connection, a: Analysis, include: dict[str, str]) -> tuple[int, int, int]:
    """include: name(klein) -> Rollenname. Liefert (neu, aktualisiert, Einträge)."""
    roles = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM role")}
    created = updated = entries = 0
    last_year = max(a.years) if a.years else None
    for key, role_name in include.items():
        p = a.persons.get(key)
        if p is None or role_name not in roles:
            continue
        years = sorted(p.rows)
        entry = dt.date(years[0], 1, 1)
        exit_ = dt.date(years[-1], 12, 31) if years[-1] != last_year else None
        row = conn.execute("SELECT id FROM employee WHERE lower(last_name) = ?", (key,)).fetchone()
        if row:
            emp_id = row[0]
            conn.execute("UPDATE employee SET personnel_no = COALESCE(personnel_no, ?), role_id = ?, "
                         "breathing_protection = ? WHERE id = ?",
                         (p.personnel_no, roles[role_name], int(p.breathing_protection), emp_id))
            updated += 1
        else:
            emp_id = conn.execute(
                "INSERT INTO employee(last_name, personnel_no, role_id, breathing_protection, entry_date, exit_date, "
                "sort_order) VALUES (?,?,?,?,?,?,?)",
                (p.last_name, p.personnel_no, roles[role_name], int(p.breathing_protection), entry.isoformat(),
                 exit_.isoformat() if exit_ else None, min(p.rows.values())),
            ).lastrowid
            created += 1
        # Die Excel-Datei gilt für die importierten Jahre als maßgeblich
        for y in years:
            conn.execute("DELETE FROM day_entry WHERE employee_id = ? AND date BETWEEN ? AND ?",
                         (emp_id, f"{y}-01-01", f"{y}-12-31"))
        conn.executemany("INSERT INTO day_entry(employee_id, date, code) VALUES (?,?,?)",
                         [(emp_id, d.isoformat(), c) for d, c in sorted(p.entries.items())])
        entries += len(p.entries)
    return created, updated, entries
