"""Compare the Enfusion dividend and interest cash flow report with the NAV ledger and the PB misc rows.
Runs locally only; writes counts to out/sanitised/enfusion_divint_check.txt (text masked).

    python tools/pb_filter/check_enfusion_divint.py <report.csv> [folder of *_misc.csv]

Columns are taken by position: 2 account, 3 custodian account, 5 type, 6 event date, 7 settle date,
9 transaction type, 13 amount (currency prefix + number), 15 currency.
"""

from __future__ import annotations

import csv
import datetime as dt
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
sys.path.insert(0, str(HERE))
from match_nav_lag import AMOUNT_COL, ENTRIES, FAMILY, FUND_COL, WINDOW, fund_number, to_amount, wd_index  # noqa: E402

OUT = ROOT / "out" / "sanitised" / "enfusion_divint_check.txt"
DIV_REASONS = ("dividend", "cash payment on a position (dividend or corporate action)")


def parse_date(v: str) -> dt.date | None:
    """Dates are month/day/2-digit year. A spreadsheet program has turned some of them into
    yyyy/mm/dd by reading month/day/year as year/month/day; those are turned back."""
    p = [int(x) for x in re.findall(r"\d+", (v or "").split(" ")[0])]
    if len(p) != 3:
        return None
    if p[0] > 1999:
        p = [p[0] - 2000, p[1], p[2]]
    try:
        return dt.date(2000 + p[2] % 100, p[0], p[1])
    except ValueError:
        return None


def parse_amount(v: str) -> float | None:
    m = re.fullmatch(r"\(?-?[A-Za-z$ ]*(-?[\d,]*\.?\d+)\)?", (v or "").strip())
    if not m:
        return None
    x = float(m.group(1).replace(",", ""))
    return -x if v.strip().startswith(("-", "(")) else x


def main() -> int:
    from classify_pb import key as hkey
    from extract_structure import Masker, load_allowlist, load_key, safety_scan
    allow = load_allowlist()
    masker = Masker(load_key(), allow)
    report = Path(sys.argv[1]).resolve()
    folder = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT / "out" / "pb_classified" / "history_v2"

    rows = []
    stat = Counter()
    with open(report, encoding="utf-8-sig", newline="") as fh:
        rd = csv.reader(fh)
        next(rd)
        for r in rd:
            if len(r) < 15 or not r[1].strip():
                continue
            ev, st, amt = parse_date(r[5]), parse_date(r[6]), parse_amount(r[12])
            kind = (r[4].strip(), r[8].strip(), "amount readable" if amt is not None else "amount not readable")
            stat[kind] += 1
            rows.append((fund_number(r[1]), "swap" if "swap" in r[1].lower() else "cash", r[4].strip(), ev, st, amt, r[14].strip()))
    evs = [r[3] for r in rows if r[3]]
    sts = [r[4] for r in rows if r[4]]

    ledger = defaultdict(list)
    with open(ENTRIES, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            v = float(r["value"])
            ledger[(int(r["sheet_no"]), round(abs(v)))].append(
                (wd_index(dt.date.fromisoformat(r["date"])), r["family"], r["column"], r["header"], v))

    pbrows = defaultdict(list)          # (fund, rounded amount) -> [(wd, pb)]
    lo, hi = min(evs + sts) - dt.timedelta(days=20), max(evs + sts) + dt.timedelta(days=20)
    for pb in FAMILY:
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
                for r in rd:
                    if not r[i_reason].startswith(DIV_REASONS) or not re.fullmatch(r"\d{8}", r[i_date]):
                        continue
                    day = dt.datetime.strptime(r[i_date], "%Y%m%d").date()
                    if not (lo <= day <= hi):
                        continue
                    amt = next((to_amount(r[i]) for i in i_amt if to_amount(r[i])), 0.0)
                    fund = next((fund_number(r[i]) for i in i_fund if r[i]), None)
                    if amt and fund is not None:
                        pbrows[(fund, round(abs(amt)))].append((wd_index(day), pb))

    def near(table, fund, amt, day, extra=0):
        best = None
        for k in (round(abs(amt)) - 1, round(abs(amt)), round(abs(amt)) + 1):
            for c in table.get((fund, k), ()):
                if abs(c[0] - wd_index(day)) <= WINDOW + extra and (best is None or abs(c[0] - wd_index(day)) < abs(best[0] - wd_index(day))):
                    best = c
        return best

    res = defaultdict(Counter)
    lag = defaultdict(Counter)
    cols = defaultdict(Counter)
    for fund, book, kind, ev, st, amt, ccy in rows:
        g = f"{kind} | {book}"
        res[g]["rows"] += 1
        if amt is None or not amt or fund is None or not ev or not st:
            res[g]["not testable (amount not readable, or no account number or date)"] += 1
            continue
        res[g]["tested"] += 1
        for name, table, day in (("ledger near event date", ledger, ev), ("ledger near settle date", ledger, st),
                                 ("PB dividend row near settle date", pbrows, st), ("PB dividend row near event date", pbrows, ev)):
            hit = near(table, fund, amt, day) if abs(amt) >= 100 else None
            if hit:
                res[g][f"matched: {name}"] += 1
                lag[(g, name)][hit[0] - wd_index(day)] += 1
                if table is ledger:
                    cols[(g, name)][f"{hit[1]} {hit[2]}: {masker.text(hit[3], 60)}"] += 1
                else:
                    cols[(g, name)][hit[1]] += 1

    gap = Counter()
    for r in rows:
        if r[3] and r[4]:
            gap[max(-1, min((r[4] - r[3]).days // 30, 6))] += 1

    L = ["# ENFUSION DIVIDEND AND INTEREST CASH FLOWS: CHECK (counts only)", "",
         f"rows: {len(rows)}; event dates {min(evs):%d %b %Y} to {max(evs):%d %b %Y}; settle dates {min(sts):%d %b %Y} to {max(sts):%d %b %Y}",
         "settle date minus event date, in 30-day steps (step: rows): " + ", ".join(f"{k}: {n}" for k, n in sorted(gap.items())), "",
         "## ROWS BY TYPE | TRANSACTION TYPE | AMOUNT"]
    L += [f"  {n} | {masker.text(a, 40)} | {masker.text(b, 30)} | {c}" for (a, b, c), n in sorted(stat.items())]
    L += ["", f"## MATCHING (same account number, amount within 1, +/-{WINDOW} weekdays; amounts under 100 not tested)"]
    for g in sorted(res):
        L.append(f"### {masker.text(g, 60)}")
        L += [f"  {n} | {k}" for k, n in res[g].items()]
        for (gg, name), c in sorted(lag.items()):
            if gg == g:
                L.append(f"  {name}: lag " + ", ".join(f"{k:+d}: {n}" for k, n in sorted(c.items())))
                L += [f"      {n}x {k}" for k, n in cols[(gg, name)].most_common(5)]
        L.append("")
    own = set(re.findall(r"[a-z]+", Path(__file__).read_text(encoding="utf-8").lower()))
    own |= set(re.findall(r"[a-z]+", (HERE / "classify_pb.py").read_text(encoding="utf-8").lower()))
    own |= set(re.findall(r"[a-z]+", (HERE / "match_nav_lag.py").read_text(encoding="utf-8").lower()))
    bad = safety_scan(L, allow | own)
    if bad:
        print(f"REFUSED: {bad} item(s) failed the output scan; nothing written")
        return 3
    OUT.write_text("\n".join(L) + "\n", encoding="ascii")
    print(f"written: {OUT.relative_to(ROOT)} ({len(L)} lines)")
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
