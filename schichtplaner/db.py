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
    # 2: Warte, Innenläufer, REA-Läufer und 6. Mann nur für Kraftwerker (Meister werden nicht
    #    eingeteilt). Nur dort, wo noch keine Rollen festgelegt sind.
    """
    INSERT INTO position_role(position_id, role_id)
    SELECT p.id, r.id FROM position p, role r
    WHERE r.name = 'Kraftwerker'
      AND p.name IN ('Warte 1', 'Warte 2', 'Innenläufer', 'REA-Läufer', '6. Mann')
      AND NOT EXISTS (SELECT 1 FROM position_role x WHERE x.position_id = p.id);
    """,
    # 3: Farben wie im Excel-Urlaubsplan (nur Codes, deren Farbe noch nie geändert wurde)
    """
    CREATE TEMP TABLE farben(code TEXT, alt TEXT, neu TEXT);
    INSERT INTO farben VALUES
      ('A','#dcfce7','#a1bd38'), ('W','#bbf7d0','#b5d45b'), ('M','#bbf7d0','#ffa3a6'),
      ('R','#bbf7d0','#e3d4bc'), ('TD','#e0f2fe','#b3b3b3'), ('U','#fde68a','#c1e3fc'),
      ('X','#fef3c7','#0078dc'), ('V','#fef9c3','#ffea00'), ('F','#fed7aa','#8cccf7'),
      ('AZ','#fdba74','#de3a6b'), ('SU','#fcd34d','#ff87bb'), ('MA','#e9d5ff','#5cbcf5'),
      ('FS','#bae6fd','#b3b3b3'), ('SS','#7dd3fc','#b3b3b3'), ('NS','#a5b4fc','#b3b3b3'),
      ('EH','#c7d2fe','#e6252e'), ('SEM','#c4b5fd','#ed8c1c'), ('RU','#e5e7eb','#c8c8c8'),
      ('TZ','#e5e7eb','#ff3399'), ('K','#fecaca','#69ab46');
    UPDATE day_code SET color = (SELECT neu FROM farben f WHERE f.code = day_code.code)
    WHERE color = (SELECT alt FROM farben f WHERE f.code = day_code.code);
    DROP TABLE farben;
    """,
    # 4: Zwischenablage für die hochgeladene Excel-Datei (Import in zwei Schritten)
    """
    CREATE TABLE import_file (id INTEGER PRIMARY KEY CHECK (id = 1), name TEXT, data BLOB NOT NULL);
    """,
    # 5: Kürzel, das eine Position im Urlaubsplan einträgt (wie im Excel: Warte = W,
    #    Innenläufer = M, REA-Läufer = R, sonst A)
    """
    ALTER TABLE position ADD COLUMN day_code TEXT REFERENCES day_code(code);
    UPDATE position SET day_code = CASE name
        WHEN 'Warte 1' THEN 'W' WHEN 'Warte 2' THEN 'W' WHEN 'Innenläufer' THEN 'M'
        WHEN 'REA-Läufer' THEN 'R' ELSE 'A' END;
    """,
    # 6: Wer bei Block-Stillstand in der Warte ist (im Ausdruck fett, wie im Excel) und
    #    Warte-Einstellung je Mitarbeiter (normal, wenig = kein Blockfahrer, dauer = Dauerwarte)
    """
    ALTER TABLE employee ADD COLUMN warte TEXT NOT NULL DEFAULT 'normal';
    CREATE TABLE standstill (
        date TEXT PRIMARY KEY,
        employee_id INTEGER NOT NULL REFERENCES employee(id) ON DELETE CASCADE
    );
    """,
]

ROLES = ["Kraftwerker", "Elektriker", "Meister"]

# Legende und Farben aus "Urlaubsplan Gelb" (bedingte Formatierung).
# counts_as_absent entspricht der Excel-Formel "Anwesende MA".
CODES = [
    ("A", "Anwesend", 0, "#a1bd38"),
    ("W", "Warte", 0, "#b5d45b"),
    ("M", "Maschine", 0, "#ffa3a6"),
    ("R", "REA", 0, "#e3d4bc"),
    ("TD", "Tagdienst", 0, "#b3b3b3"),
    ("U", "Urlaub", 1, "#c1e3fc"),
    ("X", "Geplant", 1, "#0078dc"),
    ("V", "Vielleicht", 1, "#ffea00"),
    ("F", "Flexitag", 1, "#8cccf7"),
    ("AZ", "AZV-Tag", 1, "#de3a6b"),
    ("SU", "Sonderurlaub", 1, "#ff87bb"),
    ("MA", "Mehrarbeit", 1, "#5cbcf5"),
    ("FS", "Vertretung Früh", 1, "#b3b3b3"),
    ("SS", "Vertretung Spät", 1, "#b3b3b3"),
    ("NS", "Vertretung Nacht", 1, "#b3b3b3"),
    ("EH", "Erste-Hilfe-Kurs", 1, "#e6252e"),
    ("SEM", "Seminar", 1, "#ed8c1c"),
    ("RU", "Ruhestunden", 1, "#c8c8c8"),
    ("TZ", "Teilzeit", 1, "#ff3399"),
    ("K", "Krank", 1, "#69ab46"),
]

# Positionen aus "Einteilung Schicht": (Name, Pflicht, mehrere Personen, erlaubte Rollen, Kürzel im Urlaubsplan)
POSITIONS = [
    ("Warte 1", 1, 0, ["Kraftwerker"], "W"),
    ("Warte 2", 0, 0, ["Kraftwerker"], "W"),
    ("Innenläufer", 1, 0, ["Kraftwerker"], "M"),
    ("REA-Läufer", 1, 0, ["Kraftwerker"], "R"),
    ("SE", 1, 1, ["Elektriker"], "A"),
    ("6. Mann", 0, 0, ["Kraftwerker"], "A"),
    ("Zusatz", 0, 1, [], "A"),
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
        for i, (name, required, multiple, roles, code) in enumerate(POSITIONS):
            cur = conn.execute(
                "INSERT OR IGNORE INTO position(name, sort_order, required, multiple, day_code) VALUES (?,?,?,?,?)",
                (name, i, required, multiple, code),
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
