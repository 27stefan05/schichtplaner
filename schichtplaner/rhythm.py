"""Schichtrhythmus der Schicht Gelb."""
from __future__ import annotations

import datetime as dt

LABEL = {
    "F": "Früh",
    "S": "Spät",
    "N": "Nacht",
    "F12": "Früh 12h",
    "N12": "Nacht 12h",
    "-": "Frei",
}
CSS = {"F": "s-f", "S": "s-s", "N": "s-n", "F12": "s-f12", "N12": "s-n12", "-": "s-frei"}
SHORT = {"F": "F", "S": "S", "N": "N", "F12": "F12", "N12": "N12", "-": ""}

# 28-Tage-Rhythmus aus "Urlaubsplan Gelb" 2026, Zeile 3
# (FS = Früh, SS = Spät, NS = Nacht, FSS = Früh 12h, NSS = Nacht 12h). Tag 0 = 02.01.2026.
DEFAULT_PATTERN = [
    "F", "F", "F12", "S", "S", "N", "N", "-", "-", "-",
    "F", "F", "S", "S", "N", "N", "N12", "-", "-",
    "F", "F", "S", "S", "-", "N", "N", "-", "-",
]
DEFAULT_ANCHOR = dt.date(2026, 1, 2)


def shift_on(day: dt.date, anchor: dt.date = DEFAULT_ANCHOR, pattern: list[str] = DEFAULT_PATTERN) -> str:
    return pattern[(day - anchor).days % len(pattern)]


def is_workday(kind: str) -> bool:
    return kind != "-"


def parse_pattern(text: str) -> list[str]:
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValueError("Rhythmus ist leer")
    for p in parts:
        if p not in LABEL:
            raise ValueError(f"Unbekannte Schicht: {p}")
    return parts


# ---------------------------------------------------------------- Schichtwochen
# Eingeteilt wird nicht nach Kalenderwochen, sondern nach Schichtwochen: sieben Tage ab dem
# ersten Schichttag nach mindestens zwei freien Tagen. Bei Gelb ergibt das
# Frühschichtwoche Fr–Do (beginnt mit dem 3-Tage-Frühwochenende), Nachtschichtwoche Mo–So
# (endet mit den 3 Nächten) und Spätschichtwoche Mi–Di (mit Fr/Sa Spät).

WEEK_NAME = {"F": "Frühschichtwoche", "S": "Spätschichtwoche", "N": "Nachtschichtwoche"}


def week_offsets(pattern: list[str]) -> list[int]:
    """Startpositionen der Schichtwochen im Rhythmus (leer, wenn keine erkennbar)."""
    n = len(pattern)
    return [i for i in range(n)
            if pattern[i] != "-" and pattern[i - 1] == "-" and pattern[i - 2] == "-"]


def _starts_around(day: dt.date, anchor: dt.date, pattern: list[str]) -> list[dt.date]:
    n = len(pattern)
    base = day - dt.timedelta(days=(day - anchor).days % n)  # Tag 0 des aktuellen Durchlaufs
    offs = week_offsets(pattern)
    return [base + dt.timedelta(days=k * n + o) for k in (-1, 0, 1, 2) for o in offs]


def week_start(day: dt.date, anchor: dt.date = DEFAULT_ANCHOR, pattern: list[str] = DEFAULT_PATTERN) -> dt.date:
    """Beginn der Schichtwoche, in der der Tag liegt; in freien Tagen dazwischen die folgende Woche.
    Ohne erkennbare Schichtwochen: Montag der Kalenderwoche."""
    starts = _starts_around(day, anchor, pattern)
    if not starts:
        return day - dt.timedelta(days=day.weekday())
    for s in starts:
        if s <= day < s + dt.timedelta(days=7):
            return s
    return min(s for s in starts if s > day)


def next_week_start(start: dt.date, anchor: dt.date = DEFAULT_ANCHOR, pattern: list[str] = DEFAULT_PATTERN) -> dt.date:
    starts = _starts_around(start, anchor, pattern)
    return min((s for s in starts if s > start), default=start + dt.timedelta(days=7))


def prev_week_start(start: dt.date, anchor: dt.date = DEFAULT_ANCHOR, pattern: list[str] = DEFAULT_PATTERN) -> dt.date:
    starts = _starts_around(start, anchor, pattern)
    return max((s for s in starts if s < start), default=start - dt.timedelta(days=7))


def week_name(start: dt.date, anchor: dt.date = DEFAULT_ANCHOR, pattern: list[str] = DEFAULT_PATTERN) -> str:
    """Benannt nach der Schicht am Samstag der Woche (Früh, Spät oder Nacht)."""
    for i in range(7):
        d = start + dt.timedelta(days=i)
        if d.weekday() == 5:
            kind = shift_on(d, anchor, pattern).replace("12", "")
            return WEEK_NAME.get(kind, "Schichtwoche")
    return "Schichtwoche"
