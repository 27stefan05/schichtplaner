"""Pflichtanzahlen und Zugehörigkeit."""
from __future__ import annotations

import datetime as dt


def is_active_on(day: dt.date, entry: dt.date, exit_: dt.date | None) -> bool:
    return entry <= day and (exit_ is None or day <= exit_)


def prorated_quota(yearly: int, year: int, entry: dt.date, exit_: dt.date | None) -> int:
    """Pflichtanzahl anteilig für Ein- oder Austritt im Jahr, kaufmännisch gerundet."""
    start_y, end_y = dt.date(year, 1, 1), dt.date(year, 12, 31)
    start = max(entry, start_y)
    end = min(exit_, end_y) if exit_ else end_y
    if end < start:
        return 0
    days_year = (end_y - start_y).days + 1
    active = (end - start).days + 1
    if active >= days_year:
        return yearly
    # int(x + 0.5) statt round(): round() rundet 2.5 auf 2 ab
    return int(yearly * active / days_year + 0.5)
