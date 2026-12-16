"""Estimate GS initial margin per contract for non-JPY futures from the parsed statements.

Clean observations: an account/date/currency column that holds exactly one product (one contract
month) -> rate = Initial Margin Requirement / contracts.  Compares netting (|long - short|) with
gross (long + short) where both sides are open.  Writes rate tables; prints rates and counts only.
"""
import os, sys, pandas as pd, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import EXCH  # noqa: E402
d = sys.argv[1]
s = pd.read_csv(f"{d}/gs_summary.csv"); b = pd.read_csv(f"{d}/gs_blocks.csv")
lg = pd.read_csv(f"{d}/gs_parse_log.csv")
keep = set(lg.sort_values("mtime").groupby("statement_date").file.last())   # latest file per statement date
im = s[(s["item"] == "Initial Margin Requirement") & s.file.isin(keep) & (s.column != "Converted Total")]
im = im.assign(ccy=im.column.str.split().str[0])[["statement_date", "account", "ccy", "value"]]
op = b[(b.section == "open_positions") & b.file.isin(keep)].copy()
op["product"] = op.contract.str.replace(r"^[A-Z]{3} \d{2} ", "", regex=True)
op["month"] = op.contract.str.extract(r"^([A-Z]{3} \d{2})")[0]
pos = op.groupby(["statement_date", "account", "ccy", "product", "month"], as_index=False)[["long_qty", "short_qty"]].sum()
pos["net"] = (pos.long_qty - pos.short_qty).abs(); pos["gross"] = pos.long_qty + pos.short_qty
grp = pos.groupby(["statement_date", "account", "ccy"])
shape = grp.agg(n_lines=("product", "size"), n_products=("product", "nunique"),
                product=("product", "first"), net=("net", "sum"), gross=("gross", "sum")).reset_index()
x = shape.merge(im, on=["statement_date", "account", "ccy"], how="left")
clean = x[(x.n_lines == 1) & (x.ccy != "JPY") & (x.net > 0) & x.value.notna()].copy()
clean["rate"] = clean.value / clean.net
clean["month"] = clean.statement_date.str[:7]
clean.to_csv(f"{d}/gs_rate_obs_single_product.csv", index=False)
print("account-days per currency column (non-JPY) with positions:", int(((x.ccy != 'JPY') & (x.net + x.gross > 0)).sum()),
      "| single-product:", len(clean), "| multi-product:", int(((x.ccy != 'JPY') & (x.n_lines > 1)).sum()))
both = pos[(pos.long_qty > 0) & (pos.short_qty > 0)]
print("product lines with long AND short open at once:", len(both), "(JPY:", int((both.ccy == 'JPY').sum()), ")")
# same product, same date: do accounts agree on the rate?
disp = clean.groupby(["product", "statement_date"]).rate.agg(["count", "min", "max"])
disp = disp[disp["count"] > 1]
disp["spread_pct"] = (disp["max"] / disp["min"] - 1) * 100
print("\nsame product & date across accounts: n pairs", len(disp), "| spread_pct median",
      round(disp.spread_pct.median(), 3), "| share within 0.5%:", round((disp.spread_pct < 0.5).mean(), 3))
pd.set_option("display.width", 200)
t = clean.groupby(["product", "ccy", "month"]).rate.agg(n="count", median="median", min="min", max="max").round(0)
print("\nimplied IM per contract (currency of the column), by month:"); print(t.to_string())

# Daily rate per product from accounts holding that product alone on its exchange (no cross-product
# offsets). Accounts agree on the same date, so one rate per product per day.
ope = op[(op.long_qty + op.short_qty) > 0].assign(exch=lambda t: t["product"].map(EXCH))
k = ope.groupby(["statement_date", "account", "exch"])["product"].nunique().rename("exch_products").reset_index()
cl = clean.assign(exch=clean["product"].map(EXCH)).merge(k, on=["statement_date", "account", "exch"])
alone = cl[cl.exch_products == 1]
daily = alone.groupby(["product", "exch", "ccy", "statement_date"]).rate.agg(
    rate="median", rate_min="min", rate_max="max", n_accounts="count").reset_index()
daily.to_csv(f"{d}/gs_rate_daily_standalone.csv", index=False)
print("\nwrote gs_rate_daily_standalone.csv:", len(daily), "product-days;", daily["product"].nunique(), "products")
