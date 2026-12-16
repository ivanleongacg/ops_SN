"""Check whether GS closes futures lots oldest-first (FIFO). Prints counts only.

For each purchase-and-sales block (one contract, one account, one statement), the lots closed on the
side that was already open are compared with the lots of that side still open afterwards (open
positions of the same statement). FIFO holds when no remaining lot is older than a closed one.
"""
import sys, pandas as pd
d = sys.argv[1]
l = pd.read_csv(f"{d}/gs_lots.csv")
ps = l[l.section == "purchase_sales"]; op = l[l.section == "open_positions"]
ok = viol = undecided = 0
for (f, a, c), g in ps.groupby(["file", "account", "contract"]):
    st = g.statement_date.iloc[0]
    rem = op[(op.file == f) & (op.account == a) & (op.contract == c)]
    if rem.empty or g.side.isna().any():
        undecided += 1; continue
    # the side carried over from earlier days is the one with lots traded before the statement date
    old = g[g.trade_date < st]
    if old.empty or old.side.nunique() != 1:
        undecided += 1; continue
    side = old.side.iloc[0]
    closed = g[g.side == side].trade_date.max(); left = rem[rem.side == side].trade_date.min()
    if pd.isna(left): undecided += 1
    elif left >= closed: ok += 1
    else: viol += 1
print(f"P&S blocks with lots still open afterwards: FIFO consistent {ok} | not FIFO {viol} | undecided {undecided}")
both = op.groupby(["file", "account", "contract"]).side.nunique()
print("open-position contract lines holding long AND short lots at once:", int((both > 1).sum()), "of", len(both))
