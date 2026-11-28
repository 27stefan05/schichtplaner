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
