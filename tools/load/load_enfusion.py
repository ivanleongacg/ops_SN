"""Load the Enfusion API pulls (positions, P&L, trades) into sn_raw.

Reads the json files that tools/enfusion/pull_reports.py saved under
private_data/enfusion_reports/pulled, takes the latest pull for each report and date, and loads it.
Each json cell {"value": .., "currency": ..} becomes columns <field> and <field>__currency.

usage:
  python tools/load/load_enfusion.py positions 2026-10-01            show what would be loaded
  python tools/load/load_enfusion.py positions 2026-10-01 --load     upload and load that date
  python tools/load/load_enfusion.py all 2026-10-01 2026-10-30 --load   every report, a date range
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sn_load  # noqa: E402

PULLED = sn_load.ROOT / "private_data" / "enfusion_reports" / "pulled"
REPORTS = {   # key: (pulled file stem, bucket source folder, raw table)
    "positions": ("EOD_Daily_Pos_Dev", "enfusion/positions", "raw_enf_position"),
    "pnl": ("EOD_Daily_PnL_Dev", "enfusion/pnl", "raw_enf_pnl"),
    "trades": ("EOD_Trades_Ops_Dev", "enfusion/trades", "raw_enf_trade"),
}


def read_pull(path: Path) -> tuple[list[str], list[list]]:
    rows = json.loads(path.read_text(encoding="utf-8-sig")).get("rows") or []
    flat = []
    names: dict[str, int] = {}
    for r in rows:
        f = {}
        for k, v in r.items():
            for sk, sv in (v.items() if isinstance(v, dict) else [("value", v)]):
                f[k if sk == "value" else f"{k}__{sk}"] = sv
        flat.append(f)
        for k in f:
            names.setdefault(k, len(names))
    keys = list(names)
    cols = sn_load.unique_columns(keys)
    return cols, [[sn_load.as_text(f.get(k)) for k in keys] for f in flat]


def run(report: str, day: dt.date, load: bool) -> bool:
    stem, source, table = REPORTS[report]
    files = sorted(PULLED.glob(f"{stem}_{day:%Y%m%d}_*.json"))
    if not files:
        print(f"{report} {day}: no pulled file")
        return False
    cols, rows = read_pull(files[-1])
    if load:
        return sn_load.load_rows(table, source, day, files[-1], cols, rows) == len(rows)
    sn_load.describe(table, source, day, files[-1], cols, len(rows))
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="Load Enfusion pulls into sn_raw.")
    ap.add_argument("report", choices=[*REPORTS, "all"])
    ap.add_argument("date_from")
    ap.add_argument("date_to", nargs="?")
    ap.add_argument("--load", action="store_true", help="upload and load; without it nothing leaves this PC")
    a = ap.parse_args()
    d0 = dt.date.fromisoformat(a.date_from)
    d1 = dt.date.fromisoformat(a.date_to) if a.date_to else d0
    ok = True
    day = d0
    while day <= d1:
        if day.weekday() < 5:
            for rep in (REPORTS if a.report == "all" else [a.report]):
                ok = run(rep, day, a.load) and ok
        day += dt.timedelta(1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
