"""Startet die App auf einem freien Port und prüft die wichtigsten Abläufe über HTTP."""
import http.cookiejar
import re
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from schichtplaner import config, db
from schichtplaner.server import make_server


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        data = Path(cls.tmp.name)
        cfg = config.load(data)
        cfg.port = 0
        db.init(cfg.db_path, examples=True)
        cls.server = make_server(cfg)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.db_path = cfg.db_path
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def client(self, password=None):
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        if password:
            self.post(opener, "/login", {"password": password})
        return opener

    def get(self, opener, path):
        with opener.open(self.base + path) as r:
            return r.geturl(), r.read().decode()

    def post(self, opener, path, data, headers=None):
        body = urllib.parse.urlencode(data, doseq=True).encode()
        req = urllib.request.Request(self.base + path, data=body, headers=headers or {})
        with opener.open(req) as r:
            return r.geturl(), r.read().decode()

    def query(self, sql, *args):
        conn = db.connect(self.db_path)
        try:
            return [tuple(r) for r in conn.execute(sql, args).fetchall()]
        finally:
            conn.close()

    def test_ausdruck_wie_excel(self):
        c = self.client("gelb")
        self.post(c, "/aktion/einteilung", {"zurueck": "/einteilung", "date": "2026-11-26",
                                             "p_1": "2", "p_2": "4", "p_3": "1"})
        _, html = self.get(c, "/einteilung/druck?woche=2026-11-27")
        self.assertIn("Personaleinsatz Schicht Gelb", html)
        self.assertIn("25.11.", html)
        self.assertIn("01.12.26", html)
        self.assertIn("Do 26.11.", html)
        self.assertIn(">Intern<", html)
        self.assertIn("Warte<br>1.", html)
        self.assertEqual(html.count("<b>Beispiel"), 1)  # genau eine fette Warte an dem Tag
        # Stillstand-Warte von Hand festlegen
        self.post(c, "/aktion/einteilung", {"zurueck": "/einteilung", "date": "2026-11-26",
                                             "p_1": "2", "p_2": "4", "p_3": "1", "stillstand": "4"})
        self.assertEqual(self.query("SELECT employee_id FROM standstill WHERE date='2026-11-26'"), [(4,)])
        _, html = self.get(c, "/einteilung/druck?woche=2026-11-25")
        self.assertIn("<b>Beispiel 4</b>", html)
        _, html = self.get(c, "/einteilung?woche=2026-11-25")
        self.assertIn('name="stillstand"', html)
        self.assertIn('href="/einteilung/druck?woche=2026-11-25"', html)

    def test_logo_hochladen(self):
        c = self.client("gelb")
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 20
        boundary = "grenze"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"datei\"; filename=\"l.png\"\r\n"
                "Content-Type: image/png\r\n\r\n").encode() + png + f"\r\n--{boundary}--\r\n".encode()
        req = urllib.request.Request(self.base + "/logo/hochladen?zurueck=%2Feinteilung%2Fdruck",
                                     data=body, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with c.open(req) as r:
            self.assertIn("/einteilung/druck", r.geturl())
        _, html = self.get(c, "/einteilung/druck")
        self.assertIn('src="data:image/png;base64,', html)
        self.post(c, "/aktion/logo-loeschen", {"zurueck": "/einteilung/druck"})
        _, html = self.get(c, "/einteilung/druck")
        self.assertNotIn("data:image/png", html)
        # kein Bild: Fehlermeldung
        body = body.replace(png, b"kein bild")
        req = urllib.request.Request(self.base + "/logo/hochladen", data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with c.open(req) as r:
            self.assertIn("fehler=", r.geturl())

    def test_warte_einstellung_im_profil(self):
        c = self.client("gelb")
        self.post(c, "/aktion/mitarbeiter", {"zurueck": "/mitarbeiter", "last_name": "Neu", "role_id": "1",
                                              "entry_date": "2026-01-01", "warte": "dauer"})
        self.assertEqual(self.query("SELECT warte FROM employee WHERE last_name='Neu'"), [("dauer",)])
        _, html = self.get(c, "/mitarbeiter")
        self.assertIn("Dauerwarte", html)

    def test_ohne_anmeldung_zum_login(self):
        url, _ = self.get(self.client(), "/urlaub")
        self.assertTrue(url.endswith("/login"))

    def test_falsches_passwort(self):
        url, html = self.post(self.client(), "/login", {"password": "falsch"})
        self.assertIn("fehler=1", url)
        self.assertIn("Passwort stimmt nicht", html)

    def test_alle_seiten_laden(self):
        c = self.client("gelb")
        for path in ["/", "/einteilung", "/einteilung?woche=2026-11-30", "/urlaub?monat=2026-12",
                     "/mitarbeiter", "/aufgaben?jahr=2026", "/static/style.css"]:
            url, html = self.get(c, path)
            self.assertNotIn("schiefgelaufen", html, path)

    def test_mitarbeiter_anlegen_und_html_escaping(self):
        c = self.client("gelb")
        _, html = self.post(c, "/aktion/mitarbeiter", {
            "zurueck": "/mitarbeiter", "last_name": "<script>x</script>", "role_id": "1",
            "entry_date": "2026-07-01", "sort_order": "0"})
        self.assertIn("&lt;script&gt;x&lt;/script&gt;", html)
        self.assertNotIn("<script>x</script>", html)

    def test_urlaub_und_einteilung(self):
        c = self.client("gelb")
        self.post(c, "/aktion/urlaub", {"zurueck": "/urlaub?monat=2026-12",
                                         "c_1_2026-12-01": "U", "c_2_2026-12-01": "", "c_3_2026-12-01": "K"})
        self.assertEqual(self.query("SELECT code FROM day_entry WHERE employee_id=1 AND date='2026-12-01'")[0][0], "U")
        # Urlaubs-Beispiel 1 darf am 01.12. nicht mehr zur Auswahl stehen
        _, html = self.get(c, "/einteilung?woche=2026-11-30")
        self.assertIn("Spätschichtwoche (Mi 25.11. bis Di 01.12.)", html)
        day = html[html.index("<h2>Di 01.12.</h2>"):]
        self.assertNotIn(">Beispiel 1<", day)
        self.assertIn(">Beispiel 2<", day)
        # SE nur für Elektriker (Beispiel 6 und 7)
        se = re.search(r'name="p_5"[^>]*>(.*?)</select>', day, re.S).group(1)
        self.assertEqual(sorted(re.findall(r">(Beispiel \d)<", se)), ["Beispiel 6", "Beispiel 7"])
        self.post(c, "/aktion/einteilung", {"zurueck": "/einteilung", "date": "2026-12-01",
                                             "p_1": "2", "p_5": ["6", "7"], "p_2": ""})
        self.assertEqual(len(self.query("SELECT * FROM assignment WHERE date='2026-12-01'")), 3)
        # erneut speichern ersetzt die Einteilung des Tages
        self.post(c, "/aktion/einteilung", {"zurueck": "/einteilung", "date": "2026-12-01", "p_1": "5"})
        self.assertEqual(self.query("SELECT employee_id FROM assignment WHERE date='2026-12-01'"), [(5,)])
        # Einteilung landet im Urlaubsplan: Warte = W, wer da ist ohne Position = A, Urlaub bleibt
        codes = dict(self.query("SELECT employee_id, code FROM day_entry WHERE date='2026-12-01'"))
        self.assertEqual(codes[5], "W")
        self.assertEqual(codes[2], "A")
        self.assertEqual(codes[3], "K")  # krank bleibt krank
        self.assertEqual(codes[1], "U")
        self.assertEqual(codes[8], "A")  # Meister

    def test_automatisch_mit_urlaubsplan(self):
        c = self.client("gelb")
        self.post(c, "/aktion/urlaub", {"zurueck": "/urlaub", "c_4_2026-12-04": "K"})
        self.post(c, "/aktion/einteilung-auto", {"zurueck": "/einteilung", "woche": "2026-11-30", "ueberschreiben": "on"})
        codes = dict(self.query("SELECT employee_id, code FROM day_entry WHERE date='2026-12-04'"))
        self.assertEqual(codes[4], "K")
        self.assertEqual(sorted(c for c in codes.values() if c in "WMR"), ["M", "R", "W", "W"])
        self.assertEqual(codes[8], "A")
        # freie Tage bleiben leer
        self.assertEqual(self.query("SELECT * FROM day_entry WHERE date='2026-12-02'"), [])

    def test_team_darf_nichts_aendern(self):
        c = self.client("team")
        url, html = self.post(c, "/aktion/rolle-neu", {"zurueck": "/mitarbeiter", "name": "Hacker"})
        self.assertIn("Nur Schichtf", urllib.parse.unquote(url))
        self.assertEqual(self.query("SELECT * FROM role WHERE name='Hacker'"), [])
        _, html = self.get(c, "/urlaub?monat=2026-12")
        self.assertNotIn("<select", html)

    def test_fremde_seite_wird_abgelehnt(self):
        c = self.client("gelb")
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post(c, "/aktion/rolle-neu", {"zurueck": "/", "name": "X"}, {"Origin": "http://boese.example"})
        self.assertEqual(e.exception.code, 403)

    def test_ruecksprung_nur_intern(self):
        c = self.client("gelb")
        jar = next(h.cookiejar for h in c.handlers if hasattr(h, "cookiejar"))
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)
        req = urllib.request.Request(self.base + "/aktion/aufgabe-neu", data=urllib.parse.urlencode(
            {"zurueck": "//boese.example/", "date": "2026-12-01", "title": "Test"}).encode())
        with self.assertRaises(urllib.error.HTTPError) as e:
            opener.open(req)
        self.assertTrue(e.exception.headers["Location"].startswith("/?"))

    def test_fehler_wird_angezeigt(self):
        c = self.client("gelb")
        url, html = self.post(c, "/aktion/zeitraum-neu", {"zurueck": "/urlaub", "kind": "Ferien",
                                                          "start": "2026-12-10", "end": "2026-12-01"})
        self.assertIn("Ende liegt vor dem Anfang", html)

    def test_pflicht_anteilig_sichtbar(self):
        c = self.client("gelb")
        self.post(c, "/aktion/mitarbeiter", {"zurueck": "/mitarbeiter", "last_name": "Juli", "role_id": "1",
                                             "entry_date": "2026-07-01", "sort_order": "0"})
        _, html = self.get(c, "/aufgaben?jahr=2026")
        row = html[html.index(">Juli<"):]
        self.assertIn("0 von 3", row[:300])


if __name__ == "__main__":
    unittest.main()
