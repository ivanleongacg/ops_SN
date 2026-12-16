"""Load the plain tabular S_N source files (csv, and one sheet of a workbook) into sn_raw.

Each source below names where its files are in private_data, how the business date is read from the
file name, where the header row is, and which bucket folder and raw table it goes to.
When a date has more than one file, the last one by name is loaded and the count is reported.

usage:
  python tools/load/load_files.py --list
  python tools/load/load_files.py margin_result 2026-10-01              show what would be loaded
  python tools/load/load_files.py margin_result 2026-10-01 2026-10-30 --load
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pb_filter"))
import sn_load  # noqa: E402
import pb_io    # noqa: E402

PD = sn_load.ROOT / "private_data"
D8 = r"(20\d{2})(\d{2})(\d{2})"
DASH = r"(20\d{2})-(\d{2})-(\d{2})"

# key: folder, file glob, date pattern in the file name, header row (0-based), sheet (None = first/csv),
#      bucket source folder, raw table, dated (False = one file, loaded under the date in its name)
SOURCES = {
    "margin_result": dict(folder="input/MarginResult", glob="MarginResult_*.csv", date=D8, header=2, sheet=None,
                          source="ops/margin_result", table="raw_margin_result"),
    # FX rates to JPY, copied from the existing bucket gs://fx_rate_for_jpy (one small file per day)
    "fx_rate": dict(folder="fx_bucket", glob="fx_*.csv", date=D8, header=0, sheet=None,
                    source="fx/rate_jpy", table="raw_fx_rate"),
    "nomura_futures_summary": dict(folder="position_futures/nomura", glob="*.CSV", date=DASH, header=0, sheet=None,
                                   source="pb/nomura/futures_summary", table="raw_pb_fut_summary_nomura"),
    "gs_futures_journal": dict(folder="position_futures", glob="Journal Entry Default View_*.csv", date=D8, header=0,
                               sheet=None, source="pb/gs/futures_journal", table="raw_pb_fut_journal_gs"),
    "custodian_account_mapping": dict(folder="position_futures", glob="Custodian_Account_Mapping_*.csv", date=D8,
                                      header=0, sheet=None, source="ref/custodian_account_mapping",
                                      table="raw_enf_custodian_account"),
    # xc's offline results for October 2026: the figures the views must reproduce (dataset sn_chk)
    **{f"xc_{k.lower()}": dict(folder=f"input/{k}", glob=f"{k}_*.csv", date=DASH, header=0, sheet=None,
                               source=f"expected/xc/{k.lower()}", table=f"expected_xc_{k.lower()}", dataset="sn_chk")
       for k in ("cashPos", "cashTrades", "cfdPnl", "futPnl", "optPnl")},
    # xc's ledger results: one json per account per date, written by pandas as {row label: {column: value}}
    "xc_futures_ledger": dict(folder="position_futures/processed", glob="*_*.json", date=DASH, reader="json_index",
                              all_files=True, source="expected/xc/futures_ledger", table="expected_xc_futures_ledger",
                              dataset="sn_chk"),
    "xc_equity_ledger": dict(folder="position_equity/processed", glob="*_*.json", date=DASH, reader="json_index",
                             all_files=True, source="expected/xc/equity_ledger", table="expected_xc_equity_ledger",
                             dataset="sn_chk"),
    # inputs xc prepared by hand or took from the NAV workbook: one file each, no date in the name.
    # They go to sn_input under the date the file was last changed.
    **{f"in_{k}": dict(folder="position_equity", glob=f"{k}.csv", static=True, header=0, sheet=None,
                       source=f"input/xc_{k}", table=f"in_xc_{k}", dataset="sn_input")
       for k in ("cash_start", "div", "interest", "lending", "lending_cash", "fx")},
    **{f"in_{k}": dict(folder="position_futures", glob=f"{k}.xlsx", static=True, header=0, sheet="Sheet1",
                       source=f"input/xc_{k}", table=f"in_xc_{k}", dataset="sn_input")
       for k in ("futures_start", "futures_adjustments", "futures_statement")},
    # one sheet laid out sideways: header rows custodian / fund / asset_type, then one row of values per date
    "lending_fee": dict(folder="lending_fee", glob="*/lending_fee_*.xlsx", date=D8, reader="lending_pivot",
                        exclude=r"(?i)backup|_old", source="ops/lending_fee", table="raw_lending_fee"),
}


def read_lending_pivot(path: Path) -> tuple[list[str], list[list]]:
    """Turn the sideways lending fee sheet into one row per date x custodian x fund x asset type."""
    rows = pb_io.read_tables(path)[0][1]
    labels = [str(r[0]).strip().lower() if r and r[0] is not None else "" for r in rows]
    want = ["custodian", "fund", "asset_type"]
    if labels[:3] != want or len(rows) < 5:
        raise ValueError("lending fee sheet does not have the expected custodian / fund / asset_type header rows")
    first_data = labels.index("valuation_date") + 1 if "valuation_date" in labels else 3
    width = max(len(r) for r in rows)
    head = []
    for i in range(3):                       # merged header cells: carry the last value to the right
        last, filled = None, []
        for c in list(rows[i][1:]) + [None] * (width - len(rows[i])):
            last = c if c not in (None, "") else last
            filled.append(last)
        head.append(filled)
    out = []
    for r in rows[first_data:]:
        if not r or r[0] in (None, ""):
            continue
        when = r[0].isoformat() if isinstance(r[0], (dt.date, dt.datetime)) else str(r[0])
        for j, v in enumerate(r[1:]):
            out.append([when] + [sn_load.as_text(head[i][j]) for i in range(3)] + [sn_load.as_text(v)])
    return ["valuation_date", "custodian", "fund", "asset_type", "lending_fee"], out


def read_json_index(path: Path) -> list[dict]:
    """pandas to_dict('index') output -> one dict per row label; the account comes from the file name."""
    import json
    data = json.loads(path.read_text(encoding="utf-8"))
    acct = path.name.rsplit("_", 1)[0]
    out = []
    for label, rec in data.items():
        row = {"file_account": acct, "row_label": str(label)}
        row.update({str(k): v for k, v in (rec.items() if isinstance(rec, dict) else [("value", rec)])})
        out.append(row)
    return out


def files_by_date(cfg: dict) -> dict[dt.date, list[Path]]:
    out: dict[dt.date, list[Path]] = {}
    if cfg.get("static"):
        return {dt.date.fromtimestamp(p.stat().st_mtime): [p] for p in sorted((PD / cfg["folder"]).glob(cfg["glob"]))[-1:]}
    rx = re.compile(cfg["date"])
    for p in sorted((PD / cfg["folder"]).glob(cfg["glob"])):
        m = rx.search(p.name)
        if m and not p.name.startswith("~$") and not (cfg.get("exclude") and re.search(cfg["exclude"], p.name)):
            out.setdefault(dt.date(int(m[1]), int(m[2]), int(m[3])), []).append(p)
    return out


def read_file(path: Path, cfg: dict) -> tuple[list[str], list[list]]:
    if cfg.get("reader") == "lending_pivot":
        return read_lending_pivot(path)
    tables = pb_io.read_tables(path, {cfg["sheet"]} if cfg["sheet"] else None)
    rows = tables[0][1]
    h = cfg["header"]
    header = [str(c).strip() if c not in (None, "") else "" for c in rows[h]]
    width = max(len(header), max((len(r) for r in rows[h + 1:]), default=0))
    header += [""] * (width - len(header))
    cols = sn_load.unique_columns([c or f"col_{i + 1}" for i, c in enumerate(header)])
    body = []
    for r in rows[h + 1:]:
        vals = [sn_load.as_text(v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v) for v in r]
        vals = [v.strip() if isinstance(v, str) and v.strip() else None for v in vals] + [None] * (width - len(r))
        if any(v is not None for v in vals):
            body.append(vals)
    return cols, body


def main() -> int:
    ap = argparse.ArgumentParser(description="Load plain tabular source files into sn_raw.")
    ap.add_argument("source", nargs="?", choices=list(SOURCES))
    ap.add_argument("date_from", nargs="?")
    ap.add_argument("date_to", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--load", action="store_true", help="upload and load; without it nothing leaves this PC")
    a = ap.parse_args()
    if a.list or not a.source:
        for k, cfg in SOURCES.items():
            fb = files_by_date(cfg)
            ds = sorted(fb)
            print(f"{k:<28} {len(ds):>3} dates  {ds[0] if ds else '-'} to {ds[-1] if ds else '-'}  -> {cfg['table']}")
        return 0
    cfg = SOURCES[a.source]
    fb = files_by_date(cfg)
    d0 = dt.date.fromisoformat(a.date_from) if a.date_from else min(fb)
    d1 = dt.date.fromisoformat(a.date_to) if a.date_to else (d0 if a.date_from else max(fb))
    ok = True
    shown = False
    ds = cfg.get("dataset", sn_load.RAW_DATASET)
    for day in sorted(d for d in fb if d0 <= d <= d1):
        if cfg.get("all_files"):                 # every file of the date belongs to the table
            recs = [(p, read_json_index(p)) for p in fb[day]]
            keys = list(dict.fromkeys(k for _, rr in recs for r in rr for k in r))
            cols = sn_load.unique_columns(keys)
            parts = [(p, [[sn_load.as_text(r.get(k)) for k in keys] for r in rr]) for p, rr in recs]
            total = sum(len(rr) for _, rr in parts)
            if a.load:
                ok = sn_load.load_parts(cfg["table"], cfg["source"], day, parts, cols, ds) == total and ok
            elif not shown:
                sn_load.describe(cfg["table"], cfg["source"], day, fb[day][0], cols, total, ds)
                shown = True
            else:
                print(f"{day}: {total} rows from {len(parts)} files, {len(cols)} columns")
            continue
        path = fb[day][-1]
        extra = f" ({len(fb[day])} files for the date, last one used)" if len(fb[day]) > 1 else ""
        cols, rows = read_file(path, cfg)
        if a.load:
            ok = sn_load.load_rows(cfg["table"], cfg["source"], day, path, cols, rows, ds) == len(rows) and ok
            if extra:
                print("   " + extra.strip())
        elif not shown:
            sn_load.describe(cfg["table"], cfg["source"], day, path, cols, len(rows), ds)
            shown = True
        else:
            print(f"{day}: {len(rows)} rows, {len(cols)} columns{extra}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
