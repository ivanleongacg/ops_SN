"""Build the hand-over workbook for the PB misc item classification. Runs locally only.

    python tools/pb_filter/build_report.py [--from 20260901] [--run out/pb_classified/history_v2] [--out FILE.xlsx]

Reads the outputs of classify_pb.py, read_decisions.py and match_nav_lag.py for one run folder and writes
``out/pb_classified/PB_misc_items_classification.xlsx`` (real PB data: internal use only).
Prints sheet names and row counts only.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
import paths  # noqa: E402

csv.field_size_limit(10 ** 9)

PB_NAME = {"gs": "GS", "ms": "MS", "nomura": "Nomura"}
NORMAL = ("equity_trade", "cfd_trade", "futures_trade", "fx_trade", "other_trade", "cfd_pnl")
DIV_TEXT = ("Paid on shorts (negative amount): Pay (K), releasing the payable accrued in Payable (L). "
            "Received on longs (positive amount): Receive (G), not accrued beforehand")
# applied on top of nav_map.csv
NAV_OVERRIDE = {
    ("gs", "dividend"): [DIV_TEXT, "daily net per account", "0 from pay date"],
    ("ms", "dividend"): [DIV_TEXT, "single or daily net", "0 from pay date"],
    ("nomura", "dividend"): [DIV_TEXT, "daily net per account", "0 from pay date"],
    ("nomura", "cash payment on a position (dividend or corporate action)"): [DIV_TEXT, "daily net per account", "0 from pay date"],
    ("ms", "futures P&L journal"): ["Future Realized PL (AK)", "single or daily net", "0"],
}
HOW = {
    ("gs", "cash movement (deposit or withdrawal)"): "Section = NON-TRADE ACTIVITY and Activity = DEPOSIT or WITHDRAWAL",
    ("gs", "dividend"): "Section = NON-TRADE ACTIVITY and Activity = DIVIDEND",
    ("gs", "interest"): "Section = NON-TRADE ACTIVITY and Activity = INTEREST",
    ("gs", "other non-trade item"): "Section = NON-TRADE ACTIVITY and any other Activity (corporate actions, payments and similar)",
    ("ms", "collateral or margin cash movement"): "Journal with specific category = COLLATERAL",
    ("ms", "corporate action"): "Journal with broad category = CORPORATE ACTIONS, other than dividends",
    ("ms", "dividend"): "Journal with broad category = CORPORATE ACTIONS and specific category starting DIVIDENDS",
    ("ms", "futures P&L journal"): "Journal with Product Type = FUTURE and specific category ending P&L",
    ("ms", "futures journal: commission allocation"): "Journal with Product Type = FUTURE and specific category ending COMMISSION",
    ("ms", "futures journal: position allocation or position roll"): "Journal with Product Type = FUTURE, any other specific category",
    ("ms", "interest"): "Journal with specific category = INTEREST",
    ("ms", "other journal"): "Journal that fits none of the other journal rules (transfers, manual journals, billing, wires)",
    ("ms", "stock loan or borrow journal"): "Journal with broad category = STOCK LOAN",
    ("ms", "swap cash payment (reset or financing)"): "Journal with broad category = SWAP",
    ("nomura", "cash payment on a position (dividend or corporate action)"): "Non-trade section and Activity starting CASH PAYMENT",
    ("nomura", "dividend"): "Non-trade section and Activity starting DIVIDEND",
    ("nomura", "futures margin excess or deficit"): "Non-trade section and Activity containing FUTURES MARGIN",
    ("nomura", "interest"): "Non-trade section and Activity containing INTEREST",
    ("nomura", "other non-trade item"): "Non-trade section, any other Activity text",
    ("nomura", "stock borrow fee"): "Non-trade section and Activity containing BORROW FEE",
    ("nomura", "swap section but not a recognised open or unwind"): "Swap section, Activity is not an open or unwind with quantity and price",
    ("nomura", "trade section but not a recognised buy or sell"): "Trade section, Activity is not a buy or sell with quantity and price (cash payments, tenders and similar)",
}


def base_reason(reason: str) -> tuple[str, bool]:
    return (reason[:-9], True) if reason.endswith(" (cancel)") else (reason, False)


def as_cell(v: str):
    if re.fullmatch(r"-?(0|[1-9]\d{0,13})(\.\d+)?", v) and len(v) < 16:
        return float(v) if "." in v else int(v)
    return v


def fmt_date(d: str) -> str:
    return dt.datetime.strptime(d, "%Y%m%d").strftime("%d %b %Y") if re.fullmatch(r"\d{8}", d or "") else d


def main() -> int:
    import openpyxl
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill

    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="20260901", help="first date (yyyymmdd) of the rows copied into the PB sheets")
    cfg = paths.load()
    ap.add_argument("--run", default=str(ROOT / "out" / "pb_classified" / "history_v2"), help="output folder of classify_pb.py to report on")
    ap.add_argument("--out", default="", help="workbook to write (default: PB_misc_items_classification.xlsx beside the run folder)")
    ap.add_argument("--decisions", default=str(cfg["decisions"]))
    ap.add_argument("--nav-map", dest="nav_map", default=str(cfg["nav_map"]))
    args = ap.parse_args()
    run = paths.resolve(args.run)

    nav = {}
    with open(paths.resolve(args.nav_map), encoding="utf-8-sig", newline="") as fh:
        for m in csv.DictReader(fh):
            nav[(m["pb"], m["misc_reason"])] = [m["nav_column"], m["basis"], m["lag_weekdays"]]
    nav.update(NAV_OVERRIDE)

    # ---- catalogue of this run, with the reviewer's decisions
    decisions = {}
    with open(paths.resolve(args.decisions), encoding="utf-8-sig", newline="") as fh:
        for d in csv.DictReader(fh):
            decisions[(d["pb"], d["label"])] = d["decision_text"]
    cat_rows, class_rows, label_reason = [], Counter(), {}
    first_day, last_day = "9", "0"
    book = openpyxl.load_workbook(run / "catalogue.xlsx", read_only=True)
    label_names = {}
    for ws in book.worksheets:
        it = ws.iter_rows(values_only=True)
        head = [str(v or "") for v in next(it)]
        i_cls = head.index("class")
        label_names[ws.title] = head[:i_cls]
        for r in it:
            if r[i_cls] in (None, ""):
                continue
            label = "|".join(str(v or "") for v in r[:i_cls])
            cls, reason, n = str(r[i_cls]), str(r[i_cls + 1] or ""), int(r[i_cls + 3] or 0)
            class_rows[(ws.title, cls)] += n
            label_reason[(ws.title, label)] = (cls, reason)
            f, l = str(r[i_cls + 8] or ""), str(r[i_cls + 9] or "")
            if f:
                first_day, last_day = min(first_day, f), max(last_day, l)
            cat_rows.append([PB_NAME[ws.title], label.replace("|", " | "), cls, reason, n, int(r[i_cls + 4] or 0), int(r[i_cls + 5] or 0),
                             int(r[i_cls + 6] or 0), int(r[i_cls + 7] or 0), fmt_date(f), fmt_date(l),
                             decisions.get((ws.title, label), "")])
    book.close()

    # ---- ledger matching evidence per PB and misc category
    ev = defaultdict(lambda: {"tested": 0, "matched": 0, "cols": Counter(), "lags": Counter()})
    sug = run / "nav_column_suggestions.xlsx"
    if sug.exists():
        book = openpyxl.load_workbook(sug, read_only=True)
        it = book.worksheets[0].iter_rows(values_only=True)
        next(it)
        for r in it:
            cls, reason = label_reason.get((r[0], r[1]), ("", ""))
            if cls != "misc" or not r[6]:
                continue
            e = ev[(r[0], base_reason(reason)[0])]
            e["tested"] += int(r[6])
            e["matched"] += int(r[7] or 0)
            for i in (9, 11, 13):
                if r[i]:
                    e["cols"][str(r[i])] += round(float(r[i + 1] or 0) * int(r[7] or 0) / 100)
            if r[15] not in (None, ""):
                e["lags"][int(r[15])] += round(float(r[16] or 0) * int(r[7] or 0) / 100)
        book.close()

    def confidence(pb: str, reason: str) -> str:
        e = ev.get((pb, reason))
        if not e or not e["tested"]:
            return "not measured (no cash amount)"
        share = e["matched"] / e["tested"]
        return "high" if share >= 0.9 else "medium" if share >= 0.5 else "low"

    # ---- the misc rows: counts for the whole run, rows from --from onwards into one sheet per PB
    out_path = paths.resolve(args.out) if args.out else run.parent / "PB_misc_items_classification.xlsx"
    wb = openpyxl.Workbook(write_only=True)
    bold, wrap = Font(bold=True), Alignment(wrap_text=True, vertical="top")
    fill = PatternFill("solid", fgColor="DDEBF7")

    def sheet(title: str, widths: list[int]):
        ws = wb.create_sheet(title)
        for i, w in enumerate(widths):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i + 1)].width = w
        return ws

    def head(ws, values):
        cells = []
        for v in values:
            c = WriteOnlyCell(ws, value=v)
            c.font, c.fill, c.alignment = bold, fill, wrap
            cells.append(c)
        ws.append(cells)

    def text(ws, values):
        cells = []
        for v in values:
            c = WriteOnlyCell(ws, value=v)
            c.alignment = wrap
            cells.append(c)
        ws.append(cells)

    def title(ws, value):
        c = WriteOnlyCell(ws, value=value)
        c.font = Font(bold=True, size=13)
        ws.append([c])

    by_year, recent, cancels = Counter(), Counter(), Counter()
    ms_trio = ""
    front = ["PB", "PB file date", "source file", "source row", "misc category", "NAV column", "how it is entered", "lag (weekdays)", "confidence"]
    pb_sheets = {}
    held = {}
    for pb in PB_NAME:
        files = sorted(run.glob(f"{pb}_*_misc.csv"), key=lambda p: -p.stat().st_size)
        columns: list[str] = []
        for p in files:                      # union of the broker columns, main layout first
            with open(p, encoding="utf-8-sig", newline="") as fh:
                h = next(csv.reader(fh), [])
            for name in h[h.index("nav_confidence") + 1:] if "nav_confidence" in h else []:
                if name not in columns:
                    columns.append(name)
        if pb == "ms":
            keys = [re.sub(r"[^a-z0-9]", "", c.lower()) for c in columns]
            for k in keys:
                same = [columns[i] for i, o in enumerate(keys) if k[-1:].isdigit() and o[:-1] == k[:-1] and o[-1:].isdigit()]
                if len(same) == 3:
                    ms_trio = ", ".join(same)
                    break
        rows_out = []
        for p in files:
            with open(p, encoding="utf-8-sig", newline="") as fh:
                rd = csv.reader(fh)
                h = next(rd, None)
                if not h:
                    continue
                i_day, i_file, i_row, i_reason = (h.index(c) for c in ("date_folder", "source_file", "source_row", "misc_reason"))
                i0 = h.index("nav_confidence") + 1
                pos = [columns.index(c) for c in h[i0:]]
                for r in rd:
                    reason, is_cancel = base_reason(r[i_reason])
                    day = r[i_day]
                    by_year[(pb, reason, day[:4] or "no date")] += 1
                    cancels[(pb, reason)] += is_cancel
                    if day >= args.start:
                        recent[(pb, reason)] += 1
                        n = nav.get((pb, reason), ["not mapped", "", ""])
                        body = [""] * len(columns)
                        for k, v in zip(pos, r[i0:]):
                            body[k] = as_cell(v)
                        rows_out.append((day, r[i_file], int(r[i_row]),
                                         [PB_NAME[pb], fmt_date(day), r[i_file], int(r[i_row]), r[i_reason], n[0], n[1], n[2],
                                          confidence(pb, reason)] + body))
        rows_out.sort(key=lambda t: t[:3])
        held[pb] = (columns, rows_out)

    reasons = sorted({(pb, reason) for pb, reason, _ in by_year}, key=lambda k: (list(PB_NAME).index(k[0]), -sum(by_year[(k[0], k[1], y)] for y in ("2023", "2024", "2025", "2026", "no date"))))
    years = ["2023", "2024", "2025", "2026"]
    start_txt, end_txt = fmt_date(first_day), fmt_date(last_day)
    from_txt = fmt_date(args.start)

    # ---- 1 Summary
    ws = sheet("Summary", [34, 18, 18, 18, 18, 60])
    title(ws, "Prime broker activity files: filtering and classifying miscellaneous cash items")
    ws.append([f"PB files dated {start_txt} to {end_txt}. Prepared {dt.date.today():%d %b %Y}. Internal use only: contains prime broker data."])
    ws.append([])
    title(ws, "Objective")
    for line in (
        "Separate the rows of the daily GS, MS and Nomura activity files that are not normal trading (equity, CFD, futures and FX trades, CFD P&L) from those that are.",
        "Classify the remaining miscellaneous cash items (dividends, interest, fees, collateral and other cash movements) so that each can be used as a NAV adjustment.",
        "State, for each category, the NAV ledger column it belongs to and the time lag between the PB file and the ledger, measured on historical records.",
        "Where a row cannot be recognised it is treated as miscellaneous, so nothing unusual passes as a normal trade.",
    ):
        text(ws, ["", line])
    ws.append([])
    title(ws, "Result")
    head(ws, ["PB", "Normal trading rows", "Miscellaneous rows", "Not a transaction", "Total rows", "Note"])
    for pb in PB_NAME:
        normal = sum(n for (p, c), n in class_rows.items() if p == pb and c in NORMAL)
        misc, nat = class_rows[(pb, "misc")], class_rows[(pb, "not_a_transaction")]
        note = {"gs": "Normal includes swap resets (CFD P&L) and FX forwards.",
                "ms": "Not a transaction = opening and ending cash balance lines and report trailers.",
                "nomura": "Cancels and corrections follow the trade."}[pb]
        text(ws, [PB_NAME[pb], normal, misc, nat, normal + misc + nat, note])
    ws.append([])
    title(ws, "Main findings")
    for line in (
        "The three PBs use different layouts, and the indicators of a miscellaneous item sit in different columns: section and activity for GS and Nomura; three category columns, product type and activity for MS. The sheet 'Filter rules' gives the logic.",
        "Every combination of these values seen in the period (283 in total) is listed in the sheet 'Catalogue' and has been reviewed. A combination not seen before is held as miscellaneous for review.",
        "Most miscellaneous items appear in the NAV ledger on the same business date as the PB file (lag 0); a minority appear one or two business days earlier. See 'Misc categories' and 'Lag evidence'.",
        "Collateral and margin movements, stock borrow fees, Nomura interest and futures margin map cleanly to one ledger column. Dividends, GS interest and GS deposits and withdrawals map less cleanly because they are entered as daily nets or through accruals.",
        "Dividends on short positions are accrued in the ledger before the cash is paid; dividends on long positions are entered when the cash is received. See 'Dividends'.",
        "Items that need a decision are in 'Open questions'.",
    ):
        text(ws, ["", line])
    ws.append([])
    title(ws, "Sheets")
    for name, what in (
        ("Misc categories", "One line per PB and category: rows per year, how it is recognised, NAV column, lag, confidence."),
        ("Filter rules", "The classification logic for each PB."),
        ("Catalogue", "All combinations of category values with row counts, class and the reviewer's decision."),
        ("Lag evidence", "Result of matching miscellaneous rows to typed entries in the NAV ledger."),
        ("Dividends", "How the ledger treats dividends, and the Enfusion dividend cash flow report."),
        ("Open questions", "Points to confirm."),
        ("How to run", "Scripts, commands and file locations."),
        ("GS rows, MS rows, Nomura rows", f"The miscellaneous rows from {from_txt} onwards in the brokers' original columns, with the classification added in the first columns."),
    ):
        text(ws, [name, what])

    # ---- 2 Misc categories
    ws = sheet("Misc categories", [9, 38, 52, 9, 9, 9, 9, 10, 10, 12, 52, 22, 16, 16, 10, 10, 10])
    head(ws, ["PB", "Misc category", "How the script recognises it"] + [f"Rows {y}" for y in years]
         + ["Rows total", "Of which cancels", f"Rows from {from_txt}", "NAV ledger column", "How it is entered", "Lag (weekdays)",
            "Confidence", "Rows tested", "Rows matched", "Matched %"])
    totals = Counter()
    for pb, reason in reasons:
        ys = [by_year[(pb, reason, y)] for y in years]
        total = sum(ys) + by_year[(pb, reason, "no date")]
        totals[pb] += total
        n = nav.get((pb, reason), ["not mapped", "", ""])
        e = ev.get((pb, reason), {"tested": 0, "matched": 0})
        how = HOW.get((pb, reason), "")
        text(ws, [PB_NAME[pb], reason, how] + ys + [total, cancels[(pb, reason)], recent[(pb, reason)], n[0], n[1], n[2],
                                                  confidence(pb, reason), e["tested"], e["matched"],
                                                  round(100 * e["matched"] / e["tested"], 1) if e["tested"] else ""])
    ws.append([])
    for line in (
        "Lag = NAV ledger row date minus PB file date, in weekdays. 0 means the same business date; a negative lag means the ledger row is earlier.",
        "Confidence: high = 90% or more of tested rows matched a typed ledger entry; medium = 50% to 90%; low = under 50%. Matching is on amount within the same account, so a NAV column marked low or medium is an indication, not a confirmed mapping.",
        "Rows tested = rows with a cash amount, a date and an account number. Rows without a cash amount (for example MS position journals) cannot be matched and do not need a NAV adjustment.",
        "Rows total includes rows whose file carries no date in its name or folder.",
    ):
        ws.append([line])

    # ---- 3 Filter rules
    ws = sheet("Filter rules", [10, 50, 26, 70])
    head(ws, ["PB", "Condition", "Class", "Comment"])
    trio = ms_trio or "the three numbered category columns"
    for row in (
        ("GS", "File: workbook with sheet 'Trade Date Detail'. Columns used: Trade/Non-Trade section, Activity, Trade Quantity, Trade Price, Net Amount.", "", "One file per account per day."),
        ("GS", "Section and Activity both empty", "not a transaction", "Balance-only line."),
        ("GS", "Section = TRADE ACTIVITY", "equity trade", "An Activity starting CANCEL is a cancel of the trade."),
        ("GS", "Section = CFD ACTIVITY", "CFD trade", ""),
        ("GS", "Section starts F/X", "FX trade", "FX forwards."),
        ("GS", "Section = NON-TRADE ACTIVITY, Activity = RESET", "CFD P&L", "Swap resets; covered by the CFD P&L process."),
        ("GS", "Section = NON-TRADE ACTIVITY, Activity = DIVIDEND / DEPOSIT / WITHDRAWAL / INTEREST", "misc", "Categories: dividend, cash movement, interest."),
        ("GS", "Section = NON-TRADE ACTIVITY, any other Activity", "misc: other non-trade item", ""),
        ("GS", "Any other section", "not a transaction", ""),
        ("MS", f"File: csv whose header starts with the main account number and which ends with a 'Count=' line. Columns used: Activity, the category columns ({trio}), Product Type, Product Type Desc, Net Amt Settle.", "", "The category column holding only Trade or Journal is the trade flag; of the other two the first is the broad category and the second the specific one. The script finds them by content."),
        ("MS", "Activity empty, or Activity ends 'Cash Balance'", "not a transaction", "Report trailer, empty account, opening and ending balances."),
        ("MS", "Trade, Product Type Desc = EQUITY SWAP", "CFD trade", ""),
        ("MS", "Trade, Product Type = FUTURE", "futures trade", ""),
        ("MS", "Trade, Product Type Desc = EQUITY", "equity trade", ""),
        ("MS", "Trade in any other product", "other trade", ""),
        ("MS", "Journal, Product Type = FUTURE", "misc", "Categories by specific category: futures P&L, commission allocation, position allocation or roll."),
        ("MS", "Journal, broad category = STOCK LOAN", "misc: stock loan or borrow journal", "Most carry no cash amount."),
        ("MS", "Journal, specific category = COLLATERAL / INTEREST", "misc", "Categories: collateral or margin cash movement, interest."),
        ("MS", "Journal, broad category = SWAP", "misc: swap cash payment", "Reset or financing payments."),
        ("MS", "Journal, broad category = CORPORATE ACTIONS", "misc", "Dividend when the specific category starts DIVIDENDS, otherwise corporate action."),
        ("MS", "Any other journal", "misc: other journal", ""),
        ("Nomura", "File: workbook with sheet 'CashBalance_Detail'. Columns used: Trade/Non-Trade section, Activity, Trade Quantity, Trade Price, Net Amount.", "", "One file per account per day."),
        ("Nomura", "Trade section, Activity is a buy or sell with quantity and price", "equity trade", "Text after a slash ('BUY / Cancel') marks a cancel or correction, which follows the trade."),
        ("Nomura", "Swap section, Activity is an open or unwind with quantity and price", "CFD trade", ""),
        ("Nomura", "Trade or swap section, anything else", "misc", "Cash payments, tenders and similar booked in the trade section."),
        ("Nomura", "Non-trade section", "misc", "Category from the Activity text: dividend, cash payment on a position, futures margin, borrow fee, interest, otherwise other non-trade item."),
        ("Nomura", "Any other section", "not a transaction", ""),
        ("All", "Combination of category values not in the reviewed catalogue", "misc, flagged for review", "Applies whatever the rules above say, so that new item types are looked at before they are treated as normal."),
        ("All", "Files in 'processed' sub folders, duplicates of a file in the same folder, and files that are not PB activity reports", "ignored", "GS reports stating NO DATA are counted and skipped."),
    ):
        text(ws, list(row))

    # ---- 4 Catalogue
    ws = sheet("Catalogue", [9, 70, 18, 46, 10, 12, 10, 10, 10, 13, 13, 40])
    head(ws, ["PB", "Category values (" + "; ".join(f"{PB_NAME[p]}: {' | '.join(v)}" for p, v in label_names.items()) + ")", "Class",
              "Misc category or note", "Rows", "Rows with cash amount", "Amount positive", "Amount negative", "Days seen",
              "First date", "Last date", "Reviewer decision"])
    for r in sorted(cat_rows, key=lambda r: (list(PB_NAME.values()).index(r[0]), r[2] != "misc", r[2], -r[4])):
        ws.append(r)

    # ---- 5 Lag evidence
    ws = sheet("Lag evidence", [9, 46, 10, 10, 10, 46, 9, 46, 9, 46, 9, 14, 12])
    head(ws, ["PB", "Misc category", "Rows tested", "Rows matched", "Matched %", "Ledger column 1", "Share %", "Ledger column 2", "Share %",
              "Ledger column 3", "Share %", "Most common lag (weekdays)", "Share at that lag %"])
    for pb, reason in reasons:
        e = ev.get((pb, reason))
        if not e or not e["tested"]:
            continue
        top = e["cols"].most_common(3)
        row = [PB_NAME[pb], reason, e["tested"], e["matched"], round(100 * e["matched"] / e["tested"], 1)]
        for i in range(3):
            row += [top[i][0], round(100 * top[i][1] / e["matched"], 1)] if i < len(top) and e["matched"] else ["", ""]
        if e["lags"] and e["matched"]:
            lag, n = e["lags"].most_common(1)[0]
            row += [lag, round(100 * n / e["matched"], 1)]
        text(ws, row)
    ws.append([])
    for line in (
        "Method: each miscellaneous row with a cash amount was compared with the typed (not calculated) entries on the NAV ledger sheet of the same account, in the workbook of 10 Dec 2026, which holds rows from 04 Jan 2023.",
        "A match is the same absolute amount (within 1) within 7 weekdays of the PB file date. Rows that did not match singly, and rows under 100 in amount, were tested as the net per account, day and category ('daily net').",
        "Ledger columns are shown as column letter: header. Letters differ between the GS, MS and Nomura sheet layouts. Shares are approximate because they are summed from the per-combination results.",
        "Limits: matching is on amount only; weekdays do not allow for public holidays; the ledger row date is the business date of the entry, not the day it was typed.",
    ):
        ws.append([line])

    # ---- 6 Dividends
    ws = sheet("Dividends", [26, 34, 18, 16, 60])
    title(ws, "How the NAV ledger treats dividends")
    ws.append(["Typed entries in the dividend columns of all ledger sheets, 04 Jan 2023 to 10 Dec 2026 (workbook of 10 Dec 2026)."])
    head(ws, ["Ledger column", "Meaning", "Typed entries", "Sign", "Comment"])
    for row in (("G Receive", "Cash received", 5092, "positive", "Entered on pay date."),
                ("H Receivable", "Accrual of dividends on long positions", 54, "positive", "Used on one GS sheet only."),
                ("K Pay", "Cash paid", 8405, "negative", "Entered on pay date; releases the payable."),
                ("L Payable", "Accrual of dividends on short positions", 1254, "negative", "About 26 entries a month, roughly one per account per month. Source: Enfusion.")):
        text(ws, list(row))
    ws.append([])
    for line in (
        "The cumulative columns move as previous balance + accrual - cash (Cum.Receivable with H and G; Cum.Payable with L and K) on 12,522 of the 13,991 days that had an accrual or cash entry.",
        "Short positions: the dividend is accrued (L) and the NAV bears the cost at that point. The PB cash row on pay date belongs to Pay (K) and should not move the NAV again.",
        "Long positions: there is no accrual except on one GS sheet. The dividend is entered in Receive (G) when the cash arrives, so the NAV recognises the income on pay date.",
        "Classification rule that follows: a PB dividend row with a negative amount goes to Pay (K) against the accrued payable; a PB dividend row with a positive amount goes to Receive (G).",
    ):
        text(ws, ["", line])
    ws.append([])
    title(ws, "Enfusion report 'all dividend and interest cash flows' (sample pulled 14 Dec 2026)")
    for line in (
        "574 rows: 195 dividends on long positions, 192 on short positions, 183 withholding tax, 2 dividend fee, 2 other paid dividend. No interest rows.",
        "Event date = ex-date (29 Sep 2026 to 14 Dec 2026). Settle dates run from 14 Dec 2026 to 26 Feb 2027: the report is forward looking and leaves out flows already settled and positions since closed.",
        "Use: the settle date indicates when the PB cash row is expected, and the type and side indicate the ledger column. It is not a full history of ex-dates.",
        "Check against the ledger of 10 Dec 2026: open receivables in the report are 4.9 times Cum.Receivable (4.2 times net of withholding tax), consistent with long dividends not being accrued. Open payables are 0.82 times Cum.Payable.",
        "Short dividends in the report against Payable (L) on the ex-date: 0.11 times for 29 Sep 2026, 0.36 times for 29 Oct 2026, 0.05 times for 27 Nov 2026. The first two are expected to be low because settled flows are absent; the 27 Nov 2026 difference is not explained.",
        "The link between the report's settle dates and PB cash rows could not be tested: every settle date in the sample is after the last PB file held (10 Dec 2026).",
    ):
        text(ws, ["", line])

    # ---- 7 Open questions
    ws = sheet("Open questions", [5, 44, 80])
    head(ws, ["#", "Question", "Background"])
    for i, (q, b) in enumerate((
        ("Should dividends on long positions be accrued on ex-date?", "They are entered on pay date today (Receive, G), two to three months after ex-date for Japanese stocks. The Enfusion report holds the data for an accrual."),
        ("What feeds the Payable (L) entries, and are they one entry per account per month?", "The Enfusion sample shows only 5% of the payable accrued in the ledger for the 27 Nov 2026 ex-date. A different report, or an accrual for the whole month on one day, would explain it."),
        ("How are dividends and GS interest netted before they are typed?", "Under half of these rows match the ledger, singly or as a net per account and day. The ledger figure is not simply the sum of the PB rows of that day and category."),
        ("GS deposits and withdrawals: which are transfers to the futures account and which are dividend cash?", "Most matched rows sit in 'To Future acct' (R), but a minority match Receive (G) or Pay (K). The Activity alone does not separate them."),
        ("MS swap cash payments: P&L or cash adjustment?", "Kept as miscellaneous. Just over half match 'CFD Realized PL' (AB), often two weekdays before the PB file date. GS swap resets were moved to CFD P&L."),
        ("MS futures journals (P&L, commission, position allocation): keep as miscellaneous?", "P&L journals match 'Future Realized PL' (AK) and commission journals match 'Commission' (AO) in about half to two thirds of cases. Position journals carry no cash."),
        ("Nomura 'other non-trade item': does it need finer categories?", "4,956 rows with many different activity texts, kept as miscellaneous and flagged. About 40% of the rows with a cash amount match a ledger entry, mostly 'To/From VM acct' (P)."),
        ("Nomura 'Dividend' rows: why did they rise from 9,801 in 2025 to 103,062 in 2026?", "They are classified as dividends from the Activity text, and only about a fifth match the ledger. A change in how Nomura reports dividends on swap or borrowed positions would explain the rise."),
        ("Which date should the lag be measured to?", "The ledger row date is used. It does not show how many days after the PB file the entry was typed. Comparing successive daily workbooks would show that."),
        ("Interest: which report should be the source?", "The Enfusion sample contains no interest rows. Accrued interest is currently read from the NAV workbook."),
    ), start=1):
        text(ws, [i, q, b])

    # ---- 8 How to run
    ws = sheet("How to run", [44, 100])
    head(ws, ["Item", "Detail"])
    for row in (
        ("Set the folders (once)", "Copy tools/pb_filter/paths.example.ini to paths.ini and set pb_source (folder of PB files) and output. Check with: python tools/pb_filter/paths.py. Every location can also be given on the command line for one run."),
        ("PB folder layout", "Any layout: sub-folders are searched and files are recognised by content, not by name. The business date is taken from an 8-digit folder name (yyyymmdd), else from 8 digits in the file name. Folders called processed are skipped."),
        ("Classify PB files", "python tools/pb_filter/classify_pb.py --src <folder of PB files> --out <output folder> --write misc --tag <name>"),
        ("", "Optional: --decisions <pb_decisions.csv> and --nav-map <nav_map.csv> if these two files are kept elsewhere. Both are needed for the same result as this workbook: without the decisions file new combinations are not held back, without the map the NAV columns are empty."),
        ("", "--write all also writes the normal rows and all rows; --write none writes counts only. The source folder is only read. The output folder may not be inside the source folder."),
        ("Outputs of classify_pb.py", "<pb>_<year>_L<layout>_misc.csv (rows in the broker's columns, classification in the first columns); catalogue.xlsx (one line per combination of category values, for review)."),
        ("Read the reviewed catalogue", "python tools/pb_filter/read_decisions.py <catalogue.xlsx>   (saves the reviewed combinations; later runs hold any new combination for review)"),
        ("Extract typed ledger entries", "python tools/pb_filter/match_nav_lag.py extract <NAV workbook .xlsb> <from yyyy-mm-dd> <to yyyy-mm-dd>   (opens the workbook read-only in Excel)"),
        ("Match misc rows to the ledger", "python tools/pb_filter/match_nav_lag.py match <output folder>"),
        ("Build this workbook", "python tools/pb_filter/build_report.py --from <yyyymmdd> --run <output folder> [--out <file.xlsx>]"),
        ("Rules", "tools/pb_filter/classify_pb.py: functions rule_gs, rule_ms, rule_nom."),
        ("NAV column per category", "tools/pb_filter/nav_map.csv (editable). The dividend and MS futures P&L lines shown in this workbook are set in build_report.py and are to be copied into nav_map.csv."),
        ("Enfusion dividend report check", "python tools/pb_filter/check_enfusion_accrual.py <report.xlsx> <ledger date yyyy-mm-dd>"),
        ("Rows of this run", paths.show(run) + f"   (all miscellaneous rows, {start_txt} to {end_txt}, by PB, year and layout)"),
        ("PB files used", "private_data/pb_history (local read-only copy of the PB report archive)"),
        ("Notes", "docs/To_Do_List/2_Classify_exceptional_items_context.md"),
        ("Files to copy with the scripts", "tools/pb_filter (with nav_map.csv), tools/desensitise, and private_data/lookup/pb_decisions.csv. The two csv files are not in git."),
        ("Requirements", "Python 3.10 or later with openpyxl and xlrd. pywin32 and Excel are needed only for the ledger extract."),
    ):
        text(ws, list(row))

    # ---- PB row sheets
    for pb in PB_NAME:
        columns, rows_out = held[pb]
        ws = wb.create_sheet(f"{PB_NAME[pb]} rows")
        ws.freeze_panes = "F2"
        head(ws, front + columns)
        for _, _, _, row in rows_out:
            ws.append(row)
        pb_sheets[PB_NAME[pb]] = (len(rows_out), len(columns))

    try:
        wb.save(out_path)
    except PermissionError:
        out_path = out_path.with_name(f"{out_path.stem}_{dt.datetime.now():%H%M%S}.xlsx")
        wb.save(out_path)
    print(f"written: {paths.show(out_path)}  ({out_path.stat().st_size / 1e6:.1f} MB)")
    for pb in PB_NAME:
        print(f"  {PB_NAME[pb]}: misc rows in run {totals[pb]}; catalogue misc {class_rows[(pb, 'misc')]}; rows in sheet {pb_sheets[PB_NAME[pb]][0]} x {pb_sheets[PB_NAME[pb]][1]} broker columns")
    print(f"  catalogue lines {len(cat_rows)}; categories {len(reasons)}; categories without a recognition text {sum(1 for k in reasons if k not in HOW)}; ms category columns found: {bool(ms_trio)}")
    print(f"  period {start_txt} to {end_txt}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        print(f"ERROR: {type(exc).__name__} at line {tb.tb_lineno}")
        sys.exit(4)
