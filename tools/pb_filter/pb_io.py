"""Read-only readers for prime broker files (csv, xls, xlsx, xlsm). Nothing is ever written to the source."""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path


def _patch_xlrd() -> None:
    import xlrd.sheet
    if not getattr(xlrd.sheet.Sheet, "_notes_ignored", False):
        # cell comments in some PB files trip an assertion in xlrd; comments are not needed
        xlrd.sheet.Sheet.handle_note = lambda self, data, txos: None
        xlrd.sheet.Sheet._notes_ignored = True


def sheet_names(path: Path) -> list[str]:
    """Sheet names of a spreadsheet without loading the cells ([] for csv / unknown)."""
    with open(path, "rb") as fh:
        magic = fh.read(8)
    if magic.startswith(b"\xd0\xcf\x11\xe0"):
        import xlrd
        _patch_xlrd()
        return xlrd.open_workbook(str(path), on_demand=True).sheet_names()
    if magic.startswith(b"PK"):
        import openpyxl
        book = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            return list(book.sheetnames)
        finally:
            book.close()
    return []


def read_tables(path: Path, only_sheets: set[str] | None = None) -> list[tuple[str, list[list[object]]]]:
    """Return [(sheet name, rows)]. Files are opened for reading only."""
    path = Path(path)
    if path.suffix.lower() in (".csv", ".txt"):
        raw = path.read_bytes()
        for enc in ("utf-8-sig", "cp932", "latin-1"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        return [("csv", [list(r) for r in csv.reader(text.splitlines())])]
    with open(path, "rb") as fh:
        magic = fh.read(8)
    if magic.startswith(b"\xd0\xcf\x11\xe0"):
        import xlrd
        _patch_xlrd()
        book = xlrd.open_workbook(str(path), on_demand=True)
        out = []
        for name in book.sheet_names():
            if only_sheets and name not in only_sheets:
                continue
            sh = book.sheet_by_name(name)
            rows = []
            for r in range(sh.nrows):
                row: list[object] = []
                for c in sh.row(r):
                    if c.ctype == xlrd.XL_CELL_DATE:
                        try:
                            row.append(xlrd.xldate_as_datetime(c.value, book.datemode))
                        except Exception:  # noqa: BLE001
                            row.append(dt.datetime(1900, 1, 1))
                    elif c.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                        row.append(None)
                    else:
                        row.append(c.value)
                rows.append(row)
            out.append((name, rows))
        return out
    if magic.startswith(b"PK"):
        import openpyxl
        book = openpyxl.load_workbook(str(path), read_only=True, data_only=True, keep_vba=False)
        try:
            return [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)])
                    for ws in book.worksheets if not only_sheets or ws.title in only_sheets]
        finally:
            book.close()
    text = path.read_bytes().decode("latin-1")
    if "<table" in text.lower():
        return [("html", [["<html table>"]])]
    return [("text", [line.split("\t") for line in text.splitlines()])]
