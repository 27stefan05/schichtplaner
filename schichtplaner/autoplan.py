"""Automatische Einteilung.

Regeln (nach Stefans Vorgaben und der bisherigen Excel-Einteilung):
1. Warte 1 und Innenläufer bilden ein Paar, das innerhalb eines Schichtblocks jeden Tag
   tauscht (A Warte / B Innenläufer, am nächsten Tag umgekehrt). Fehlt einer, wird ein
   neues Paar gesucht.
2. Andere Positionen bleiben innerhalb eines Blocks bei derselben Person, solange sie da ist.
3. Sonst wird fair verteilt: Wer die Position in letzter Zeit am seltensten hatte, kommt dran.
   Bei Gleichstand zählt, wer insgesamt am wenigsten eingeteilt war.
4. Positionen, auf die mehrere Personen dürfen (z. B. SE), bekommen alle passenden Anwesenden,
   außer "Zusatz", das bleibt frei für Hand-Einträge.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

WARTE = "Warte 1"
INNEN = "Innenläufer"
# Reihenfolge, in der Einzelpositionen besetzt werden; nicht genannte kommen danach
ORDER = [WARTE, INNEN, "REA-Läufer", "SE", "Warte 2", "6. Mann"]
LEFT_EMPTY = {"Zusatz"}


@dataclass
class Pos:
    id: int
    name: str
    multiple: bool
    allowed_roles: set[int]

    def ok(self, role_id: int) -> bool:
        return not self.allowed_roles or role_id in self.allowed_roles


@dataclass
class Person:
    id: int
    name: str
    role_id: int


def plan_day(
    positions: list[Pos],
    present: list[Person],
    previous: dict[int, list[int]] | None,
    history: Counter,
) -> list[tuple[int, int]]:
    """Liefert [(position_id, employee_id)] für einen Tag.

    previous: Einteilung des vorherigen Schichttags im selben Block (oder None)
    history: Counter[(employee_id, position_id)] über die letzten Wochen
    """
    by_name = {p.name: p for p in positions}
    present_ids = {p.id for p in present}
    total = Counter()
    for (eid, _), n in history.items():
        total[eid] += n
    free = {p.id: p for p in present}
    result: list[tuple[int, int]] = []

    def take(pos: Pos, person: Person):
        result.append((pos.id, person.id))
        free.pop(person.id, None)

    def fairest(pos: Pos, extra: Counter | None = None) -> Person | None:
        cands = [p for p in free.values() if pos.ok(p.role_id)]
        if not cands:
            return None
        return min(cands, key=lambda p: (history[(p.id, pos.id)] + (extra or Counter())[p.id], total[p.id], p.name))

    # 1. Warte-Paar
    w, i = by_name.get(WARTE), by_name.get(INNEN)
    if w and i:
        prev_w = (previous or {}).get(w.id, [])
        prev_i = (previous or {}).get(i.id, [])
        if prev_w and prev_i and prev_w[0] in free and prev_i[0] in free \
                and w.ok(free[prev_i[0]].role_id) and i.ok(free[prev_w[0]].role_id):
            a, b = free[prev_i[0]], free[prev_w[0]]  # tauschen
            take(w, a)
            take(i, b)
        else:
            # Wer im Block schon auf einer der beiden war, bleibt möglichst im Paar
            keep = next((free[e] for e in prev_w + prev_i if e in free), None)
            both = Counter()
            for p in free.values():
                both[p.id] = history[(p.id, w.id)] + history[(p.id, i.id)]
            first = keep
            if first is None:
                cands = [p for p in free.values() if w.ok(p.role_id) and i.ok(p.role_id)]
                first = min(cands, key=lambda p: (both[p.id], total[p.id], p.name)) if cands else None
            if first:
                # wer zuletzt Innenläufer war (oder seltener Warte hatte), geht in die Warte
                to_warte = (first.id in prev_i) or (first.id not in prev_w and
                                                    history[(first.id, w.id)] <= history[(first.id, i.id)])
                if to_warte:
                    take(w, first)
                    partner = fairest(i, both)
                    if partner:
                        take(i, partner)
                else:
                    take(i, first)
                    partner = fairest(w, both)
                    if partner:
                        take(w, partner)
            else:
                for pos in (w, i):
                    p = fairest(pos)
                    if p:
                        take(pos, p)

    # 2./3. übrige Positionen
    done = {WARTE, INNEN}
    rest = sorted((p for p in positions if p.name not in done and p.name not in LEFT_EMPTY),
                  key=lambda p: ORDER.index(p.name) if p.name in ORDER else len(ORDER))
    for pos in rest:
        if pos.multiple:
            for person in sorted(free.values(), key=lambda p: p.name):
                if pos.ok(person.role_id) and pos.allowed_roles:
                    take(pos, person)
            continue
        prev = [e for e in (previous or {}).get(pos.id, []) if e in free and e in present_ids]
        if prev and pos.ok(free[prev[0]].role_id):
            take(pos, free[prev[0]])
            continue
        p = fairest(pos)
        if p:
            take(pos, p)
    return result
