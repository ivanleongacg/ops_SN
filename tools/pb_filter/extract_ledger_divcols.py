"""Save the dividend columns (typed or calculated) of the ledger sheets for a date window. Local only.

    python tools/pb_filter/extract_ledger_divcols.py <workbook.xlsb> <from> <to>

Opens the workbook read-only in Excel (macros off). Writes private_data/lookup/ledger_divcols.csv:
family, sheet_no, date, column, header, value, typed.
"""
import csv
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from match_nav_lag import PRIVATE, SHEET_RX, col_letter, serial_to_date

WANT = re.compile(r"receiv|payable|\bpay\b|dividend", re.I)


def main() -> int:
    import win32com.client as wc
    path, d0, d1 = Path(sys.argv[1]).resolve(), dt.date.fromisoformat(sys.argv[2]), dt.date.fromisoformat(sys.argv[3])
    xl = wc.DispatchEx("Excel.Application")
    wb, out = None, []
    try:
        xl.Visible = False
        xl.DisplayAlerts = False
        xl.AutomationSecurity = 3
        xl.EnableEvents = False
        xl.AskToUpdateLinks = False
        wb = xl.Workbooks.Open(str(path), UpdateLinks=0, ReadOnly=True, AddToMru=False)
        for ws in wb.Worksheets:
            m = SHEET_RX.match(ws.Name.strip())
            if not m:
                continue
            rng = ws.UsedRange
            c0 = rng.Column
            values, formulas = rng.Value2, rng.Formula
            if not isinstance(values, tuple):
                continue
            bcol = 2 - c0
            first = next((i for i, r in enumerate(values) if serial_to_date(r[bcol])), None)
            if first is None:
                continue
            for j in range(bcol + 1, min(len(values[0]), bcol + 30)):
                head = " / ".join(str(values[i][j]).strip() for i in range(first) if isinstance(values[i][j], str) and values[i][j].strip())
                if not WANT.search(head) or re.search(r"interest", head, re.I):
                    continue
                for i in range(first, len(values)):
                    d = serial_to_date(values[i][bcol])
                    v, f = values[i][j], formulas[i][j]
                    if d and d0 <= d <= d1 and isinstance(v, (int, float)) and v:
                        typed = not (isinstance(f, str) and f.startswith("=")) or not re.search(r"[A-Za-z]", f)
                        out.append([m.group(1).upper(), int(m.group(2)), d.isoformat(), col_letter(c0 + j), head[:80], repr(float(v)), int(typed)])
    finally:
        try:
            if wb is not None:
                wb.Close(SaveChanges=False)
        finally:
            xl.Quit()
    with open(PRIVATE / "lookup" / "ledger_divcols.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["family", "sheet_no", "date", "column", "header", "value", "typed"])
        w.writerows(out)
    print(f"values saved: {len(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
