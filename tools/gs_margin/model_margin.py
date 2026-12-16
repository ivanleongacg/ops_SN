"""Model GS initial margin for non-JPY futures: account level and per instrument.

1. Daily standalone rate per product (accounts holding that product alone on its exchange);
   missing days filled from the nearest observed day (distance kept in rate_fill_days).
2. SGX offset: an account holding SGX products in opposite directions is charged less than the
   sum of standalone rates. Fitted as  credit = k * min(standalone margin of long legs, of short legs),
   on account-days whose USD column holds SGX products only (so the SGX total is known exactly).
3. Residual product rate (config: residual_product): what is left of the USD + SGD columns after
   CME (standalone rates) and the SGX model, divided by that product's contracts.
4. Account-level check per currency column, and per-instrument allocation (pro rata to
   standalone margin within each exchange).

usage: model_margin.py <parsed dir>          prints error statistics, rates and counts only
writes: gs_rate_daily_filled.csv, gs_instrument_margin.csv, gs_account_model_check.csv
"""
import sys
import numpy as np
import pandas as pd
from common import RESIDUAL_PRODUCT, load

d = sys.argv[1]
pos, im, fx = load(d)
pos = pos[pos.exch != "OSE"].copy()
fxw = fx.pivot(index="statement_date", columns="ccy", values="fx")
dates = sorted(pos.statement_date.unique())

# 1. daily standalone rate per product -----------------------------------------------------------------
one = pos.groupby(["statement_date", "account", "ccy"]).filter(lambda t: len(t) == 1)
n_exch = pos.groupby(["statement_date", "account", "exch"])["product"].transform("nunique")
alone_keys = pos[n_exch == 1][["statement_date", "account", "product"]]
obs = one.merge(alone_keys).merge(im, on=["statement_date", "account", "ccy"])
obs = obs[obs.net > 0].assign(rate=lambda t: t.im / t.net)
rate = obs.groupby(["product", "statement_date"]).rate.median()


def fill(prod):
    r = rate.loc[prod] if prod in rate.index.get_level_values(0) else pd.Series(dtype=float)
    out = []
    for dt in dates:
        if dt in r.index:
            out.append((prod, dt, r[dt], 0))
        elif len(r):
            gap = pd.Series([abs((pd.Timestamp(dt) - pd.Timestamp(x)).days) for x in r.index], index=r.index)
            out.append((prod, dt, r[gap.idxmin()], int(gap.min())))
    return out


rates = pd.DataFrame([row for p in pos["product"].unique() if p != RESIDUAL_PRODUCT for row in fill(p)],
                     columns=["product", "statement_date", "rate", "rate_fill_days"])
pos = pos.merge(rates, on=["product", "statement_date"], how="left")
pos["standalone"] = pos.rate * pos.net
pos = pos.merge(fx.rename(columns={"fx": "fx_pos"}), on=["statement_date", "ccy"], how="left")
pos["standalone_jpy"] = pos.standalone * pos.fx_pos

# 2. SGX offset ------------------------------------------------------------------------------------
imw = im.pivot_table(index=["statement_date", "account"], columns="ccy", values="im", aggfunc="sum").reset_index()
imw = imw.merge(fxw.add_prefix("fx_").reset_index(), on="statement_date", how="left")
sgx = pos[pos.exch == "SGX"]
leg = sgx.assign(side=np.where(sgx.signed > 0, "L", "S")).pivot_table(
    index=["statement_date", "account"], columns="side", values="standalone_jpy", aggfunc="sum").fillna(0).reset_index()
for c in "LS":
    if c not in leg:
        leg[c] = 0.0
leg["sgx_standalone_jpy"] = leg.L + leg.S
leg["overlap_jpy"] = np.minimum(leg.L, leg.S)
usd_exch = pos[pos.ccy == "USD"].groupby(["statement_date", "account"]).exch.agg(lambda e: set(e)).rename("usd_exch")
fitset = leg.merge(usd_exch.reset_index(), on=["statement_date", "account"], how="left").merge(
    imw, on=["statement_date", "account"], how="left")
fitset = fitset[fitset.usd_exch.map(lambda e: e == {"SGX"} if isinstance(e, set) else True)]
fitset["sgx_actual_jpy"] = fitset.get("SGD", 0).fillna(0) * fitset.fx_SGD.fillna(0) + \
                           fitset.get("USD", 0).fillna(0) * fitset.fx_USD.fillna(0)
f = fitset[(fitset.overlap_jpy > 0) & (fitset.sgx_actual_jpy > 0)]
credit = f.sgx_standalone_jpy - f.sgx_actual_jpy
k = float((credit * f.overlap_jpy).sum() / (f.overlap_jpy ** 2).sum())
pred = f.sgx_standalone_jpy - k * f.overlap_jpy
err = (pred / f.sgx_actual_jpy - 1)
single = fitset[(fitset.overlap_jpy == 0) & (fitset.sgx_actual_jpy > 0)]
err1 = single.sgx_standalone_jpy / single.sgx_actual_jpy - 1
print(f"SGX offset fit: k = {k:.3f} (credit = k x smaller side's standalone margin), n = {len(f)}")
print(f"  multi-direction SGX accounts: model error median {err.median():+.1%}, abs p50 {err.abs().median():.1%}, "
      f"abs p90 {err.abs().quantile(.9):.1%}  | without offset: abs p50 {(f.sgx_standalone_jpy / f.sgx_actual_jpy - 1).abs().median():.1%}")
print(f"  one-direction SGX accounts (no offset expected): abs error p50 {err1.abs().median():.1%}, p90 {err1.abs().quantile(.9):.1%}, n {len(single)}")
leg["sgx_model_jpy"] = leg.sgx_standalone_jpy - k * leg.overlap_jpy

# 3. residual product rate ----------------------------------------------------------------
ice = pos[pos["product"] == RESIDUAL_PRODUCT][["statement_date", "account", "net"]].rename(columns={"net": "ice_net"})
cme = pos[pos.exch == "CME"].groupby(["statement_date", "account"]).standalone_jpy.sum().rename("cme_jpy").reset_index()
r = ice.merge(imw, on=["statement_date", "account"]).merge(cme, on=["statement_date", "account"], how="left") \
       .merge(leg[["statement_date", "account", "sgx_model_jpy"]], on=["statement_date", "account"], how="left")
r = r.fillna({"cme_jpy": 0, "sgx_model_jpy": 0})
r["bucket_jpy"] = r.get("USD", 0).fillna(0) * r.fx_USD + r.get("SGD", 0).fillna(0) * r.fx_SGD.fillna(0)
r["ice_rate_usd"] = (r.bucket_jpy - r.cme_jpy - r.sgx_model_jpy) / r.ice_net / r.fx_USD
r = r[r.ice_net > 0]
print(f"\nresidual product implied rate (USD per contract), from {len(r)} account-days, {r.account.nunique()} account(s):")
print(r.assign(month=r.statement_date.str[:7]).groupby("month").ice_rate_usd.agg(["count", "median", "min", "max"]).round(0).to_string())
ice_rate = r.groupby("statement_date").ice_rate_usd.median()

# 4. per-instrument allocation and account-level check ------------------------------------------------
m = pos["product"] == RESIDUAL_PRODUCT
pos.loc[m, "rate"] = pos.loc[m, "statement_date"].map(ice_rate).fillna(ice_rate.median())
pos.loc[m, "rate_fill_days"] = np.where(pos.loc[m, "statement_date"].isin(ice_rate.index), 0, -1)
pos.loc[m, "standalone"] = pos.loc[m, "rate"] * pos.loc[m, "net"]
pos["standalone_jpy"] = pos.standalone * pos.fx_pos
pos = pos.merge(leg[["statement_date", "account", "sgx_standalone_jpy", "sgx_model_jpy"]],
                on=["statement_date", "account"], how="left")
# How GS splits the SGX credit: the smaller side keeps share_small of its standalone margin (fitted from the
# SGD column, which holds only the smaller side); the larger side takes the rest of the credit.
legs = leg.set_index(["statement_date", "account"])
pk = pos.set_index(["statement_date", "account"]).index
Lj = legs.L.reindex(pk).to_numpy(); Sj = legs.S.reindex(pk).to_numpy()
imsgd = im[im.ccy == "SGD"].set_index(["statement_date", "account"]).im
mx = legs.join(imsgd.rename("sgd")).join(fxw["SGD"].rename("fx_SGD"), on="statement_date")
mx = mx[(mx.L > 0) & (mx.S > 0) & (mx.S > mx.L) & mx.sgd.notna()]
share_small = float((mx.sgd * mx.fx_SGD / mx.L).median())
print(f"SGX split: smaller side keeps {share_small:.1%} of its standalone margin (n {len(mx)})")
small = np.minimum(Lj, Sj); big = np.maximum(Lj, Sj)
credit_total = k * small
scale_small = np.where(small > 0, share_small, 1.0)
scale_big = np.where(big > 0, (big - (credit_total - (1 - share_small) * small)) / np.where(big > 0, big, 1), 1.0)
is_long = pos.signed.to_numpy() > 0
on_small_side = np.where(Lj <= Sj, is_long, ~is_long)
scale = np.where(pos.exch == "SGX", np.where(on_small_side, scale_small, scale_big), 1.0)
scale = np.where(np.isnan(scale), 1.0, scale)
pos["margin_alloc"] = pos.standalone * scale          # per instrument, in the contract currency
pos["margin_alloc_jpy"] = pos.margin_alloc * pos.fx_pos
pos.drop(columns=["sgx_standalone_jpy", "sgx_model_jpy"]).to_csv(f"{d}/gs_instrument_margin.csv", index=False)
rates.to_csv(f"{d}/gs_rate_daily_filled.csv", index=False)

col = pos.groupby(["statement_date", "account", "ccy"]).agg(model=("margin_alloc", "sum"),
                                                             products=("product", "nunique")).reset_index()
chk = col.merge(im, on=["statement_date", "account", "ccy"])
chk = chk[chk.im > 0]
chk["err"] = chk.model / chk.im - 1
chk.to_csv(f"{d}/gs_account_model_check.csv", index=False)
print("\naccount level, model vs GS per currency column (abs error):")
t = chk.groupby("ccy").err.agg(n="count", p50=lambda e: e.abs().median(), p90=lambda e: e.abs().quantile(.9),
                               within_2pct=lambda e: (e.abs() <= .02).mean())
print(t.round(3).to_string())
oct_ = chk[chk.statement_date.str.startswith("2026-10")]
print("\nOctober 2026 only:"); print(oct_.groupby("ccy").err.agg(n="count", p50=lambda e: e.abs().median(),
                                                               p90=lambda e: e.abs().quantile(.9)).round(3).to_string())
print("\nrate fill distance (days) for October product-days:",
      rates[rates.statement_date.str.startswith("2026-10")].rate_fill_days.describe()[["mean", "max"]].round(1).to_dict())
