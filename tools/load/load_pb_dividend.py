"""Load the PB dividend reports into sn_raw (one table per report layout).

Source: private_data/pb/<yyyymmdd>_div_int/{GS,MS,Nmr}, the broker reports xc used to build the
dividend figures (see xc's compile_div_gs.py, compile_div_ms.py, compile_div_nomura.py).
Each folder is one snapshot; business_date is the folder date. Several reports run "from inception",
so one snapshot carries the history up to its date.

  python tools/load/load_pb_dividend.py 20261029           describe only
  python tools/load/load_pb_dividend.py 20261029 --load    upload and load
"""
import argparse, datetime as dt, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pb_filter"))
import pb_io      # noqa: E402
import sn_load    # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
GS_SHEET = "Cash Dividends and Interest Pay"
# table: (sub-folder, file pattern, header row (0-based), sheet, bucket folder)
REPORTS = {
    "raw_pb_dividend_gs": ("GS", "SRPB_*.xls", 7, GS_SHEET, "pb/gs/dividend"),
    "raw_pb_dividend_ms_cfd": ("MS", "EQSWAP* - Equity Swap Dividend Extract*.csv", 1, None, "pb/ms/dividend_cfd"),
    "raw_pb_dividend_ms_cash": ("MS", "MAC* - Dividend Income  Expense and Accrual*.csv", 0, None, "pb/ms/dividend_cash"),
    "raw_pb_dividend_nomura_cash": ("Nmr", "ExtractDivPaidDetail*_DLY_*.csv", 1, None, "pb/nomura/dividend_cash"),
    "raw_pb_dividend_nomura_cfd": ("Nmr", "SPB_Dividend_DLY_*.csv", 0, None, "pb/nomura/dividend_cfd"),
}


def gs_excluded() -> set[str]:
    """The two all-account GS files xc leaves out; names are read from xc's script, not kept here."""
    script = ROOT / "private_data" / "pb" / "compile_div_gs.py"
    return set(re.findall(r"'(SRPB_[^']*\.xls)'", script.read_text(encoding="utf-8", errors="ignore"))) if script.exists() else set()


def text(v):
    v = sn_load.as_text(v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v)
    return v.strip() if isinstance(v, str) and v.strip() else None


def read(path: Path, header_row: int, sheet) -> tuple[list[str], list[dict]]:
    rows = pb_io.read_tables(path, {sheet} if sheet else None)[0][1]
    if len(rows) <= header_row:
        return [], []
    cols = sn_load.unique_columns([(str(c).strip() if c not in (None, "") else f"col_{i + 1}") for i, c in enumerate(rows[header_row])])
    extra = {}
    if sheet == GS_SHEET:   # the account is in the banner: a row whose first cell is "Fund:"
        extra["fund_label"] = next((text(r[1]) for r in rows[:header_row] if len(r) > 1 and str(r[0]).strip() == "Fund:"), None)
    out = []
    for r in rows[header_row + 1:]:
        vals = [text(v) for v in r[:len(cols)]]
        if any(v is not None for v in vals):
            out.append({**dict(zip(cols, vals)), **extra})
    return cols + list(extra), out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("folder_date", help="yyyymmdd of the <date>_div_int folder")
    ap.add_argument("--load", action="store_true")
    a = ap.parse_args()
    day = dt.datetime.strptime(a.folder_date, "%Y%m%d").date()
    base = ROOT / "private_data" / "pb" / f"{a.folder_date}_div_int"
    skip, ok = gs_excluded(), True
    for table, (sub, pattern, header_row, sheet, source) in REPORTS.items():
        files = sorted(p for p in (base / sub).iterdir() if p.is_file() and Path(p.name.lower()).match(pattern.lower()) and p.name not in skip)
        cols, parts = [], []
        for p in files:
            c, rows = read(p, header_row, sheet)
            cols += [x for x in c if x not in cols]
            parts.append((p, rows))
        total = sum(len(r) for _, r in parts)
        print(f"{table}: {len(files)} files, {total} rows, {len(cols)} columns")
        if not files or not total:
            continue
        parts = [(p, [[r.get(c) for c in cols] for r in rows]) for p, rows in parts]
        if a.load:
            ok = sn_load.load_parts(table, source, day, parts, cols) == total and ok
        else:
            sn_load.describe(table, source, day, files[0], cols, total)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
