"""Seite und Aktionen für den Excel-Import."""
from __future__ import annotations

import sqlite3

from . import importer, xlsx
from .actions import Form
from .html import action_form, attr, esc, hidden

MAX_UPLOAD = 20_000_000


def _load(conn: sqlite3.Connection):
    row = conn.execute("SELECT name, data FROM import_file WHERE id = 1").fetchone()
    if not row:
        return None, None
    return row["name"], xlsx.read(row["data"])


def _codes(conn: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conn.execute("SELECT code FROM day_code")}


def store_upload(conn: sqlite3.Connection, name: str, data: bytes) -> None:
    if len(data) > MAX_UPLOAD:
        raise ValueError("Datei ist zu groß (höchstens 20 MB)")
    try:
        sheets = xlsx.read(data)
    except Exception:
        raise ValueError("Die Datei konnte nicht gelesen werden. Bitte eine .xlsx-Datei wählen.") from None
    if not importer.year_sheets(sheets):
        raise ValueError("In der Datei gibt es kein Blatt mit einer Jahreszahl als Namen (z. B. 2026).")
    with conn:
        conn.execute("INSERT OR REPLACE INTO import_file(id, name, data) VALUES (1, ?, ?)", (name, data))


def page(conn: sqlite3.Connection, query_years: str) -> str:
    name, sheets = _load(conn)
    out = ["<h1>Aus Excel übernehmen</h1>"]
    if sheets is None:
        out.append(
            '<section class="karte"><p>Lade deinen bisherigen <b>Urlaubsplan</b> als .xlsx-Datei hoch. '
            'Im nächsten Schritt siehst du, welche Mitarbeiter und Einträge übernommen werden, und kannst auswählen.</p>'
            '<form method="post" action="/import/hochladen" enctype="multipart/form-data" class="zeile umbruch oben">'
            '<input type="file" name="datei" accept=".xlsx" required class="feld">'
            '<button class="knopf2 hervor">Hochladen und prüfen</button></form>'
            '<p class="klein">Die Datei bleibt auf diesem Rechner und wird nach dem Import gelöscht.</p></section>')
        return "".join(out)

    all_years = importer.year_sheets(sheets)
    chosen = [int(y) for y in query_years.split(",") if y.strip().isdigit() and int(y) in all_years] \
        or [all_years[-1]]
    a = importer.analyze(sheets, chosen, _codes(conn))
    existing = {r[0].lower() for r in conn.execute("SELECT last_name FROM employee")}
    roles = [r[0] for r in conn.execute("SELECT name FROM role ORDER BY sort_order")]

    year_checks = "".join(
        f'<label class="haken"><input type="checkbox" name="j" value="{y}"{" checked" if y in chosen else ""}> {y}</label>'
        for y in all_years)
    out.append(
        f'<section class="karte"><p>Datei: <b>{esc(name)}</b></p>'
        '<form method="get" action="/import" class="zeile umbruch" onsubmit="'
        "var v=[].slice.call(this.querySelectorAll('input[name=j]:checked')).map(function(x){return x.value});"
        "this.jahre.value=v.join(',');[].forEach.call(this.querySelectorAll('input[name=j]'),function(x){x.disabled=true});\">"
        f'<span>Jahre:</span>{year_checks}<input type="hidden" name="jahre">'
        '<button class="knopf2">Vorschau aktualisieren</button></form>'
        + action_form("import-verwerfen", "/import", '<button class="link leise klein">andere Datei wählen</button>', "oben")
        + "</section>")

    rows = []
    keys = sorted(a.persons, key=lambda k: (importer.GROUP_ROLES.index(a.persons[k].role), min(a.persons[k].rows.values())))
    last = max(chosen)
    for i, key in enumerate(keys):
        p = a.persons[key]
        years = sorted(p.rows)
        status = "schon angelegt, wird ergänzt" if key in existing else "neu"
        gone = "" if years[-1] == last else f", ausgeschieden {years[-1]}"
        role_opts = "".join(f'<option{" selected" if r == p.role else ""}>{esc(r)}</option>' for r in roles)
        rows.append(
            f'<tr><td><input type="checkbox" name="p_{i}" checked aria-label="übernehmen">{hidden(f"k_{i}", key)}</td>'
            f'<td><b>{esc(p.last_name)}</b>{"<span class=as>AS</span>" if p.breathing_protection else ""}</td>'
            f'<td><select name="r_{i}" class="feld">{role_opts}</select></td>'
            f'<td>{years[0]}–{years[-1]}{gone}</td><td>{len(p.entries)}</td><td class="leise">{status}</td></tr>')
    table = ('<div class="tabelle-scroll"><table class="liste-tabelle"><thead><tr><th></th><th>Name</th><th>Rolle</th>'
             '<th>Jahre</th><th>Einträge</th><th></th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")
    notes = ""
    if a.unknown:
        notes += '<p class="klein">Unbekannte Kürzel, werden nicht übernommen: ' + esc(
            ", ".join(f"{k} ({v}×)" for k, v in sorted(a.unknown.items()))) + "</p>"
    for prob in a.problems:
        notes += f'<p class="fehler">{esc(prob)}</p>'
    out.append(
        '<section class="karte"><h2>Mitarbeiter</h2>'
        '<p class="klein">Haken weg bei allen, die nicht übernommen werden sollen (z. B. wer nicht mehr in der Schicht ist). '
        'AS = Atemschutzträger (im Excel orange). Die Rolle ergibt sich aus der Gruppe im Excel und lässt sich hier ändern.</p>'
        + action_form("import-ausfuehren", "/import",
                      hidden("jahre", ",".join(map(str, chosen))) + table + notes +
                      f'<p class="klein">Für {esc(", ".join(map(str, chosen)))} ersetzen die Einträge aus der Datei die bisherigen '
                      'Einträge der ausgewählten Mitarbeiter.</p><button class="knopf">Jetzt übernehmen</button>')
        + "</section>")
    return "".join(out)


def run_import(conn: sqlite3.Connection, f: Form) -> str:
    _, sheets = _load(conn)
    if sheets is None:
        raise ValueError("Keine Datei hochgeladen")
    years = [int(y) for y in f.get("jahre").split(",") if y.strip().isdigit()]
    a = importer.analyze(sheets, years, _codes(conn))
    include = {}
    for k, v in f.pairs:
        if k.startswith("p_") and v == "on":
            i = k[2:]
            include[f.get(f"k_{i}")] = f.get(f"r_{i}")
    if not include:
        raise ValueError("Niemand ausgewählt")
    created, updated, entries = importer.apply(conn, a, include)
    conn.execute("DELETE FROM import_file")
    return f"Übernommen: {created} neu, {updated} ergänzt, {entries} Einträge im Urlaubsplan."


def discard(conn: sqlite3.Connection, f: Form) -> str:
    conn.execute("DELETE FROM import_file")
    return ""
