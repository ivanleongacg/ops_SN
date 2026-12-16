"""Shared loading for the gs_margin scripts: latest file per statement date, positions, margin, FX."""
import json
import os

import pandas as pd

# Product -> exchange map, the residual product and the findings text are private: they live in a JSON
# config under private_data (path in GS_MARGIN_CONFIG, else the default below), not in git.
_CFG = os.environ.get("GS_MARGIN_CONFIG") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "private_data", "position_futures", "gs_margin_config.json")
with open(_CFG, encoding="utf-8") as _fh:
    CONFIG = json.load(_fh)
EXCH = CONFIG["product_exchange"]          # product name as on the statement -> exchange
RESIDUAL_PRODUCT = CONFIG["residual_product"]  # product never held alone; rate implied from the residual


def load(d):
    g = pd.read_csv(f"{d}/gs_parse_log.csv")
    keep = set(g.sort_values("mtime").groupby("statement_date").file.last())
    s = pd.read_csv(f"{d}/gs_summary.csv"); s = s[s.file.isin(keep)]
    b = pd.read_csv(f"{d}/gs_blocks.csv"); b = b[b.file.isin(keep)]
    op = b[(b.section == "open_positions") & ((b.long_qty + b.short_qty) > 0)].copy()
    op["product"] = op.contract.str.replace(r"^[A-Z]{3} \d{2} ", "", regex=True)
    op["month"] = op.contract.str.extract(r"^([A-Z]{3} \d{2})")[0]
    pos = op.groupby(["statement_date", "account", "ccy", "product", "month"], as_index=False).agg(
        long_qty=("long_qty", "sum"), short_qty=("short_qty", "sum"), settle=("settle_price", "median"))
    pos["signed"] = pos.long_qty - pos.short_qty
    pos["net"] = pos.signed.abs()
    pos["exch"] = pos["product"].map(EXCH).fillna("OSE")
    col = lambda c: c.str.split().str[0]
    im = s[(s["item"] == "Initial Margin Requirement") & (s.column != "Converted Total")]
    im = im.assign(ccy=col(im.column))[["statement_date", "account", "ccy", "value"]].rename(columns={"value": "im"})
    fx = s[s["item"].str.startswith("Currency Conversion") & (s.column != "Converted Total")]
    fx = fx.assign(ccy=col(fx.column)).groupby(["statement_date", "ccy"]).value.median().rename("fx").reset_index()
    return pos, im, fx
