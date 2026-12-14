"""Where and when do the PB misc items appear in the NAV workbook? Runs locally only.

    python tools/pb_filter/match_nav_lag.py extract <workbook.xlsb> [from to]   # typed ledger entries -> private_data
    python tools/pb_filter/match_nav_lag.py match [folder of *_misc.csv]        # counts-only lag report

    from / to are ISO dates (default 14 Sep 2026 to 20 Nov 2026). The folder defaults to out/pb_classified.
    match also writes <folder>/nav_column_suggestions.xlsx (real labels and headers, local) when the
    catalogue decisions have been read with read_decisions.py.

extract  opens the workbook in Excel (read-only, macros off, links not updated) and saves every typed
         number on the account ledger sheets (M<n>, Nomura<n>, MS<n>) for the date window to
         ``private_data/lookup/ledger_entries.csv``. Real data: stays local.
match    pairs each row of ``<folder>/<pb>_*_misc.csv`` with a ledger entry of the same account
         and the same absolute amount within +/-WINDOW business days of the PB file date, then with the
         net per account, day and reason for what is left. Writes ``out/sanitised/pb_nav_lag_summary.txt``
         with counts only (ledger column headers masked).

Lag = ledger row date minus PB file date, in weekdays (public holidays are not removed).
"""

from __future__ import annotations

import csv
import datetime as dt
import re
import sys
import traceback
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
sys.path.insert(0, str(HERE))
import paths  # noqa: E402

_CFG = paths.load()      # locations: tools/pb_filter/paths.ini, see paths.example.ini
ENTRIES = _CFG["ledger_entries"]
CLASSIFIED = _CFG["output"]
DECISIONS = _CFG["decisions"]
SUMMARY = _CFG["masked_summaries"] / "pb_nav_lag_summary.txt"

FAMILY = {"gs": "M", "nomura": "NOMURA", "ms": "MS"}
SHEET_RX = re.compile(r"^(M|NOMURA|MS)\s*_?(\d+)$", re.I)
WINDOW = 7                      # business days either side
MIN_SINGLE = 100                # smaller single amounts match by chance too easily
DATE_FROM, DATE_TO = dt.date(2026, 9, 14), dt.date(2026, 11, 20)
AMOUNT_COL = {"gs": ["NetAmount"], "nomura": ["NetAmount"], "ms": ["Net Amt Settle", "Net Amt Base"]}
FUND_COL = {"gs": ["Fund"], "nomura": ["Fund"], "ms": ["Sub Account Name", "Main Account Name"]}


def col_letter(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def serial_to_date(v: object) -> dt.date | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 40000 < v < 60000 and float(v).is_integer():
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(v))
    return None


def weekdays_between(a: dt.date, b: dt.date) -> int:
    """Signed number of weekdays from a to b."""
    if a == b:
        return 0
    sign = 1 if b > a else -1
    lo, hi = (a, b) if b > a else (b, a)
    n, d = 0, lo
    while d < hi:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return sign * n


def extract(workbook: Path) -> int:
    import win32com.client as wc
    xl = wc.DispatchEx("Excel.Application")
    wb = None
    out_rows: list[list[object]] = []
    sheets_read = 0
    try:
        xl.Visible = False
        xl.DisplayAlerts = False
        xl.AutomationSecurity = 3
        xl.EnableEvents = False
        xl.AskToUpdateLinks = False
        wb = xl.Workbooks.Open(str(workbook), UpdateLinks=0, ReadOnly=True, AddToMru=False)
        try:
            xl.Calculation = -4135
        except Exception:  # noqa: BLE001
            pass
        for ws in wb.Worksheets:
            m = SHEET_RX.match(ws.Name.strip())
            if not m:
                continue
            fam, num = m.group(1).upper(), int(m.group(2))
            rng = ws.UsedRange
            r0, c0 = rng.Row, rng.Column
            values, formulas = rng.Value2, rng.Formula
            if not isinstance(values, tuple):
                continue
            bcol = 2 - c0                       # index of column B inside the used range
            if bcol < 0 or bcol >= len(values[0]):
                continue
            first_date = next((i for i, r in enumerate(values) if serial_to_date(r[bcol])), None)
            if first_date is None:
                continue
            headers = {}
            for j in range(len(values[0])):
                parts = [str(values[i][j]).strip() for i in range(first_date) if isinstance(values[i][j], str) and values[i][j].strip()]
                headers[j] = " / ".join(parts)[:120]
            sheets_read += 1
            for i in range(first_date, len(values)):
                d = serial_to_date(values[i][bcol])
                if d is None or not (DATE_FROM <= d <= DATE_TO):
                    continue
                for j in range(bcol + 1, len(values[i])):
                    v, f = values[i][j], formulas[i][j]
                    if not isinstance(v, (int, float)) or isinstance(v, bool) or not v:
                        continue
                    typed = not (isinstance(f, str) and f.startswith("=")) or not re.search(r"[A-Za-z]", f)
                    if typed:
                        out_rows.append([fam, num, d.isoformat(), col_letter(c0 + j), headers[j], repr(float(v))])
    finally:
        try:
            if wb is not None:
                wb.Close(SaveChanges=False)
        finally:
            xl.Quit()
    ENTRIES.parent.mkdir(parents=True, exist_ok=True)
    with open(ENTRIES, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["family", "sheet_no", "date", "column", "header", "value"])
        w.writerows(out_rows)
    print(f"ledger sheets read: {sheets_read}; typed entries saved: {len(out_rows)}")
    return 0


def fund_number(text: str) -> int | None:
    runs = re.findall(r"\d+", text or "")
    return int(runs[0]) if runs else None


def to_amount(v: str) -> float:
    try:
        return float((v or "").replace(",", ""))
    except ValueError:
        return 0.0


def wd_index(d: dt.date) -> int:
    """Number of weekdays up to and including d; differences give weekday lags."""
    w, r = divmod(d.toordinal() - 1, 7)
    return w * 5 + min(r + 1, 5)


def label_reader(pb: str, header: list[str]):
    """Return a function giving the catalogue label of a classified row (same as classify_pb)."""
    from classify_pb import _nomura_activity, _shape, col, key, norm
    keys = [key(h) for h in header]
    if pb in ("gs", "nomura"):
        c_sec, c_act = col(keys, "tradenontrade"), col(keys, "activity")
        act = _shape if pb == "gs" else _nomura_activity
        return lambda r: (_shape(norm(r[c_sec])), act(norm(r[c_act])))
    c_act = col(keys, "activity")
    c_pt = keys.index("producttype") if "producttype" in keys else col(keys, "producttype")
    c_pd = col(keys, "producttypedesc")
    trio = None
    for hname in keys:
        if hname[-1:].isdigit():
            same = [k for k, other in enumerate(keys) if other[:-1] == hname[:-1] and other[-1:].isdigit()]
            if len(same) == 3:
                trio = same
                break
    if trio is None:
        return lambda r: None

    def ms(r: list[str]):
        flag = [k for k in trio if norm(r[k]).upper() in ("TRADE", "JOURNAL")]
        if len(flag) != 1:
            return None
        c1, c2 = [k for k in trio if k != flag[0]]
        v = [norm(r[i]) for i in (c_act, c1, c2, flag[0], c_pt, c_pd)]
        a = "<security text>" if v[1].upper() == "CORPORATE ACTIONS" == v[2].upper() else _shape(v[0])
        return (a, *v[1:])
    return ms


def match(folder: Path) -> int:
    from classify_pb import key as hkey
    from extract_structure import Masker, load_allowlist, load_key, safety_scan
    allow = load_allowlist()
    masker = Masker(load_key(), allow)

    # typed ledger entries, same account only: (family, sheet_no, rounded amount) -> [(wd, column, header, value)]
    ledger = defaultdict(list)
    lo = hi = None
    with open(ENTRIES, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            v = float(r["value"])
            d = dt.date.fromisoformat(r["date"])
            lo, hi = min(lo or d, d), max(hi or d, d)
            ledger[(r["family"], int(r["sheet_no"]), round(abs(v)))].append((wd_index(d), r["column"], r["header"], v))

    stats = defaultdict(Counter)        # (pb, reason) -> counters
    lags, cols, sign = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    years = defaultdict(Counter)        # (pb, reason) -> year tested / matched
    line = defaultdict(lambda: {"tested": 0, "matched": 0, "cols": Counter(), "lags": Counter()})   # (pb, label)

    def find(fam: str, fund: int, amt: float, day_wd: int):
        best = None
        for k in (round(abs(amt)) - 1, round(abs(amt)), round(abs(amt)) + 1):
            for c in ledger.get((fam, fund, k), ()):
                if abs(abs(c[3]) - abs(amt)) <= 1.0 and abs(c[0] - day_wd) <= WINDOW:
                    if best is None or abs(c[0] - day_wd) < abs(best[0] - day_wd):
                        best = c
        return best

    for pb, fam in FAMILY.items():
        left = defaultdict(list)        # (fund, day, reason, label) -> amounts
        for path in sorted(folder.glob(f"{pb}_*_misc.csv")):
            with open(path, encoding="utf-8-sig", newline="") as fh:
                rd = csv.reader(fh)
                header = next(rd, None)
                if not header:
                    continue
                hk = [hkey(h) for h in header]
                i_date, i_reason = header.index("date_folder"), header.index("misc_reason")
                i_amt = [hk.index(hkey(c)) for c in AMOUNT_COL[pb] if hkey(c) in hk]
                i_fund = [hk.index(hkey(c)) for c in FUND_COL[pb] if hkey(c) in hk]
                try:
                    label_of = label_reader(pb, header)
                except Exception:  # noqa: BLE001
                    label_of = lambda r: None  # noqa: E731
                for r in rd:
                    r = r + [""] * (len(header) - len(r))
                    reason = r[i_reason]
                    key = (pb, reason)
                    label = label_of(r)
                    amt = next((to_amount(r[i]) for i in i_amt if to_amount(r[i])), 0.0)
                    fund = next((fund_number(r[i]) for i in i_fund if r[i]), None)
                    stats[key]["rows"] += 1
                    if not amt or not re.fullmatch(r"\d{8}", r[i_date] or ""):
                        stats[key]["no amount or no date"] += 1
                        continue
                    day = dt.datetime.strptime(r[i_date], "%Y%m%d").date()
                    if fund is None or not (lo <= day <= hi):
                        stats[key]["no account number, or date outside the ledger dates"] += 1
                        continue
                    stats[key]["tested"] += 1
                    years[key][(day.year, "tested")] += 1
                    line[(pb, label)]["tested"] += 1
                    day_wd = wd_index(day)
                    best = find(fam, fund, amt, day_wd) if round(abs(amt)) >= MIN_SINGLE else None
                    if best is None:
                        left[(fund, day, reason, label)].append(amt)
                        continue
                    stats[key]["matched one for one"] += 1
                    years[key][(day.year, "matched")] += 1
                    lags[key][best[0] - day_wd] += 1
                    cols[key][f"{best[1]}: {masker.text(best[2], 70)}"] += 1
                    sign[key]["same sign" if (best[3] > 0) == (amt > 0) else "opposite sign"] += 1
                    ln = line[(pb, label)]
                    ln["matched"] += 1
                    ln["cols"][f"{best[1]}: {best[2]}"] += 1
                    ln["lags"][best[0] - day_wd] += 1
        for (fund, day, reason, label), amts in left.items():
            key = (pb, reason)
            total = sum(amts)
            hit = None
            if (len(amts) > 1 or abs(amts[0]) < MIN_SINGLE) and abs(total) >= MIN_SINGLE:
                hit = find(fam, fund, total, wd_index(day))
            if hit:
                stats[key]["matched as a daily net (rows)"] += len(amts)
                stats[key]["matched as a daily net (groups)"] += 1
                years[key][(day.year, "matched")] += len(amts)
                lags[key][hit[0] - wd_index(day)] += len(amts)
                cols[key][f"{hit[1]}: {masker.text(hit[2], 70)} (net)"] += len(amts)
                ln = line[(pb, label)]
                ln["matched"] += len(amts)
                ln["cols"][f"{hit[1]}: {hit[2]} (daily net)"] += len(amts)
                ln["lags"][hit[0] - wd_index(day)] += len(amts)
            else:
                stats[key]["not matched"] += len(amts)

    # ---- local workbook for the reviewer: the catalogue decisions with what the ledger matching found
    n_lines = 0
    if DECISIONS.exists():
        import openpyxl
        book = openpyxl.Workbook()
        ws = book.active
        ws.title = "nav column suggestions"
        ws.append(["pb", "label", "class", "misc reason", "rows", "decision", "rows tested against ledger", "rows matched",
                   "matched %", "ledger column 1", "share of matched 1", "ledger column 2", "share of matched 2",
                   "ledger column 3", "share of matched 3", "most common lag (weekdays)", "share at that lag",
                   "lag range seen", "CONFIRMED NAV column", "notes"])
        with open(DECISIONS, encoding="utf-8-sig", newline="") as fh:
            for d in csv.DictReader(fh):
                ln = line.get((d["pb"], tuple(d["label"].split("|"))))
                row = [d["pb"], d["label"], d["class"], d["misc_reason"], int(d["rows"] or 0), d["decision_text"]]
                if ln and ln["tested"]:
                    m = ln["matched"]
                    top = ln["cols"].most_common(3)
                    row += [ln["tested"], m, round(100 * m / ln["tested"], 1)]
                    for i in range(3):
                        row += [top[i][0], round(100 * top[i][1] / m, 1)] if i < len(top) else ["", ""]
                    if m:
                        lag, n = ln["lags"].most_common(1)[0]
                        row += [lag, round(100 * n / m, 1), f"{min(ln['lags'])} to {max(ln['lags'])}"]
                    else:
                        row += ["", "", ""]
                else:
                    row += [""] * 12
                ws.append(row + ["", ""])
                n_lines += 1
        ws.freeze_panes = "A2"
        target = folder / "nav_column_suggestions.xlsx"
        try:
            book.save(target)
        except PermissionError:
            target = folder / f"nav_column_suggestions_{dt.datetime.now():%Y%m%d_%H%M%S}.xlsx"
            book.save(target)
        print(f"suggestions workbook: {paths.show(target)} ({n_lines} lines)")

    L = ["# PB MISC ITEMS VS NAV LEDGER (counts only)", "",
         f"window +/-{WINDOW} weekdays; lag = ledger row date minus PB file date; negative = ledger earlier",
         f"same account only (PB fund number = ledger sheet number); single rows under {MIN_SINGLE} in amount are only tested as a daily net",
         f"ledger dates held: {lo:%d %b %Y} to {hi:%d %b %Y}", ""]
    for key in sorted(stats):
        pb, reason = key
        L.append(f"## {pb} | {reason}")
        for k, n in stats[key].items():
            L.append(f"  {n} | {k}")
        ys = sorted({y for y, _ in years[key]})
        if ys:
            L.append("  matched of tested by year: " + ", ".join(
                f"{y}: {years[key][(y, 'matched')]}/{years[key][(y, 'tested')]}" for y in ys))
        if lags[key]:
            L.append("  lag in weekdays: " + ", ".join(f"{k:+d}: {n}" for k, n in sorted(lags[key].items())))
            if sign[key]:
                L.append("  sign: " + ", ".join(f"{k}: {n}" for k, n in sign[key].items()))
            L.append("  ledger column:")
            for k, n in cols[key].most_common(8):
                L.append(f"      {n}x {k}")
        L.append("")
    own = set(re.findall(r"[a-z]+", Path(__file__).read_text(encoding="utf-8").lower()))
    own |= set(re.findall(r"[a-z]+", (HERE / "classify_pb.py").read_text(encoding="utf-8").lower()))
    bad = safety_scan(L, allow | own)
    if bad:
        print(f"REFUSED: {bad} item(s) failed the output scan; nothing written")
        return 3
    summary = SUMMARY.with_name(f"pb_nav_lag_summary_{folder.name}.txt") if folder != CLASSIFIED else SUMMARY
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.write_text("\n".join(L) + "\n", encoding="ascii")
    print(f"written: {paths.show(summary)} ({len(L)} lines)")
    return 0


def main() -> int:
    try:
        if len(sys.argv) in (3, 5) and sys.argv[1] == "extract":
            global DATE_FROM, DATE_TO
            if len(sys.argv) == 5:
                DATE_FROM, DATE_TO = (dt.date.fromisoformat(v) for v in sys.argv[3:5])
            return extract(Path(sys.argv[2]).resolve())
        if len(sys.argv) in (2, 3) and sys.argv[1] == "match":
            return match(Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else CLASSIFIED)
        print(__doc__)
        return 2
    except Exception as exc:  # noqa: BLE001
        tb = traceback.extract_tb(exc.__traceback__)
        mine = [f for f in tb if f.filename == __file__] or tb
        print(f"ERROR: {type(exc).__name__} at line {mine[-1].lineno}")
        return 4


if __name__ == "__main__":
    sys.exit(main())
