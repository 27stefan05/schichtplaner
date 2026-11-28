"""Ausdruck der Einteilung, aufgebaut wie die Excel-Vorlage "Personaleinsatz Schicht Gelb".

Maße und Farben stammen aus der Excel-Datei: Arial 10, Kopf 18 pt fett in Blau,
Spaltenbreiten 10,3 / 3 / 13,4 ... / 20,4 Zeichen, Zeilenhöhen 14,1 / 6,75 / 17,1 pt,
A4 quer. Wer bei Block-Stillstand in der Warte ist, steht fett.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from urllib.parse import quote

from .dates import WOCHENTAGE
from .html import attr, esc
from .planning import Day, Position, get_rhythm, load_employees, load_positions, load_range
from .rhythm import LABEL, week_name

BLUE = "#0078DC"
YELLOW = "#FFF67D"
SHIFT_FILL = {"F": "#B5D45B", "F12": "#B5D45B", "S": "#FFF67D", "N": "#FFA3A6", "N12": "#FFA3A6", "-": "#C8C8C8"}

# Spaltenbreiten aus der Excel-Datei (Zeichen), umgerechnet wie Excel: Pixel = Breite * 7 + 5
_WIDTHS = [10.33, 3, 13.44, 3, 13.44, 3, 13.44, 3, 13.44, 3, 13.44, 3, 13.44, 3, 20.44]
_PX = [w * 7 + 5 for w in _WIDTHS]
COLS = [round(p / sum(_PX) * 100, 3) for p in _PX]

# Bezugstag für das Abwechseln der fett gedruckten Warte (Montag 16.11.2026: Warte 1)
STANDSTILL_ANCHOR = dt.date(2026, 11, 16)

FIRST_AID_SVG = (
    f'<svg viewBox="0 0 24 24" width="30" height="30" aria-hidden="true"><path fill="{BLUE}" '
    'd="M9 3h6a2 2 0 0 1 2 2v1h3a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h3V5a2 2 0 0 1 2-2Zm0 '
    '2v1h6V5H9Zm1.5 4v3h-3v3h3v3h3v-3h3v-3h-3V9h-3Z"/></svg>')
FIRE_SVG = (
    f'<svg viewBox="0 0 24 24" width="28" height="32" aria-hidden="true"><path fill="{BLUE}" '
    'd="M12 1c1 4 6 6.5 6 12.5A6 6 0 0 1 6 13.5c0-2.6 1.3-4.4 2.6-5.6.2 1.7 1 2.9 2.2 3.4C10.6 7.8 11 4 12 1Zm0 '
    '12a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Zm0 1.6a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8Z"/></svg>')


MAX_LOGO = 1_000_000
_IMAGE_TYPES = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"GIF87a": "image/gif",
                b"GIF89a": "image/gif"}


def store_logo(conn: sqlite3.Connection, data: bytes) -> None:
    """Logo für den Ausdruck (PNG, JPG oder GIF) als data-URL in den Einstellungen ablegen."""
    import base64
    if not data:
        raise ValueError("Bitte ein Bild auswählen")
    if len(data) > MAX_LOGO:
        raise ValueError("Das Bild ist zu groß (höchstens 1 MB)")
    mime = next((m for magic, m in _IMAGE_TYPES.items() if data.startswith(magic)), None)
    if not mime:
        raise ValueError("Bitte ein Bild als PNG, JPG oder GIF hochladen")
    uri = f"data:{mime};base64," + base64.b64encode(data).decode()
    conn.execute("INSERT OR REPLACE INTO setting VALUES ('print.logo', ?)", (uri,))


def warte_people(day: Day, positions: list[Position]) -> list[int]:
    """Personen auf den Warte-Positionen (Kürzel W) in der Reihenfolge Warte 1, Warte 2."""
    out = []
    for p in positions:
        if p.day_code != "W":
            continue
        for pid, eid in day.assignments:
            if pid == p.id and eid not in out:
                out.append(eid)
    return out


def standstill_person(day: Day, positions: list[Position], stored: int | None) -> int | None:
    """Wer bei Stillstand in der Warte ist: gespeicherte Wahl, sonst täglich abwechselnd Warte 1 / Warte 2."""
    people = warte_people(day, positions)
    if stored in people:
        return stored
    if not people:
        return None
    if len(people) == 1:
        return people[0]
    return people[(day.date - STANDSTILL_ANCHOR).days % 2]


def load_standstill(conn: sqlite3.Connection, start: dt.date, count: int) -> dict[str, int]:
    end = start + dt.timedelta(days=count - 1)
    return dict(conn.execute("SELECT date, employee_id FROM standstill WHERE date BETWEEN ? AND ?",
                             (start.isoformat(), end.isoformat())).fetchall())


def header_label(name: str) -> str:
    """'Warte 1' wird wie im Excel zweizeilig: 'Warte' / '1.'"""
    parts = name.split()
    if len(parts) == 2 and parts[1].isdigit():
        return f"{esc(parts[0])}<br>{esc(parts[1])}."
    return esc(name)


def render(conn: sqlite3.Connection, start: dt.date, admin: bool = False, error: str = "") -> str:
    anchor, pattern = get_rhythm(conn)
    days = load_range(conn, start, 7)
    positions = load_positions(conn)[:7]
    employees = {e.id: e for e in load_employees(conn)}
    stored = load_standstill(conn, start, 7)
    logo = conn.execute("SELECT value FROM setting WHERE key = 'print.logo'").fetchone()
    end = start + dt.timedelta(days=6)
    ncols = len(positions)

    def last(eid: int) -> str:
        e = employees.get(eid)
        return e.last_name if e else "?"

    # Kopf: Logo, Titel, Zeitraum
    logo_html = f'<img src={attr(logo[0])} alt="" class="logo">' if logo else ""
    rows = [
        '<tr class="h141">'
        f'<td colspan="2" rowspan="2" class="gelb logozelle">{logo_html}</td>'
        '<td colspan="3" rowspan="2" class="gelb"></td>'
        '<td colspan="6" rowspan="2" class="gelb titel">Personaleinsatz Schicht Gelb</td>'
        '<td rowspan="2" class="gelb"></td>'
        f'<td rowspan="2" class="gelb titel rechts">{start:%d.%m.}</td>'
        '<td rowspan="2" class="gelb titel">-</td>'
        f'<td rowspan="2" class="gelb titel links">{end:%d.%m.%y}</td></tr>',
        '<tr class="h141"></tr>',
        '<tr class="h675"><td colspan="15"></td></tr>',
    ]

    # Symbolzeile: Ersthelfer (Innenläufer) und Feuerwehr (alle aktiven Mitarbeiter, je 3 untereinander)
    active = [e for e in employees.values() if any(e in d.active for d in days)]
    groups = [active[i:i + 3] for i in range(0, len(active), 3)][:4]
    name_cells = "".join(
        f'<td colspan="2" class="namen">{"<br>".join(esc(e.last_name) for e in g)}</td>' for g in groups)
    used = 7 + 2 * len(groups)
    rows.append(
        '<tr class="symbole"><td></td><td></td>'
        f'<td class="symbol rechts">{FIRST_AID_SVG}</td>'
        '<td colspan="2" class="links">Innenläufer</td><td></td>'
        f'<td class="symbol rechts">{FIRE_SVG}</td>'
        f'{name_cells}' + ('<td></td>' * (15 - used)) + '</tr>')
    rows.append('<tr class="h675"><td colspan="15"></td></tr>')

    # Spaltenköpfe
    head = ['<td></td>']
    for i in range(7):
        head.append('<td></td>')
        head.append(f'<td class="gelb blau kopfzelle">{header_label(positions[i].name)}</td>' if i < ncols
                    else '<td></td>')
    rows.append('<tr class="h26">' + "".join(head) + '</tr>')
    rows.append('<tr class="h132"><td colspan="15"></td></tr>')

    # Tage
    for d in days:
        fill = SHIFT_FILL.get(d.shift, "#C8C8C8")
        label = LABEL.get(d.shift, "") if d.shift != "-" else ""
        bold = standstill_person(d, positions, stored.get(d.key)) if d.shift != "-" else None
        cells = []
        for i in range(7):
            cells.append('<td rowspan="2"></td>' if i else "")
            if i >= ncols:
                cells.append('<td rowspan="2"></td>')
                continue
            names = [eid for pid, eid in d.assignments if pid == positions[i].id] if d.shift != "-" else []
            text = "<br>".join(f"<b>{esc(last(e))}</b>" if e == bold else esc(last(e)) for e in names)
            cells.append(f'<td rowspan="2" class="pos" style="background:{fill}">{text}</td>')
        rows.append(
            f'<tr class="h171"><td class="gelb blau datum">{WOCHENTAGE[d.date.weekday()]} {d.date:%d.%m.}</td>'
            '<td rowspan="2"></td>' + "".join(cells) + '</tr>')
        rows.append(f'<tr class="h171"><td class="schicht" style="background:{fill}">{esc(label)}</td></tr>')
        rows.append('<tr class="h132"><td colspan="15"></td></tr>')

    rows.append('<tr><td colspan="15" class="sonstiges">Sonstiges: <b>Fett</b> gedruckt ist bei Block Stillstand '
                'in der Warte eingeteilt</td></tr>')

    tools = ""
    if error:
        tools += f'<p class="leiste fehler">{esc(error)}</p>'
    if admin:
        back = quote(f"/einteilung/druck?woche={start.isoformat()}")
        tools += (
            f'<form class="leiste" method="post" enctype="multipart/form-data" action="/logo/hochladen?zurueck={back}">'
            '<span>Logo oben links:</span><input type="file" name="datei" accept="image/png,image/jpeg,image/gif" required>'
            '<button>Logo hochladen</button></form>')
        if logo:
            tools += (f'<form class="leiste" method="post" action="/aktion/logo-loeschen">'
                      f'<input type="hidden" name="zurueck" value={attr("/einteilung/druck?woche=" + start.isoformat())}>'
                      '<a href="#" onclick="this.closest(\'form\').submit();return false">Logo entfernen</a></form>')
    cols = "".join(f'<col style="width:{w}%">' for w in COLS)
    title = f"{week_name(start, anchor, pattern)} {start:%d.%m.} bis {end:%d.%m.%Y}"
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Einteilung {esc(title)}</title>
<style>
/* Seitenrand 0: dann druckt der Browser keine eigene Kopf-/Fußzeile (Adresse, Datum, Seitenzahl).
   Den Rand wie im Excel übernimmt .blatt beim Drucken. */
@page {{ size: A4 landscape; margin: 0; }}
* {{ box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
body {{ margin: 0; background: #fff; color: #000; font: 10pt Arial, Helvetica, sans-serif; }}
.blatt {{ width: 26.1cm; margin: 0 auto; }}
.leiste {{ display: flex; gap: 8px; align-items: center; padding: 12px 0; font-family: system-ui, sans-serif; }}
.leiste a, .leiste button {{ font: inherit; padding: 6px 12px; border: 1px solid #999; border-radius: 6px;
  background: #fff; color: #000; text-decoration: none; cursor: pointer; }}
.fehler {{ color: #b91c1c; }}
.leiste button {{ background: #facc15; border-color: #eab308; font-weight: 600; }}
table {{ width: 100%; page-break-inside: avoid; border-collapse: collapse; table-layout: fixed; }}
td {{ padding: 0 2px; vertical-align: middle; text-align: center; overflow: hidden; line-height: 1.15; }}
.gelb {{ background: {YELLOW}; }}
.blau {{ color: {BLUE}; }}
.titel {{ color: {BLUE}; font-size: 18pt; font-weight: bold; white-space: nowrap; }}
.rechts {{ text-align: right; }}
.links {{ text-align: left; }}
.logozelle {{ text-align: left; padding: 0; }}
.logo {{ max-height: 28pt; max-width: 100%; display: block; }}
.h141 {{ height: 14.1pt; }}
.h675 td {{ height: 6.75pt; padding: 0; }}
.h132 td {{ height: 13.2pt; padding: 0; }}
.h171 {{ height: 17.1pt; }}
.h26 {{ height: 25.95pt; }}
.symbole {{ height: 39.15pt; }}
.symbol svg {{ vertical-align: middle; }}
.namen {{ text-align: left; vertical-align: top; }}
.kopfzelle {{ font-size: 10pt; }}
.datum {{ white-space: nowrap; }}
.pos {{ font-size: 10pt; }}
.sonstiges {{ border: 1px solid #000; page-break-inside: avoid; height: 39.6pt; text-align: left; vertical-align: top; }}
.klasse {{ text-align: center; font: 10pt Calibri, Carlito, Arial, sans-serif; height: 1.5cm; padding-top: 0.76cm;
  display: none; }}
@media print {{ .leiste {{ display: none; }} .blatt {{ width: auto; padding: 0 1.78cm; }}
  .klasse {{ display: block; }} }}
</style></head><body>
<div class="blatt">
<div class="klasse">Intern</div>
<div class="leiste"><button onclick="window.print()">Drucken</button>
<a href="/einteilung?woche={start.isoformat()}">Zurück zur Einteilung</a><span>{esc(title)}</span></div>
{tools}
<table><colgroup>{cols}</colgroup>
{"".join(rows)}
</table></div></body></html>"""
