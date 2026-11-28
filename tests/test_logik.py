import datetime as dt
import unittest

from schichtplaner.dates import iso_week, month_days, parse_day, start_of_week
from schichtplaner.quota import is_active_on, prorated_quota
from schichtplaner.rhythm import (DEFAULT_PATTERN, next_week_start, parse_pattern, prev_week_start, shift_on,
                                  week_name, week_start)

D = parse_day


class Rhythmus(unittest.TestCase):
    def test_laenge(self):
        self.assertEqual(len(DEFAULT_PATTERN), 28)

    def test_abgleich_mit_einteilung_november_2026(self):
        # aus "Einteilung Schicht.xlsx"
        erwartet = {
            "2026-11-06": "F", "2026-11-08": "F12", "2026-11-09": "S", "2026-11-11": "N",
            "2026-11-16": "F", "2026-11-20": "N", "2026-11-22": "N12", "2026-11-25": "F",
            "2026-11-28": "S", "2026-11-29": "-", "2026-11-30": "N", "2026-12-01": "N",
        }
        for tag, schicht in erwartet.items():
            self.assertEqual(shift_on(D(tag)), schicht, tag)

    def test_vor_dem_ankertag(self):
        self.assertEqual(shift_on(D("2026-01-01")), "-")
        self.assertEqual(shift_on(D("2025-12-05")), "F")

    def test_rhythmus_text(self):
        self.assertEqual(parse_pattern("F, S  N -"), ["F", "S", "N", "-"])
        with self.assertRaises(ValueError):
            parse_pattern("F X")


class Schichtwochen(unittest.TestCase):
    def test_wie_in_der_einteilung(self):
        d = dt.date
        # Früh Fr-Do, Nacht Mo-So, Spät Mi-Di (aus "Einteilung Schicht", November 2026)
        self.assertEqual(week_start(d(2026, 11, 10)), d(2026, 11, 6))
        self.assertEqual(week_name(d(2026, 11, 6)), "Frühschichtwoche")
        self.assertEqual(week_start(d(2026, 11, 22)), d(2026, 11, 16))
        self.assertEqual(week_name(d(2026, 11, 16)), "Nachtschichtwoche")
        self.assertEqual(week_start(d(2026, 12, 1)), d(2026, 11, 25))
        self.assertEqual(week_name(d(2026, 11, 25)), "Spätschichtwoche")

    def test_freie_tage_gehoeren_zur_naechsten_woche(self):
        d = dt.date
        self.assertEqual(week_start(d(2026, 11, 13)), d(2026, 11, 16))
        self.assertEqual(week_start(d(2026, 12, 3)), d(2026, 12, 4))

    def test_blaettern(self):
        d = dt.date
        self.assertEqual(next_week_start(d(2026, 11, 25)), d(2026, 12, 4))
        self.assertEqual(prev_week_start(d(2026, 12, 4)), d(2026, 11, 25))
        self.assertEqual(prev_week_start(d(2026, 11, 6)), d(2026, 10, 28))


class Datum(unittest.TestCase):
    def test_wochenstart_montag(self):
        self.assertEqual(start_of_week(D("2026-11-29")), D("2026-11-23"))
        self.assertEqual(start_of_week(D("2026-11-30")), D("2026-11-30"))

    def test_ungueltig(self):
        with self.assertRaises(ValueError):
            D("2026-02-30")

    def test_kw_und_monat(self):
        self.assertEqual(iso_week(D("2026-11-30")), 49)
        self.assertEqual(len(month_days(2026, 2)), 28)
        self.assertEqual(len(month_days(2026, 12)), 31)


class Pflicht(unittest.TestCase):
    def test_anteilig(self):
        self.assertEqual(prorated_quota(6, 2026, D("2020-01-01"), None), 6)
        self.assertEqual(prorated_quota(6, 2026, D("2026-07-01"), None), 3)
        self.assertEqual(prorated_quota(6, 2026, D("2020-01-01"), D("2026-03-31")), 1)
        self.assertEqual(prorated_quota(6, 2026, D("2027-01-01"), None), 0)

    def test_aktiv_inklusive_grenzen(self):
        e, x = D("2026-03-01"), D("2026-03-31")
        self.assertTrue(is_active_on(D("2026-03-01"), e, x))
        self.assertTrue(is_active_on(D("2026-03-31"), e, x))
        self.assertFalse(is_active_on(D("2026-04-01"), e, x))
        self.assertFalse(is_active_on(D("2026-02-28"), e, x))
