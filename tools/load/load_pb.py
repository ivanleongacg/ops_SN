"""Load the PB daily activity files (GS, MS, Nomura) into sn_raw, already classified.

The task 2 classifier (tools/pb_filter/classify_pb.py) reads each broker's own layout and writes one
csv per PB with every activity row plus its class, misc reason and NAV ledger column. This loader
takes those csv files, so each raw row carries both the broker's columns and the classification:

    sn_raw.raw_pb_activity_gs / _ms / _nomura
    business_date = the dated folder the PB file was delivered in (not the trade date)

The broker files themselves are uploaded unchanged to landing/pb/<pb>/activity/dt=<date>/.

Run the classifier first:
  python tools/pb_filter/classify_pb.py --src private_data/pb --out out/pb_classified_sn --tag _sn_load
then:
  python tools/load/load_pb.py                          show what would be loaded
  python tools/load/load_pb.py 2026-10-01 2026-11-03 --load
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sn_load  # noqa: E402

CLASSIFIED = sn_load.ROOT / "out" / "pb_classified_sn"
PB_SRC = sn_load.ROOT / "private_data" / "pb"
PBS = {"gs": "raw_pb_activity_gs", "ms": "raw_pb_activity_ms", "nomura": "raw_pb_activity_nomura"}


def read_pb(pb: str):
    """-> columns, {date: {source file: [rows]}} from the classifier's <pb>_*_all.csv files."""
    files = sorted(CLASSIFIED.glob(f"{pb}_*_all.csv"))
    headers, data = [], {}
    for f in files:
        with open(f, newline="", encoding="utf-8-sig") as fh:
            rd = csv.reader(fh)
            header = next(rd)
            headers.append(header)
            i_day, i_src = header.index("date_folder"), header.index("source_file")
            for r in rd:
                try:
                    day = dt.datetime.strptime(r[i_day], "%Y%m%d").date()
                except ValueError:
                    continue
                data.setdefault(day, {}).setdefault(r[i_src], []).append((len(headers) - 1, r))
    keys = list(dict.fromkeys(h for header in headers for h in header))
    pos = [{h: i for i, h in enumerate(header)} for header in headers]
    cols = sn_load.unique_columns(keys)
    out = {}
    for day, by_src in data.items():
        out[day] = {src: [[(r[pos[k][h]].strip() or None) if h in pos[k] and pos[k][h] < len(r) else None for h in keys]
                          for k, r in rows] for src, rows in by_src.items()}
    return cols, out


def main() -> int:
    ap = argparse.ArgumentParser(description="Load classified PB daily activity into sn_raw.")
    ap.add_argument("date_from", nargs="?")
    ap.add_argument("date_to", nargs="?")
    ap.add_argument("--pb", choices=list(PBS))
    ap.add_argument("--load", action="store_true", help="upload and load; without it nothing leaves this PC")
    a = ap.parse_args()
    ok = True
    for pb, table in PBS.items():
        if a.pb and pb != a.pb:
            continue
        cols, data = read_pb(pb)
        days = sorted(data)
        if not days:
            print(f"{pb}: no classified rows; run the classifier first")
            ok = False
            continue
        d0 = dt.date.fromisoformat(a.date_from) if a.date_from else days[0]
        d1 = dt.date.fromisoformat(a.date_to) if a.date_to else (d0 if a.date_from else days[-1])
        days = [d for d in days if d0 <= d <= d1]
        source = f"pb/{pb}/activity"
        if not a.load:
            first = days[0]
            sn_load.describe(table, source, first, PB_SRC, cols, sum(len(v) for v in data[first].values()))
            print(f"{pb}: {len(days)} dates {days[0]} to {days[-1]}, "
                  f"{sum(len(v) for d in days for v in data[d].values())} rows, "
                  f"{sum(len(data[d]) for d in days)} broker files")
            continue
        for day in days:
            parts = []
            for src, rows in data[day].items():
                path = PB_SRC / src
                if not path.is_file():
                    print(f"{pb} {day}: a broker file named by the classifier is not in private_data/pb; skipped")
                    ok = False
                    continue
                parts.append((path, rows))
            if parts:
                total = sum(len(r) for _, r in parts)
                ok = sn_load.load_parts(table, source, day, parts, cols) == total and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
