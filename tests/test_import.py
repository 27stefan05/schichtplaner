"""Import mit einer kleinen, im Test erzeugten Excel-Datei."""
import datetime as dt
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from schichtplaner import db, importer, xlsx


def col(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def make_xlsx(sheets: dict[str, dict[tuple[int, int], tuple[str, int]]]) -> bytes:
    """sheets: name -> {(zeile, spalte): (text, stil)}; Stil 1 = orange hinterlegt."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        names = list(sheets)
        z.writestr("xl/workbook.xml",
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{n}" sheetId="{i+1}" r:id="rId{i+1}"/>' for i, n in enumerate(names))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i+1}" Target="worksheets/sheet{i+1}.xml"/>' for i in range(len(names)))
                   + "</Relationships>")
        z.writestr("xl/styles.xml",
                   '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
                   '<fill><patternFill patternType="solid"><fgColor rgb="FFE26B0A"/></patternFill></fill></fills>'
                   '<cellXfs count="2"><xf fillId="0"/><xf fillId="2"/></cellXfs></styleSheet>')
        for i, n in enumerate(names):
            rows: dict[int, list[str]] = {}
            for (r, c), (text, style) in sorted(sheets[n].items()):
                rows.setdefault(r, []).append(
                    f'<c r="{col(c)}{r}" t="inlineStr" s="{style}"><is><t>{text}</t></is></c>')
            z.writestr(f"xl/worksheets/sheet{i+1}.xml",
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                       + "".join(f'<row r="{r}">{"".join(cs)}</row>' for r, cs in sorted(rows.items()))
                       + "</sheetData></worksheet>")
    return buf.getvalue()


def year_sheet(year: int, people: list[tuple[str, bool, dict[int, str]] | None]):
    cells = {}
    jan1 = dt.date(year, 1, 1)
    for i in range(7):
        cells[(4, 4 + i)] = (["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][(jan1.weekday() + i) % 7], 0)
    row = 5
    for p in people:
        if p is None:
            cells[(row, 2)] = ("Vertretung", 0)
        else:
            name, orange, codes = p
            cells[(row, 1)] = ("12 345 678   X 0001", 0)
            cells[(row, 2)] = (name, 0)
            cells[(row, 3)] = ("FW", 1 if orange else 0)
            for day, code in codes.items():
                cells[(row, 3 + day)] = (code, 0)
        row += 1
    return cells


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "t.db"
        db.init(self.path)
        self.conn = db.connect(self.path)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_import(self):
        data = make_xlsx({
            "2025": year_sheet(2025, [("Alt", False, {1: "U"}), None, ("Strom", True, {2: "K"})]),
            "2026": year_sheet(2026, [("Kraft", False, {1: "U", 2: "x", 3: "Quatsch"}), None,
                                      ("Strom", True, {5: "AZ"}), None, ("Chef", True, {})]),
            "Notizen": {},
        })
        sheets = xlsx.read(data)
        self.assertEqual(importer.year_sheets(sheets), [2025, 2026])
        codes = {c[0] for c in db.CODES}
        a = importer.analyze(sheets, [2025, 2026], codes)
        self.assertEqual(a.unknown, {"QUATSCH": 1})
        self.assertEqual(a.persons["kraft"].role, "Kraftwerker")
        self.assertEqual(a.persons["strom"].role, "Elektriker")
        self.assertEqual(a.persons["chef"].role, "Meister")
        self.assertTrue(a.persons["strom"].breathing_protection)
        self.assertFalse(a.persons["kraft"].breathing_protection)
        self.assertEqual(a.persons["kraft"].entries[dt.date(2026, 1, 2)], "X")

        with self.conn:
            created, updated, n = importer.apply(self.conn, a, {k: a.persons[k].role for k in ("kraft", "strom", "chef", "alt")})
        self.assertEqual((created, updated), (4, 0))
        alt = self.conn.execute("SELECT entry_date, exit_date FROM employee WHERE last_name='Alt'").fetchone()
        self.assertEqual(tuple(alt), ("2025-01-01", "2025-12-31"))
        strom = self.conn.execute("SELECT entry_date, exit_date FROM employee WHERE last_name='Strom'").fetchone()
        self.assertEqual(tuple(strom), ("2025-01-01", None))
        # erneuter Import ersetzt, verdoppelt nicht
        with self.conn:
            created, updated, _ = importer.apply(self.conn, a, {"kraft": "Kraftwerker"})
        self.assertEqual((created, updated), (0, 1))
        self.assertEqual(self.conn.execute(
            "SELECT COUNT(*) FROM day_entry d JOIN employee e ON e.id=d.employee_id WHERE e.last_name='Kraft'").fetchone()[0], 2)

    def test_kaputte_datei(self):
        with self.assertRaises(Exception):
            xlsx.read(b"keine zip-datei")
