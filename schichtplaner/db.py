"""Datenbank: eine SQLite-Datei. Aufbau und Grunddaten."""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

from .rhythm import DEFAULT_ANCHOR, DEFAULT_PATTERN

# Jede Änderung am Aufbau bekommt einen neuen Eintrag. Bereits angewendete werden
# über "PRAGMA user_version" erkannt, die Daten bleiben bei Updates erhalten.
MIGRATIONS = [
    """
    CREATE TABLE role (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        sort_order INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE employee (
        id INTEGER PRIMARY KEY,
        first_name TEXT,
        last_name TEXT NOT NULL,
        personnel_no TEXT,
        role_id INTEGER NOT NULL REFERENCES role(id),
        breathing_protection INTEGER NOT NULL DEFAULT 0,
        entry_date TEXT NOT NULL,
        exit_date TEXT,
        sort_order INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE position (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        sort_order INTEGER NOT NULL DEFAULT 0,
        required INTEGER NOT NULL DEFAULT 1,
        multiple INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE position_role (
        position_id INTEGER NOT NULL REFERENCES position(id) ON DELETE CASCADE,
        role_id INTEGER NOT NULL REFERENCES role(id) ON DELETE CASCADE,
        PRIMARY KEY (position_id, role_id)
    );
    CREATE TABLE day_code (
        code TEXT PRIMARY KEY,
        label TEXT NOT NULL,
        counts_as_absent INTEGER NOT NULL DEFAULT 1,
        color TEXT NOT NULL DEFAULT '#e5e7eb',
        sort_order INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE day_entry (
        employee_id INTEGER NOT NULL REFERENCES employee(id) ON DELETE CASCADE,
        date TEXT NOT NULL,
        code TEXT NOT NULL REFERENCES day_code(code),
        PRIMARY KEY (employee_id, date)
    );
    CREATE INDEX day_entry_date ON day_entry(date);
    CREATE TABLE assignment (
        date TEXT NOT NULL,
        position_id INTEGER NOT NULL REFERENCES position(id) ON DELETE CASCADE,
        employee_id INTEGER NOT NULL REFERENCES employee(id) ON DELETE CASCADE,
        PRIMARY KEY (date, position_id, employee_id)
    );
    CREATE TABLE period (
        id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL,
        start TEXT NOT NULL,
        "end" TEXT NOT NULL,
        note TEXT
    );
    CREATE TABLE task_type (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE,
        description TEXT,
        yearly_quota INTEGER,
        only_breathing_protection INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE task_completion (
        id INTEGER PRIMARY KEY,
        task_type_id INTEGER NOT NULL REFERENCES task_type(id) ON DELETE CASCADE,
        employee_id INTEGER NOT NULL REFERENCES employee(id) ON DELETE CASCADE,
        date TEXT NOT NULL,
        note TEXT
    );
    CREATE TABLE shift_task (
        id INTEGER PRIMARY KEY,
        date TEXT NOT NULL,
        title TEXT NOT NULL,
        done INTEGER NOT NULL DEFAULT 0,
        task_type_id INTEGER REFERENCES task_type(id) ON DELETE SET NULL
    );
    CREATE INDEX shift_task_date ON shift_task(date);
    CREATE TABLE setting (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
]

ROLES = ["Kraftwerker", "Elektriker", "Meister"]

# Legende aus "Urlaubsplan Gelb". counts_as_absent entspricht der Excel-Formel "Anwesende MA".
CODES = [
    ("A", "Anwesend", 0, "#dcfce7"),
    ("W", "Warte", 0, "#bbf7d0"),
    ("M", "Maschine", 0, "#bbf7d0"),
    ("R", "REA", 0, "#bbf7d0"),
    ("TD", "Tagdienst", 0, "#e0f2fe"),
    ("U", "Urlaub", 1, "#fde68a"),
    ("X", "Geplant", 1, "#fef3c7"),
    ("V", "Vielleicht", 1, "#fef9c3"),
    ("F", "Flexitag", 1, "#fed7aa"),
    ("AZ", "AZV-Tag", 1, "#fdba74"),
    ("SU", "Sonderurlaub", 1, "#fcd34d"),
    ("MA", "Mehrarbeit", 1, "#e9d5ff"),
    ("FS", "Vertretung Früh", 1, "#bae6fd"),
    ("SS", "Vertretung Spät", 1, "#7dd3fc"),
    ("NS", "Vertretung Nacht", 1, "#a5b4fc"),
    ("EH", "Erste-Hilfe-Kurs", 1, "#c7d2fe"),
    ("SEM", "Seminar", 1, "#c4b5fd"),
    ("RU", "Ruhestunden", 1, "#e5e7eb"),
    ("TZ", "Teilzeit", 1, "#e5e7eb"),
    ("K", "Krank", 1, "#fecaca"),
]

# Positionen aus "Einteilung Schicht": (Name, Pflicht, mehrere Personen, erlaubte Rollen)
POSITIONS = [
    ("Warte 1", 1, 0, []),
    ("Warte 2", 0, 0, []),
    ("Innenläufer", 1, 0, []),
    ("REA-Läufer", 1, 0, []),
    ("SE", 1, 1, ["Elektriker"]),
    ("6. Mann", 0, 0, []),
    ("Zusatz", 0, 1, []),
]

EXAMPLE_EMPLOYEES = [
    ("Beispiel 1", "Kraftwerker", 0), ("Beispiel 2", "Kraftwerker", 1),
    ("Beispiel 3", "Kraftwerker", 0), ("Beispiel 4", "Kraftwerker", 0),
    ("Beispiel 5", "Kraftwerker", 1), ("Beispiel 6", "Elektriker", 0),
    ("Beispiel 7", "Elektriker", 1), ("Beispiel 8", "Meister", 1),
    ("Beispiel 9", "Meister", 1),
]


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    for i, script in enumerate(MIGRATIONS[version:], start=version + 1):
        conn.executescript("BEGIN;" + script + f"; PRAGMA user_version = {i}; COMMIT;")


def seed(conn: sqlite3.Connection, examples: bool = False) -> None:
    """Legt fehlende Grunddaten an. Vorhandene Einträge werden nie überschrieben."""
    with conn:
        for i, name in enumerate(ROLES):
            conn.execute("INSERT OR IGNORE INTO role(name, sort_order) VALUES (?, ?)", (name, i))
        for i, (code, label, absent, color) in enumerate(CODES):
            conn.execute(
                "INSERT OR IGNORE INTO day_code(code, label, counts_as_absent, color, sort_order) VALUES (?,?,?,?,?)",
                (code, label, absent, color, i),
            )
        for i, (name, required, multiple, roles) in enumerate(POSITIONS):
            cur = conn.execute(
                "INSERT OR IGNORE INTO position(name, sort_order, required, multiple) VALUES (?,?,?,?)",
                (name, i, required, multiple),
            )
            if cur.rowcount:
                for r in roles:
                    conn.execute(
                        "INSERT INTO position_role(position_id, role_id) SELECT ?, id FROM role WHERE name = ?",
                        (cur.lastrowid, r),
                    )
        conn.execute(
            "INSERT OR IGNORE INTO task_type(name, description, yearly_quota) VALUES (?,?,?)",
            ("Feuerwehrübung", "Pflichtübung pro Jahr", 6),
        )
        conn.execute("INSERT OR IGNORE INTO setting VALUES ('rhythm.anchor', ?)", (DEFAULT_ANCHOR.isoformat(),))
        conn.execute("INSERT OR IGNORE INTO setting VALUES ('rhythm.pattern', ?)", (" ".join(DEFAULT_PATTERN),))
        if examples and conn.execute("SELECT COUNT(*) FROM employee").fetchone()[0] == 0:
            for i, (name, role, bp) in enumerate(EXAMPLE_EMPLOYEES):
                conn.execute(
                    "INSERT INTO employee(last_name, role_id, breathing_protection, entry_date, sort_order) "
                    "SELECT ?, id, ?, ?, ? FROM role WHERE name = ?",
                    (name, bp, dt.date(2026, 1, 1).isoformat(), i, role),
                )


def init(path: Path, examples: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        migrate(conn)
        seed(conn, examples)
    finally:
        conn.close()
