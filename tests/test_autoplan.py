import unittest
from collections import Counter

from schichtplaner.autoplan import Person, Pos, plan_day

KW, EL, MS = 1, 2, 3
POS = [
    Pos(1, "Warte 1", False, {KW}), Pos(2, "Warte 2", False, {KW}), Pos(3, "Innenläufer", False, {KW}),
    Pos(4, "REA-Läufer", False, {KW}), Pos(5, "SE", True, {EL}), Pos(6, "6. Mann", False, {KW}),
    Pos(7, "Zusatz", True, set()),
]
TEAM = [Person(1, "A", KW), Person(2, "B", KW), Person(3, "C", KW), Person(4, "D", KW), Person(5, "E", KW),
        Person(6, "Elek1", EL), Person(7, "Elek2", EL), Person(8, "Meister", MS)]


def as_dict(rows):
    d = {}
    for pid, eid in rows:
        d.setdefault(pid, []).append(eid)
    return d


class AutoPlan(unittest.TestCase):
    def test_paar_tauscht_jeden_tag(self):
        day1 = as_dict(plan_day(POS, TEAM, None, Counter()))
        day2 = as_dict(plan_day(POS, TEAM, day1, Counter()))
        self.assertEqual(day2[1], day1[3])
        self.assertEqual(day2[3], day1[1])
        # andere Positionen bleiben im Block gleich
        self.assertEqual(day2[4], day1[4])

    def test_alle_positionen_besetzt_meister_nie(self):
        d = as_dict(plan_day(POS, TEAM, None, Counter()))
        for pid in (1, 2, 3, 4, 6):
            self.assertEqual(len(d[pid]), 1)
        self.assertEqual(sorted(d[5]), [6, 7])
        self.assertNotIn(7, d)  # Zusatz bleibt frei
        self.assertNotIn(8, [e for es in d.values() for e in es])

    def test_niemand_doppelt(self):
        rows = plan_day(POS, TEAM, None, Counter())
        ids = [e for _, e in rows]
        self.assertEqual(len(ids), len(set(ids)))

    def test_faire_verteilung_nach_verlauf(self):
        # A und B waren oft in Warte/Innen, also sollen jetzt andere dran sein
        hist = Counter({(1, 1): 10, (1, 3): 10, (2, 1): 10, (2, 3): 10})
        d = as_dict(plan_day(POS, TEAM, None, hist))
        self.assertNotIn(d[1][0], (1, 2))
        self.assertNotIn(d[3][0], (1, 2))

    def test_partner_fehlt_neues_paar(self):
        prev = {1: [1], 3: [2], 4: [3]}
        present = [p for p in TEAM if p.id != 2]
        d = as_dict(plan_day(POS, present, prev, Counter()))
        # A war Warte, bleibt im Paar und wechselt auf Innenläufer
        self.assertEqual(d[3], [1])
        self.assertNotIn(2, [e for es in d.values() for e in es])

    def test_wenig_leute(self):
        present = [Person(1, "A", KW), Person(6, "Elek1", EL)]
        d = as_dict(plan_day(POS, present, None, Counter()))
        self.assertEqual(sum(len(v) for v in d.values()), 2)


class WarteEinstellung(unittest.TestCase):
    def team(self, **modes):
        return [Person(p.id, p.name, p.role_id, modes.get(p.name, "normal")) for p in TEAM]

    def test_dauerwarte_immer_in_der_warte(self):
        team = self.team(C="dauer")
        prev = None
        for _ in range(4):
            d = as_dict(plan_day(POS, team, prev, Counter()))
            self.assertEqual(d[1], [3])
            self.assertNotIn(3, [e for pid, es in d.items() if pid != 1 for e in es])
            self.assertEqual(len(d[3]), 1)
            prev = d

    def test_zwei_dauerwarten(self):
        d = as_dict(plan_day(POS, self.team(C="dauer", D="dauer"), None, Counter()))
        self.assertEqual(sorted(d[1] + d[2]), [3, 4])

    def test_wenig_warte_nicht_im_paar(self):
        team = self.team(A="wenig")
        prev = None
        for _ in range(6):
            d = as_dict(plan_day(POS, team, prev, Counter()))
            self.assertNotIn(1, d[1] + d[2])
            prev = d

    def test_wenig_warte_wenn_sonst_keiner(self):
        team = [p for p in self.team(A="wenig") if p.name in ("A", "B")]
        d = as_dict(plan_day(POS, team, None, Counter()))
        self.assertEqual(sorted(d[1] + d[3]), [1, 2])
