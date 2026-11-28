"""Seiten (GET). Jede Funktion bekommt den Kontext und liefert (Titel, HTML)."""
from __future__ import annotations

import datetime as dt
import sqlite3
from dataclasses import dataclass

from .dates import (MONATE, WOCHENTAGE, add_months, fmt_date, fmt_day, is_weekend,
                    month_days, parse_day_or, today)
from .html import action_form, attr, color_style, esc, hidden, options
from .planning import get_rhythm, load_codes, load_employees, load_periods, load_positions, load_range
from .quota import is_active_on, prorated_quota
from .print_page import load_standstill, standstill_person, warte_people
from .rhythm import CSS, LABEL, SHORT, is_workday, next_week_start, prev_week_start, week_name, week_start


@dataclass
class Ctx:
    conn: sqlite3.Connection
    access: str
    query: dict[str, str]
    path: str

    @property
    def admin(self) -> bool:
        return self.access == "admin"

    @property
    def back(self) -> str:
        qs = "&".join(f"{k}={v}" for k, v in self.query.items() if k in ("woche", "monat", "jahr"))
        return self.path + (f"?{qs}" if qs else "")


def badge(kind: str) -> str:
    return f'<span class="badge {CSS[kind]}">{esc(LABEL[kind])}</span>'


def warn(text: str) -> str:
    return f'<span class="warnung">{esc(text)}</span>'


def nav_bar(prev: str, nxt: str, todayh: str, title: str) -> str:
    return (
        f'<div class="leiste"><a class="knopf2" href={attr(prev)} aria-label="Zurück">‹</a>'
        f'<a class="knopf2" href={attr(todayh)}>Heute</a>'
        f'<a class="knopf2" href={attr(nxt)} aria-label="Weiter">›</a><h1>{esc(title)}</h1></div>'
    )


# ---------------------------------------------------------------- Übersicht

def overview(ctx: Ctx) -> tuple[str, str]:
    start = today()
    days = load_range(ctx.conn, start, 7)
    positions = load_positions(ctx.conn)
    names = {e.id: e.name for e in load_employees(ctx.conn)}
    labels = {r["code"]: r["label"] for r in load_codes(ctx.conn)}
    periods = load_periods(ctx.conn, start, start + dt.timedelta(days=6))

    out = ["<h1>Die nächsten 7 Tage</h1>"]
    if periods:
        out.append('<div class="zeile">' + "".join(
            f'<span class="zeitraum">{esc(p["kind"])}{": " + esc(p["note"]) if p["note"] else ""}</span>'
            for p in periods) + "</div>")
    out.append('<div class="raster2">')
    for d in days:
        out.append(f'<section class="karte"><div class="karte-kopf"><h2>{fmt_day(d.date)}</h2>{badge(d.shift)}</div>')
        if is_workday(d.shift):
            rows = []
            for p in positions:
                who = [names.get(eid, "?") for pid, eid in d.assignments if pid == p.id]
                if not who and not p.required:
                    continue
                val = esc(", ".join(who)) if who else '<span class="leise">offen</span>'
                rows.append(f"<dt>{esc(p.name)}</dt><dd>{val}</dd>")
            out.append(f'<dl class="besetzung">{"".join(rows)}</dl>')
            out.append(f'<p class="klein">Anwesend {len(d.present)} · Atemschutz {d.breathing_present}</p>')
            missing = [p.name for p in positions if p.required and not any(pid == p.id for pid, _ in d.assignments)]
            if d.assignments and missing:
                out.append(warn("Unbesetzt: " + ", ".join(missing)))
        else:
            out.append('<p class="leise">Schicht Gelb hat frei.</p>')
        if d.absent:
            out.append('<p class="klein">Abwesend: ' + esc(", ".join(
                f"{e.name} ({labels.get(c, c)})" for e, c in d.absent)) + "</p>")
        if d.tasks or ctx.admin:
            out.append('<div class="aufgaben"><h3>Aufgaben</h3><ul>')
            for t in d.tasks:
                box = "☑" if t["done"] else "☐"
                title = f'<span class="{"erledigt" if t["done"] else ""}">{esc(t["title"])}</span>'
                if ctx.admin:
                    toggle = action_form("aufgabe-umschalten", ctx.back,
                                         hidden("id", t["id"]) + f'<button class="link" aria-label="Erledigt umschalten">{box}</button>')
                    delete = action_form("aufgabe-loeschen", ctx.back,
                                         hidden("id", t["id"]) + '<button class="link leise">entfernen</button>', "rechts")
                    out.append(f"<li>{toggle}{title}{delete}</li>")
                else:
                    out.append(f"<li><span>{box}</span>{title}</li>")
            out.append("</ul>")
            if ctx.admin:
                out.append(action_form(
                    "aufgabe-neu", ctx.back,
                    hidden("date", d.key) + '<input name="title" placeholder="Neue Aufgabe" class="feld breit">'
                    '<button class="knopf2">+</button>', "zeile"))
            out.append("</div>")
        out.append("</section>")
    out.append("</div>")
    return "Übersicht", "".join(out)


# ---------------------------------------------------------------- Einteilung

def assignment_page(ctx: Ctx) -> tuple[str, str]:
    anchor, pattern = get_rhythm(ctx.conn)
    # standardmäßig die nächste Schichtwoche, die nach heute beginnt
    fallback = next_week_start(week_start(today(), anchor, pattern), anchor, pattern)
    monday = week_start(parse_day_or(ctx.query.get("woche"), fallback), anchor, pattern)
    days = load_range(ctx.conn, monday, 7)
    positions = load_positions(ctx.conn)
    names = {e.id: e.name for e in load_employees(ctx.conn)}
    cycle = len(pattern)
    standstill = load_standstill(ctx.conn, monday, 7)
    sunday = monday + dt.timedelta(days=6)
    out = [nav_bar(f"/einteilung?woche={prev_week_start(monday, anchor, pattern)}",
                   f"/einteilung?woche={next_week_start(monday, anchor, pattern)}",
                   f"/einteilung?woche={week_start(today(), anchor, pattern)}",
                   f"{week_name(monday, anchor, pattern)} ({fmt_day(monday)} bis {fmt_day(sunday)})")]
    back = f"/einteilung?woche={monday}"
    if ctx.admin:
        out.append('<section class="karte">' + action_form(
            "einteilung-auto", back,
            hidden("woche", monday.isoformat()) +
            '<button class="knopf2 hervor">Schichtwoche automatisch einteilen</button>'
            f'<a class="knopf2" href="/einteilung/druck?woche={monday}" target="_blank">Drucken</a>'
            '<label class="haken klein"><input type="checkbox" name="ueberschreiben"> '
            'auch Tage neu einteilen, die schon eingeteilt sind</label>', "zeile umbruch")
            + '<p class="klein">Warte 1 und Innenläufer tauschen jeden Tag, möglichst mit denselben zwei Personen. '
            'Die übrigen Positionen werden nach den letzten 12 Wochen fair verteilt. '
            'Danach kannst du alles von Hand anpassen.</p></section>')
    for d in days:
        if not is_workday(d.shift):
            out.append(f'<div class="frei-zeile"><b>{fmt_day(d.date)}</b> {badge(d.shift)}</div>')
            continue
        present_ids = {e.id for e in d.present}
        assigned_ids = [eid for _, eid in d.assignments]
        doubles = sorted({i for i in assigned_ids if assigned_ids.count(i) > 1})
        absent_assigned = sorted({i for i in assigned_ids if i not in present_ids})
        missing = [p.name for p in positions if p.required and not any(pid == p.id for pid, _ in d.assignments)]
        unassigned = [e.name for e in d.present if e.id not in assigned_ids]
        head = [f"<h2>{fmt_day(d.date)}</h2>", badge(d.shift),
                f'<span class="klein">Anwesend {len(d.present)} · Atemschutz {d.breathing_present}</span>']
        if d.assignments and missing:
            head.append(warn("Unbesetzt: " + ", ".join(missing)))
        if doubles:
            head.append(warn("Doppelt: " + ", ".join(names.get(i, "?") for i in doubles)))
        if absent_assigned:
            head.append(warn("Eingeteilt, aber abwesend: " + ", ".join(names.get(i, "?") for i in absent_assigned)))
        fields = []
        for p in positions:
            current = [eid for pid, eid in d.assignments if pid == p.id]
            label = esc(p.name) + (" *" if p.required else "")
            if ctx.admin:
                cands = [e for e in d.active if p.can_hold(e) and (e.id in present_ids or e.id in current)]
                opts = [(e.id, e.name + ("" if e.id in present_ids else " (abwesend)")) for e in cands]
                slots = max(2, len(current)) if p.multiple else 1
                sels = "".join(
                    f'<select name="p_{p.id}" class="feld">{options(opts, current[i] if i < len(current) else None, "-")}</select>'
                    for i in range(slots))
                fields.append(f'<label class="feldgruppe"><span class="leise">{label}</span>{sels}</label>')
            else:
                fields.append(f'<div class="feldgruppe"><span class="leise">{label}</span>'
                              f'<div>{esc(", ".join(names.get(i, "?") for i in current) or "-")}</div></div>')
        if ctx.admin:
            warte_ids = warte_people(d, positions)
            if len(warte_ids) > 1:
                auto = standstill_person(d, positions, None)
                chosen = standstill.get(d.key)
                opts = [(i, names.get(i, "?")) for i in warte_ids]
                fields.append(
                    '<label class="feldgruppe"><span class="leise">Bei Stillstand in der Warte (fett)</span>'
                    f'<select name="stillstand" class="feld">'
                    f'{options(opts, chosen if chosen in warte_ids else None, "automatisch: " + names.get(auto, "?"))}'
                    '</select></label>')
        body = f'<div class="raster4">{"".join(fields)}</div>'
        if unassigned:
            body += f'<p class="klein">Noch frei: {esc(", ".join(unassigned))}</p>'
        out.append(f'<section class="karte"><div class="karte-kopf links">{"".join(head)}</div>')
        if ctx.admin:
            out.append(action_form("einteilung", back, hidden("date", d.key) + body + '<button class="knopf">Speichern</button>'))
            prev = d.date - dt.timedelta(days=cycle)
            out.append(action_form(
                "einteilung-kopieren", back,
                hidden("from", prev.isoformat()) + hidden("to", d.key) +
                f'<button class="knopf2" title="Einteilung vom {fmt_day(prev)} übernehmen">Wie vor {cycle} Tagen ({fmt_day(prev)})</button>',
                "oben inline"))
            out.append(action_form("einteilung-auto", back, hidden("date", d.key) +
                                   '<button class="knopf2" title="Diesen Tag neu automatisch einteilen">Automatisch</button>',
                                   "oben inline"))
        else:
            out.append(body)
        out.append("</section>")
    return "Einteilung", "".join(out)


# ---------------------------------------------------------------- Urlaubsplan

def view_switch(month_href: str, year_href: str, current: str) -> str:
    return (f'<div class="umschalter"><a href={attr(month_href)} class="{"aktiv" if current == "monat" else ""}">Monat</a>'
            f'<a href={attr(year_href)} class="{"aktiv" if current == "jahr" else ""}">Jahr</a></div>')


SUM_CODES = ["U", "AZ", "F", "K", "SEM"]


def vacation_year_page(ctx: Ctx, year: int) -> tuple[str, str]:
    first = dt.date(year, 1, 1)
    count = (dt.date(year + 1, 1, 1) - first).days
    days = load_range(ctx.conn, first, count)
    employees = [e for e in load_employees(ctx.conn)
                 if e.entry <= dt.date(year, 12, 31) and (not e.exit or e.exit >= first)]
    codes = load_codes(ctx.conn)
    color = {r["code"]: r["color"] for r in codes}
    t = today()

    month_head = "".join(
        f'<th colspan="{len(month_days(year, m))}" class="monat"><a href="/urlaub?monat={year}-{m:02d}">{MONATE[m - 1]}</a></th>'
        for m in range(1, 13))
    day_head = "".join(
        f'<th class="{"we " if is_weekend(d.date) else ""}{"heute" if d.date == t else ""}'
        f'{" mstart" if d.date.day == 1 else ""}">{d.date.day}</th>' for d in days)
    shift_head = "".join(f'<th class="{CSS[d.shift]}{" mstart" if d.date.day == 1 else ""}" title="{LABEL[d.shift]}">'
                         f'{SHORT[d.shift][:1]}</th>' for d in days)
    sums_head = "".join(f"<th>{c}</th>" for c in SUM_CODES)
    rows = []
    for e in employees:
        cells = []
        tally: dict[str, int] = {}
        for d in days:
            ms = " mstart" if d.date.day == 1 else ""
            if not is_active_on(d.date, e.entry, e.exit):
                cells.append(f'<td class="inaktiv{ms}"></td>')
                continue
            code = d.codes.get(e.id, "")
            if code:
                tally[code] = tally.get(code, 0) + 1
            style = f' style="{color_style(color[code])}"' if code in color else ""
            cls = ("we" if is_weekend(d.date) and not code else "") + ms
            cells.append(f'<td class="{cls}"{style} title="{fmt_date(d.date)}">{esc(code)}</td>')
        tag = '<span class="as" title="Atemschutzträger">AS</span>' if e.breathing_protection else ""
        sums = "".join(f'<td class="zahl">{tally.get(c, 0)}</td>' for c in SUM_CODES)
        rows.append(f'<tr><th class="name">{esc(e.name)}{tag}</th>{"".join(cells)}{sums}</tr>')
    work = [len(d.present) for d in days if is_workday(d.shift)]
    low = min(work) if work and min(work) < max(work) else None
    present_row = "".join(
        f'<td class="zahl{" rot" if is_workday(d.shift) and len(d.present) == low else ""}'
        f'{" mstart" if d.date.day == 1 else ""}">{len(d.present) if is_workday(d.shift) else ""}</td>' for d in days)
    bp_row = "".join(f'<td class="zahl{" mstart" if d.date.day == 1 else ""}">'
                     f'{d.breathing_present if is_workday(d.shift) else ""}</td>' for d in days)
    empty = "<td></td>" * len(SUM_CODES)
    table = (
        '<div class="tabelle-scroll" id="jahr"><table class="plan jahr"><thead>'
        f'<tr><th class="name"></th>{month_head}<th colspan="{len(SUM_CODES)}">Summe {year}</th></tr>'
        f'<tr><th class="name">Mitarbeiter</th>{day_head}{sums_head}</tr>'
        f'<tr><th class="name leise">Schicht</th>{shift_head}{empty}</tr></thead><tbody>'
        + "".join(rows) +
        f'<tr class="summe"><th class="name">Anwesende MA</th>{present_row}{empty}</tr>'
        f'<tr><th class="name">Atemschutz</th>{bp_row}{empty}</tr></tbody></table></div>'
    )
    out = [nav_bar(f"/urlaub?jahr={year - 1}", f"/urlaub?jahr={year + 1}", f"/urlaub?jahr={t.year}",
                   f"Urlaubsplan {year}"),
           view_switch(f"/urlaub?monat={year}-{(t.month if year == t.year else 1):02d}", f"/urlaub?jahr={year}", "jahr"),
           table,
           '<p class="klein">Zum Eintragen auf einen Monat klicken. Rote Zahl = Tag mit den wenigsten Anwesenden.</p>']
    # zum heutigen Monat scrollen
    if year == t.year:
        out.append('<script>(function(){var c=document.getElementById("jahr"),h=c&&c.querySelector(".heute");'
                   'if(h)c.scrollLeft=Math.max(0,h.offsetLeft-200);})();</script>')
    return "Urlaubsplan Jahr", "".join(out)


def vacation_page(ctx: Ctx) -> tuple[str, str]:
    j = ctx.query.get("jahr", "")
    if j.isdigit() and len(j) == 4:
        return vacation_year_page(ctx, int(j))
    t = today()
    year, month = t.year, t.month
    m = ctx.query.get("monat", "")
    if len(m) == 7 and m[4] == "-" and m[:4].isdigit() and m[5:].isdigit() and 1 <= int(m[5:]) <= 12:
        year, month = int(m[:4]), int(m[5:])
    first = dt.date(year, month, 1)
    days = load_range(ctx.conn, first, len(month_days(year, month)))
    last = days[-1].date
    employees = [e for e in load_employees(ctx.conn) if e.entry <= last and (not e.exit or e.exit >= first)]
    codes = load_codes(ctx.conn)
    color = {r["code"]: r["color"] for r in codes}
    code_opts = [(r["code"], r["code"]) for r in codes]
    u_counts = dict(ctx.conn.execute(
        "SELECT employee_id, COUNT(*) FROM day_entry WHERE code = 'U' AND date BETWEEN ? AND ? GROUP BY employee_id",
        (f"{year}-01-01", f"{year}-12-31")).fetchall())
    work = [len(d.present) for d in days if is_workday(d.shift)]
    # nur rot markieren, wenn es Unterschiede gibt
    min_present = min(work) if work and min(work) < max(work) else None

    head1 = "".join(
        f'<th class="{"we" if is_weekend(d.date) else ""}">{WOCHENTAGE[d.date.weekday()]}<br><b>{d.date.day}</b></th>'
        for d in days)
    head2 = "".join(f'<th class="{CSS[d.shift]}">{SHORT[d.shift]}</th>' for d in days)
    rows = []
    for e in employees:
        cells = []
        for d in days:
            if not is_active_on(d.date, e.entry, e.exit):
                cells.append('<td class="inaktiv"></td>')
                continue
            code = d.codes.get(e.id, "")
            style = f' style="{color_style(color[code])}"' if code in color else ""
            cls = "we" if is_weekend(d.date) and not code else ""
            if ctx.admin:
                inner = (f'<select name="c_{e.id}_{d.key}" class="zelle" aria-label={attr(e.name + " " + d.key)}>'
                         f'{options(code_opts, code, "")}</select>')
            else:
                inner = f"<span>{esc(code)}</span>"
            cells.append(f'<td class="{cls}"{style}>{inner}</td>')
        tag = '<span class="as" title="Atemschutzträger">AS</span>' if e.breathing_protection else ""
        rows.append(f'<tr><th class="name">{esc(e.name)}{tag}</th>{"".join(cells)}<td class="zahl">{u_counts.get(e.id, 0)}</td></tr>')
    present_row = "".join(
        f'<td class="zahl{" rot" if is_workday(d.shift) and len(d.present) == min_present else ""}">'
        f'{len(d.present) if is_workday(d.shift) else ""}</td>' for d in days)
    bp_row = "".join(f'<td class="zahl">{d.breathing_present if is_workday(d.shift) else ""}</td>' for d in days)
    table = (
        '<div class="tabelle-scroll"><table class="plan"><thead>'
        f'<tr><th class="name">Mitarbeiter</th>{head1}<th title="Urlaubstage {year}">U {year}</th></tr>'
        f'<tr><th class="name leise">Schicht</th>{head2}<th></th></tr></thead><tbody>'
        + "".join(rows) +
        f'<tr class="summe"><th class="name">Anwesende MA</th>{present_row}<td></td></tr>'
        f'<tr><th class="name">Atemschutz</th>{bp_row}<td></td></tr>'
        "</tbody></table></div>"
    )
    py, pm = add_months(year, month, -1)
    ny, nm = add_months(year, month, 1)
    out = [nav_bar(f"/urlaub?monat={py}-{pm:02d}", f"/urlaub?monat={ny}-{nm:02d}", "/urlaub",
                   f"Urlaubsplan {MONATE[month - 1]} {year}"),
           view_switch(f"/urlaub?monat={year}-{month:02d}", f"/urlaub?jahr={year}", "monat")]
    back = f"/urlaub?monat={year}-{month:02d}"
    if ctx.admin:
        out.append(action_form("urlaub", back, table + '<button class="knopf oben">Monat speichern</button>'))
    else:
        out.append(table)
    legend = "".join(
        f'<span class="code" style="{color_style(r["color"])}"><b>{esc(r["code"])}</b> {esc(r["label"])}'
        f'{"" if r["counts_as_absent"] else " (zählt als anwesend)"}</span>' for r in codes)
    if ctx.admin:
        out.append('<p><a class="knopf2" href="/import">Aus Excel übernehmen</a></p>')
    out.append(f'<details class="karte"><summary>Legende</summary><div class="zeile umbruch">{legend}</div></details>')

    periods = load_periods(ctx.conn, first, last)
    items = []
    for p in periods:
        delete = action_form("zeitraum-loeschen", back, hidden("id", p["id"]) +
                             '<button class="link leise">entfernen</button>', "rechts") if ctx.admin else ""
        note = f' <span class="leise">{esc(p["note"])}</span>' if p["note"] else ""
        items.append(f'<li><b>{esc(p["kind"])}</b> {fmt_date(dt.date.fromisoformat(p["start"]))} bis '
                     f'{fmt_date(dt.date.fromisoformat(p["end"]))}{note}{delete}</li>')
    if not items:
        items.append('<li class="leise">Keine in diesem Monat.</li>')
    form = ""
    if ctx.admin:
        form = action_form("zeitraum-neu", back,
                           f'<select name="kind" class="feld">{options([(k, k) for k in ("Ferien", "Revision", "Stillstand")])}</select>'
                           f'<input type="date" name="start" required value="{first}" class="feld">'
                           f'<input type="date" name="end" required value="{first}" class="feld">'
                           '<input name="note" placeholder="Notiz" class="feld">'
                           '<button class="knopf2">Hinzufügen</button>', "zeile umbruch")
    out.append(f'<section class="karte"><h2>Zeiträume (Ferien, Revision, Stillstand)</h2><ul class="liste">{"".join(items)}</ul>{form}</section>')
    return "Urlaubsplan", "".join(out)


# ---------------------------------------------------------------- Mitarbeiter

WARTE_MODES = {"normal": "normal", "wenig": "Weniger Warte (kein Blockfahrer)", "dauer": "Dauerwarte"}


def employee_form(ctx: Ctx, roles: list[sqlite3.Row], e=None) -> str:
    v = (lambda x: "" if x is None else x)
    body = f"""
<div class="raster4">
<label>Nachname<input name="last_name" required class="feld" value={attr(e.last_name if e else "")}></label>
<label>Vorname<input name="first_name" class="feld" value={attr(v(e.first_name) if e else "")}></label>
<label>Personalnummer<input name="personnel_no" class="feld" value={attr(v(e.personnel_no) if e else "")}></label>
<label>Rolle<select name="role_id" class="feld">{options([(r["id"], r["name"]) for r in roles], e.role_id if e else None)}</select></label>
<label>Eintritt<input type="date" name="entry_date" required class="feld" value="{(e.entry if e else today()).isoformat()}"></label>
<label>Austritt (leer = aktiv)<input type="date" name="exit_date" class="feld" value="{e.exit.isoformat() if e and e.exit else ""}"></label>
<label>Reihenfolge<input type="number" name="sort_order" class="feld" value="{e.sort_order if e else 0}"></label>
<label class="haken"><input type="checkbox" name="breathing_protection"{" checked" if e and e.breathing_protection else ""}> Atemschutzträger</label>
<label>Warte<select name="warte" class="feld">{options(list(WARTE_MODES.items()), e.warte if e else "normal")}</select></label>
</div>
<button class="knopf">{"Speichern" if e else "Mitarbeiter anlegen"}</button>"""
    return action_form("mitarbeiter", "/mitarbeiter", (hidden("id", e.id) if e else "") + body)


def employees_page(ctx: Ctx) -> tuple[str, str]:
    employees = load_employees(ctx.conn)
    roles = ctx.conn.execute("SELECT * FROM role ORDER BY sort_order").fetchall()
    t = today()
    active = [e for e in employees if is_active_on(t, e.entry, e.exit) or e.entry > t]
    former = [e for e in employees if e not in active]
    out = [f"<h1>Mitarbeiter ({len(active)})</h1>"]
    if ctx.admin:
        out.append('<p><a class="knopf2 hervor" href="/import">Mitarbeiter und Urlaubsplan aus Excel übernehmen</a></p>')
    out.append('<div class="karte liste-karte">')
    for e in active:
        tags = f'<span class="etikett">{esc(e.role)}</span>'
        if e.breathing_protection:
            tags += '<span class="etikett orange">Atemschutz</span>'
        if e.warte != "normal":
            tags += f'<span class="etikett">{esc(WARTE_MODES.get(e.warte, e.warte))}</span>'
        if e.entry > t:
            tags += f'<span class="klein">ab {fmt_date(e.entry)}</span>'
        if e.exit:
            tags += f'<span class="klein">bis {fmt_date(e.exit)}</span>'
        inner = ""
        if ctx.admin:
            inner = employee_form(ctx, roles, e) + action_form(
                "mitarbeiter-loeschen", "/mitarbeiter",
                hidden("id", e.id) + '<label class="haken klein"><input type="checkbox" name="confirm" required> '
                'endgültig löschen, inklusive aller Einträge</label><button class="link rot">Löschen</button>'
                '<span class="klein leise">Besser: Austrittsdatum setzen, dann bleiben alte Pläne erhalten.</span>',
                "zeile umbruch oben")
        out.append(f'<details class="eintrag"><summary><b>{esc(e.name)}</b>{tags}</summary>{inner}</details>')
    if not active:
        out.append('<p class="leise eintrag">Noch keine Mitarbeiter angelegt.</p>')
    out.append("</div>")
    if ctx.admin:
        out.append(f'<section class="karte"><h2>Neuer Mitarbeiter</h2>{employee_form(ctx, roles)}</section>')
    if former:
        out.append('<section class="karte"><h2>Ehemalige</h2><ul class="liste">' + "".join(
            f'<li>{esc(e.name)} ({esc(e.role)}), bis {fmt_date(e.exit) if e.exit else "?"}</li>' for e in former) +
            "</ul></section>")
    if ctx.admin:
        anchor, pattern = get_rhythm(ctx.conn)
        out.append(
            '<section class="karte"><h2>Rollen</h2>'
            f'<p>{esc(", ".join(r["name"] for r in roles))}</p>'
            + action_form("rolle-neu", "/mitarbeiter",
                          '<input name="name" placeholder="Neue Rolle" class="feld"><button class="knopf2">Hinzufügen</button>', "zeile")
            + '<h2 class="oben">Positionen</h2><p class="klein leise">Wer darf auf welche Position? '
            'Ohne Haken dürfen alle. Rechts: welches Kürzel die Einteilung im Urlaubsplan einträgt.</p>'
            + position_roles_form(ctx, roles)
            + '<h2 class="oben">Schichtrhythmus</h2><p class="klein leise">F = Früh, S = Spät, N = Nacht, '
            'F12/N12 = 12 Stunden, - = frei. Der erste Eintrag gilt für den Starttag.</p>'
            + action_form("rhythmus", "/mitarbeiter",
                          f'<label>Starttag <input type="date" name="anchor" class="feld" value="{anchor}"></label>'
                          f'<textarea name="pattern" rows="2" class="feld breit mono">{esc(" ".join(pattern))}</textarea>'
                          '<button class="knopf2">Rhythmus speichern</button>', "stapel")
            + "</section>")
    return "Mitarbeiter", "".join(out)


def position_roles_form(ctx: Ctx, roles: list[sqlite3.Row]) -> str:
    rows = []
    pos_codes = dict(ctx.conn.execute("SELECT id, day_code FROM position").fetchall())
    code_opts = [(r["code"], f'{r["code"]} {r["label"]}') for r in load_codes(ctx.conn) if not r["counts_as_absent"]]
    for p in load_positions(ctx.conn):
        checks = "".join(
            f'<label class="haken"><input type="checkbox" name="r_{p.id}" value="{r["id"]}"'
            f'{" checked" if r["id"] in p.allowed_roles else ""}> {esc(r["name"])}</label>' for r in roles)
        sel = (f'<label class="haken klein">im Urlaubsplan <select name="code_{p.id}" class="feld">'
               f'{options(code_opts, pos_codes.get(p.id) or "A")}</select></label>')
        rows.append(f'<div class="zeile umbruch"><b class="breite-pos">{esc(p.name)}</b>{checks}{sel}</div>')
    return action_form("positionen", "/mitarbeiter", "".join(rows) + '<button class="knopf2 oben">Positionen speichern</button>', "stapel")


# ---------------------------------------------------------------- Aufgaben

def tasks_page(ctx: Ctx) -> tuple[str, str]:
    t = today()
    j = ctx.query.get("jahr", "")
    year = int(j) if j.isdigit() and len(j) == 4 else t.year
    ys, ye = dt.date(year, 1, 1), dt.date(year, 12, 31)
    types = ctx.conn.execute("SELECT * FROM task_type ORDER BY name").fetchall()
    employees = [e for e in load_employees(ctx.conn) if e.entry <= ye and (not e.exit or e.exit >= ys)]
    completions = ctx.conn.execute(
        "SELECT c.*, t.name AS task FROM task_completion c JOIN task_type t ON t.id = c.task_type_id "
        "WHERE c.date BETWEEN ? AND ? ORDER BY c.date DESC, c.id DESC", (ys.isoformat(), ye.isoformat())).fetchall()
    count: dict[tuple[int, int], int] = {}
    for c in completions:
        count[(c["employee_id"], c["task_type_id"])] = count.get((c["employee_id"], c["task_type_id"]), 0) + 1
    names = {e.id: e.name for e in load_employees(ctx.conn)}
    back = f"/aufgaben?jahr={year}"
    out = [f'<div class="leiste"><a class="knopf2" href="/aufgaben?jahr={year - 1}">‹</a>'
           f'<a class="knopf2" href="/aufgaben?jahr={year + 1}">›</a><h1>Aufgaben und Pflichten {year}</h1></div>']

    quota_types = [tt for tt in types if tt["yearly_quota"]]
    if quota_types:
        head = "".join(f"<th>{esc(tt['name'])}</th>" for tt in quota_types)
        rows = []
        for e in employees:
            cells = []
            for tt in quota_types:
                if tt["only_breathing_protection"] and not e.breathing_protection:
                    cells.append('<td class="leise">entfällt</td>')
                    continue
                soll = prorated_quota(tt["yearly_quota"], year, e.entry, e.exit)
                ist = count.get((e.id, tt["id"]), 0)
                ok = ist >= soll
                pct = min(100, ist * 100 // soll) if soll else 100
                cells.append(f'<td><span class="{"gruen" if ok else "rot"}">{ist} von {soll}</span>'
                             f'<div class="balken"><div class="{"voll" if ok else ""}" style="width:{pct}%"></div></div></td>')
            rows.append(f"<tr><td>{esc(e.name)}</td>{''.join(cells)}</tr>")
        out.append(f'<div class="tabelle-scroll"><table class="liste-tabelle"><thead><tr><th>Mitarbeiter</th>{head}</tr></thead>'
                   f'<tbody>{"".join(rows)}</tbody></table></div>')

    if ctx.admin and types:
        checks = "".join(f'<label class="haken"><input type="checkbox" name="employee_ids" value="{e.id}"> {esc(e.name)}</label>'
                         for e in employees)
        out.append('<section class="karte"><h2>Erledigung eintragen</h2>' + action_form(
            "erledigt", back,
            f'<div class="zeile umbruch"><select name="task_type_id" class="feld">{options([(tt["id"], tt["name"]) for tt in types])}</select>'
            f'<input type="date" name="date" required value="{t}" class="feld"><input name="note" placeholder="Notiz" class="feld"></div>'
            f'<div class="zeile umbruch oben">{checks}</div><button class="knopf oben">Eintragen</button>') + "</section>")

    items = []
    for c in completions:
        delete = action_form("erledigt-loeschen", back, hidden("id", c["id"]) +
                             '<button class="link leise">entfernen</button>', "rechts") if ctx.admin else ""
        note = f' <span class="leise">{esc(c["note"])}</span>' if c["note"] else ""
        items.append(f'<li><span class="datum">{fmt_date(dt.date.fromisoformat(c["date"]))}</span> {esc(c["task"])} · '
                     f'{esc(names.get(c["employee_id"], "?"))}{note}{delete}</li>')
    if not items:
        items.append('<li class="leise">Noch nichts eingetragen.</li>')
    out.append(f'<section class="karte"><h2>Erledigt {year}</h2><ul class="liste">{"".join(items)}</ul></section>')

    if ctx.admin:
        parts = []
        for tt in types:
            info = f'{esc(tt["name"])}{": " + str(tt["yearly_quota"]) + " pro Jahr" if tt["yearly_quota"] else ""}' \
                   f'{" (nur Atemschutz)" if tt["only_breathing_protection"] else ""}'
            parts.append(f"<details><summary>{info}</summary>{task_type_form(tt)}" + action_form(
                "aufgabenart-loeschen", back, hidden("id", tt["id"]) +
                '<button class="link rot klein">Aufgabenart löschen</button>') + "</details>")
        out.append('<section class="karte"><h2>Aufgabenarten</h2>' + "".join(parts) +
                   f'<h3 class="oben">Neue Aufgabenart</h3>{task_type_form(None)}</section>')
    return "Aufgaben", "".join(out)


def task_type_form(tt) -> str:
    body = (
        (hidden("id", tt["id"]) if tt else "")
        + f'<input name="name" required placeholder="Name, z. B. Prüfung Pumpe" class="feld" value={attr(tt["name"] if tt else "")}>'
        + f'<input name="description" placeholder="Beschreibung" class="feld" value={attr((tt["description"] or "") if tt else "")}>'
        + f'<input type="number" min="0" name="yearly_quota" placeholder="Pflicht pro Jahr" class="feld schmal" '
          f'value={attr(tt["yearly_quota"] if tt and tt["yearly_quota"] is not None else "")}>'
        + f'<label class="haken"><input type="checkbox" name="only_breathing_protection"'
          f'{" checked" if tt and tt["only_breathing_protection"] else ""}> nur Atemschutzträger</label>'
        + f'<button class="knopf2">{"Speichern" if tt else "Anlegen"}</button>'
    )
    return action_form("aufgabenart", "/aufgaben", body, "zeile umbruch oben")


def import_route(ctx: Ctx) -> tuple[str, str]:
    from .import_page import page
    if not ctx.admin:
        return "Import", '<p class="fehler">Nur Schichtführer dürfen importieren.</p>'
    return "Import", page(ctx.conn, ctx.query.get("jahre", ""))


def print_route(ctx: Ctx) -> str:
    from .print_page import render
    anchor, pattern = get_rhythm(ctx.conn)
    fallback = next_week_start(week_start(today(), anchor, pattern), anchor, pattern)
    start = week_start(parse_day_or(ctx.query.get("woche"), fallback), anchor, pattern)
    return render(ctx.conn, start, ctx.admin, ctx.query.get("fehler", ""))


# Seiten ohne den normalen Rahmen (z. B. zum Drucken)
RAW_ROUTES = {
    "/einteilung/druck": print_route,
}

ROUTES = {
    "/import": import_route,
    "/": overview,
    "/einteilung": assignment_page,
    "/urlaub": vacation_page,
    "/mitarbeiter": employees_page,
    "/aufgaben": tasks_page,
}
