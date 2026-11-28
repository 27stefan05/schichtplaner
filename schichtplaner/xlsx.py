"""Minimaler Leser für .xlsx-Dateien (nur Standardbibliothek).

Liest Zellwerte (Text und Zahlen) und die Füllfarbe jeder Zelle. Formeln werden nicht
berechnet, es zählt der zuletzt in Excel gespeicherte Wert.
"""
from __future__ import annotations

import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from io import BytesIO
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
CELL_REF = re.compile(r"([A-Z]+)(\d+)")
MAX_UNCOMPRESSED = 200_000_000  # Schutz gegen "Zip-Bomben"


@dataclass
class Cell:
    value: str | float | None
    fill: str | None  # "RRGGBB" oder None


@dataclass
class Sheet:
    name: str
    cells: dict[tuple[int, int], Cell] = field(default_factory=dict)  # (zeile, spalte), 1-basiert

    def get(self, row: int, col: int):
        c = self.cells.get((row, col))
        return c.value if c else None

    def fill(self, row: int, col: int) -> str | None:
        c = self.cells.get((row, col))
        return c.fill if c else None

    @property
    def max_row(self) -> int:
        return max((r for r, _ in self.cells), default=0)

    @property
    def max_col(self) -> int:
        return max((c for _, c in self.cells), default=0)


def col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def _text(el) -> str:
    # <si> kann <t> direkt oder mehrere <r><t> (formatierte Teile) enthalten
    return "".join(t.text or "" for t in el.iter(f"{{{NS['m']}}}t"))


def read(data: bytes) -> dict[str, Sheet]:
    zf = zipfile.ZipFile(BytesIO(data))
    if sum(i.file_size for i in zf.infolist()) > MAX_UNCOMPRESSED:
        raise ValueError("Datei ist zu groß")

    shared: list[str] = []
    if "xl/sharedStrings.xml" in zf.namelist():
        root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        shared = [_text(si) for si in root.findall("m:si", NS)]

    # Stile -> Füllfarbe
    style_fill: list[str | None] = []
    if "xl/styles.xml" in zf.namelist():
        root = ET.fromstring(zf.read("xl/styles.xml"))
        fills = []
        for f in root.findall("m:fills/m:fill", NS):
            fg = f.find("m:patternFill/m:fgColor", NS)
            rgb = fg.get("rgb") if fg is not None else None
            fills.append(rgb[-6:].upper() if rgb and len(rgb) >= 6 else None)
        for xf in root.findall("m:cellXfs/m:xf", NS):
            fid = int(xf.get("fillId", 0))
            style_fill.append(fills[fid] if fid < len(fills) else None)

    # Blattnamen -> Dateipfade
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels.iter(PKG_REL)}
    sheets: dict[str, Sheet] = {}
    for s in wb.findall("m:sheets/m:sheet", NS):
        t = target.get(s.get(REL_NS), "")
        path = t.lstrip("/") if t.startswith("/") else posixpath.normpath(posixpath.join("xl", t))
        sheet = Sheet(s.get("name", ""))
        for _, el in ET.iterparse(zf.open(path)):
            if el.tag != f"{{{NS['m']}}}c":
                continue
            m = CELL_REF.fullmatch(el.get("r", ""))
            if not m:
                el.clear()
                continue
            t_ = el.get("t")
            v = el.find("m:v", NS)
            value: str | float | None = None
            if t_ == "s" and v is not None:
                value = shared[int(v.text)]
            elif t_ == "inlineStr":
                is_ = el.find("m:is", NS)
                value = _text(is_) if is_ is not None else None
            elif t_ in ("str", "e") and v is not None:
                value = v.text
            elif v is not None and v.text is not None:
                try:
                    value = float(v.text)
                except ValueError:
                    value = v.text
            s_idx = int(el.get("s", 0))
            fill = style_fill[s_idx] if s_idx < len(style_fill) else None
            if value is not None or fill:
                sheet.cells[(int(m.group(2)), col_index(m.group(1)))] = Cell(value, fill)
            el.clear()
        sheets[sheet.name] = sheet
    return sheets
