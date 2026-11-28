"""Kleine HTML-Hilfen. Alle Texte aus der Datenbank laufen durch esc()."""
from __future__ import annotations

from html import escape
from urllib.parse import quote

NAV = [
    ("/", "Übersicht"),
    ("/einteilung", "Einteilung"),
    ("/urlaub", "Urlaub"),
    ("/aufgaben", "Aufgaben"),
    ("/mitarbeiter", "Mitarbeiter"),
]


def esc(value: object) -> str:
    return escape("" if value is None else str(value), quote=True)


def attr(value: object) -> str:
    return f'"{esc(value)}"'


def url_q(value: str) -> str:
    return quote(value, safe="")


def color_style(bg: str) -> str:
    """Hintergrund plus gut lesbare Schriftfarbe (weiß auf dunklen Farben)."""
    h = bg.lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return f"background:{esc(bg)}"
    light = (0.299 * r + 0.587 * g + 0.114 * b) > 150
    return f"background:{esc(bg)};color:{'#0f172a' if light else '#fff'}"


def options(items: list[tuple[object, str]], selected: object = None, empty: str | None = None) -> str:
    out = [f'<option value="">{esc(empty)}</option>'] if empty is not None else []
    for value, label in items:
        sel = " selected" if str(value) == str(selected) else ""
        out.append(f"<option value={attr(value)}{sel}>{esc(label)}</option>")
    return "".join(out)


def hidden(name: str, value: object) -> str:
    return f'<input type="hidden" name={attr(name)} value={attr(value)}>'


def action_form(action: str, back: str, body: str, cls: str = "") -> str:
    """Formular, das an /aktion/<name> geht und danach zur Seite 'back' zurückkehrt."""
    return (
        f'<form method="post" action="/aktion/{action}" class={attr(cls)}>'
        f'{hidden("zurueck", back)}{body}</form>'
    )


def layout(title: str, body: str, access: str | None, current: str = "/", notice: str = "", error: str = "") -> str:
    nav = "".join(
        f'<a href="{href}" class="{"aktiv" if href == current else ""}">{esc(label)}</a>' for href, label in NAV
    )
    msgs = ""
    if notice:
        msgs += f'<p class="hinweis">{esc(notice)}</p>'
    if error:
        msgs += f'<p class="fehler">{esc(error)}</p>'
    header = ""
    bottom = ""
    if access:
        role = "Schichtführer" if access == "admin" else "Lesen"
        header = f"""
<header class="kopf"><div class="breite kopf-innen">
  <a href="/" class="marke">Schicht Gelb</a>
  <nav class="nav-oben">{nav}</nav>
  <form method="post" action="/abmelden" class="abmelden"><span class="rolle">{role}</span>
  <button class="link">Abmelden</button></form>
</div></header>"""
        bottom = f'<nav class="nav-unten">{nav}</nav>'
    return f"""<!doctype html>
<html lang="de"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#eab308">
<title>{esc(title)} · Schicht Gelb</title>
<link rel="stylesheet" href="/static/style.css">
<link rel="icon" href="/static/icon.svg" type="image/svg+xml">
<link rel="manifest" href="/static/manifest.webmanifest">
</head><body>
{header}
<main class="breite">{msgs}{body}</main>
{bottom}
</body></html>"""
