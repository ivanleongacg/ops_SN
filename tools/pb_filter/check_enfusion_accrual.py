"""Does the Enfusion dividend cash flow report reproduce the dividend columns of the NAV ledger? Local only.

    python tools/pb_filter/check_enfusion_accrual.py <report.xlsx> <as-of date of the ledger extract, ISO>

Needs private_data/lookup/ledger_divcols.csv (extract_ledger_divcols.py). Prints counts only.
Columns by position: 2 account, 3 custodian account, 5 type, 6 event (ex) date, 7 settle date,
13 amount, 14 amount in base currency, 15 currency.
"""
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
from match_nav_lag import fund_number, wd_index  # noqa: E402
from pb_io import read_tables  # noqa: E402


def as_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, (int, float)) and 40000 < v < 60000:
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(v))
    return None


def main() -> int:
    from extract_structure import Masker, load_allowlist, load_key
    mk = Masker(load_key(), load_allowlist())
    D = dt.date.fromisoformat(sys.argv[2])
    rows = next(iter(dict(read_tables(Path(sys.argv[1]).resolve())).values()))
    led = defaultdict(list)             # sheet_no -> [(family, column, date, value)]
    for r in csv.DictReader(open(ROOT / "private_data" / "lookup" / "ledger_divcols.csv", encoding="utf-8-sig")):
        led[int(r["sheet_no"])].append((r["family"], r["column"], dt.date.fromisoformat(r["date"]), float(r["value"])))

    stock = defaultdict(lambda: defaultdict(float))   # (acct no, custodian shape) -> measure -> amount
    flow = defaultdict(lambda: defaultdict(float))    # (acct no, custodian shape, ex-date) -> measure -> amount
    kinds = Counter()
    for r in rows[1:]:
        if len(r) < 15 or not isinstance(r[1], str) or not r[1].strip():
            continue
        e, s, kind = as_date(r[5]), as_date(r[6]), str(r[4]).strip()
        if not e or not s or not isinstance(r[13], (int, float)):
            kinds["skipped"] += 1
            continue
        f = fund_number(r[1])
        shape = mk.text(re.sub(r"\d+", "#", str(r[2])), 30)
        side = "tax" if "Tax" in kind else "recv" if r[13] > 0 else "pay"
        kinds[(kind, side)] += 1
        for base, amt in (("base", r[13]), ("jpy only", r[12] if str(r[14]).strip() == "JPY" else 0)):
            for key in ((f, "all custodians"), (f, shape)):
                if e <= D < s:
                    stock[key][(base, side)] += amt
                if e <= D:
                    flow[key + (e,)][(base, side)] += amt

    def variants(m):
        for base in ("base", "jpy only"):
            rc, tx, py = m.get((base, "recv"), 0), m.get((base, "tax"), 0), m.get((base, "pay"), 0)
            yield f"{base}: receivable gross", rc
            yield f"{base}: receivable net of tax", rc + tx
            yield f"{base}: payable", py
            yield f"{base}: receivable net of tax, less payable", rc + tx + py

    def run(groups, want_date, label, window=0):
        res = Counter()
        for key, m in groups.items():
            f, cust = key[0], key[1]
            if f is None:
                continue
            res[(cust, "groups tested")] += 1
            seen = set()
            for name, amt in variants(m):
                if abs(amt) < 100:
                    continue
                for fam, col, d, v in led.get(f, ()):
                    lag = wd_index(d) - wd_index(want_date(key))
                    if abs(lag) <= window and abs(abs(v) - abs(amt)) <= max(2.0, abs(amt) * 0.0005):
                        k = (cust, name, f"{fam} {col}", f"lag {lag:+d}" if window else "")
                        if k not in seen:
                            seen.add(k)
                            res[k] += 1
        print(label)
        for k, n in sorted(res.items(), key=lambda kv: (kv[0][0], -kv[1])):
            print("   ", n, "|", " | ".join(x for x in k if x))

    print("rows by type and side:", sorted(kinds.items(), key=str))
    run(stock, lambda k: D, f"A. open flows at {D:%d %b %Y} (ex-date on or before, settle after) vs ledger value on that row:")
    run(flow, lambda k: k[2], "B. flows by ex-date vs ledger value within 2 weekdays of the ex-date:", window=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
