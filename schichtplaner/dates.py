"""Datumshilfen. Tage werden als datetime.date bzw. ISO-Text 'YYYY-MM-DD' behandelt."""
from __future__ import annotations

import datetime as dt

WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni",
          "Juli", "August", "September", "Oktober", "November", "Dezember"]


def parse_day(value: str) -> dt.date:
    """'2026-11-28' -> date. Wirft ValueError bei ungültiger Eingabe."""
    return dt.date.fromisoformat(value.strip())


def parse_day_or(value: str | None, fallback: dt.date) -> dt.date:
    if not value:
        return fallback
    try:
        return parse_day(value)
    except ValueError:
        return fallback


def today() -> dt.date:
    # Der Rechner läuft in deutscher Zeit, daher reicht das lokale Datum.
    return dt.date.today()


def start_of_week(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def days_from(start: dt.date, count: int) -> list[dt.date]:
    return [start + dt.timedelta(days=i) for i in range(count)]


def month_days(year: int, month: int) -> list[dt.date]:
    first = dt.date(year, month, 1)
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    return days_from(first, (nxt - first).days)


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def fmt_day(d: dt.date) -> str:
    return f"{WOCHENTAGE[d.weekday()]} {d.day:02d}.{d.month:02d}."


def fmt_date(d: dt.date) -> str:
    return f"{d.day:02d}.{d.month:02d}.{d.year}"


def is_weekend(d: dt.date) -> bool:
    return d.weekday() >= 5


def iso_week(d: dt.date) -> int:
    return d.isocalendar()[1]
