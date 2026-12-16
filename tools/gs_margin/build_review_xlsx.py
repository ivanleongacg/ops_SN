"""Build the Excel review of the GS futures margin analysis.

Two workbooks:
  --review   aggregate review for xc: product rates, inferred rules, model accuracy, checks.
             Holds no account numbers, positions or balances, so it may be committed.
  --detail   account-level detail (account numbers, margin per account): keep under private_data.

usage: build_review_xlsx.py <parsed dir> <MarginResult dir unused> --review <xlsx> --detail <xlsx>
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(__file__))
from common import CONFIG, EXCH, RESIDUAL_PRODUCT  # noqa: E402

R = CONFIG["review"]   # findings text, kept in the private config

FONT = "Arial"
F_BASE = Font(name=FONT, size=10)
F_BOLD = Font(name=FONT, size=10, bold=True)
F_TITLE = Font(name=FONT, size=14, bold=True)
F_HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
F_INPUT = Font(name=FONT, size=10, color="0000FF")
F_NOTE = Font(name=FONT, size=9, italic=True, color="595959")
FILL_HEAD = PatternFill("solid", fgColor="1F3864")
FILL_INPUT = PatternFill("solid", fgColor="FFFF00")
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))
DATE_FMT = "dd mmm yyyy"
PREPARED = "16 Dec 2026"


def sheet(wb, name, title, note=None):
    ws = wb.create_sheet(name)
    ws["A1"] = title; ws["A1"].font = F_TITLE
    ws["A2"] = note or f"Prepared {PREPARED}. Source: GS prior-day futures statements, parsed by tools\\gs_margin."
    ws["A2"].font = F_NOTE
    return ws


def table(ws, df, row, formats=None, widths=None):
    """Write df with a header at `row`; returns (first data row, last data row)."""
    formats = formats or {}
    for j, c in enumerate(df.columns, 1):
        cell = ws.cell(row=row, column=j, value=c)
        cell.font, cell.fill = F_HEAD, FILL_HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    for i, rec in enumerate(df.itertuples(index=False), row + 1):
        for j, v in enumerate(rec, 1):
            if isinstance(v, (np.floating, float)) and np.isnan(v):
                v = None
            elif isinstance(v, np.generic):
                v = v.item()
            cell = ws.cell(row=i, column=j, value=v)
            cell.font = F_BASE
            fmt = formats.get(df.columns[j - 1])
            if fmt:
                cell.number_format = fmt
    for j, c in enumerate(df.columns, 1):
        ws.column_dimensions[get_column_letter(j)].width = (widths or {}).get(c, max(12, min(45, len(str(c)) + 4)))
    ws.freeze_panes = ws.cell(row=row + 1, column=1)
    return row + 1, row + len(df)


def text_block(ws, row, lines, width=110):
    ws.column_dimensions["A"].width = width
    for ln in lines:
        c = ws.cell(row=row, column=1, value=ln)
        if ln and not ln.startswith(" ") and ln.endswith(":"):
            c.font = F_BOLD
        else:
            c.font = F_BASE
            c.alignment = Alignment(wrap_text=True, vertical="top")
        row += 1
    return row


def to_dt(s):
    return pd.to_datetime(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("parsed")
    ap.add_argument("--review", required=True)
    ap.add_argument("--detail", required=True)
    a = ap.parse_args()
    d = a.parsed

    log = pd.read_csv(f"{d}/gs_parse_log.csv")
    rates = pd.read_csv(f"{d}/gs_rate_daily_filled.csv")
    inst = pd.read_csv(f"{d}/gs_instrument_margin.csv")
    chk = pd.read_csv(f"{d}/gs_account_model_check.csv")
    mr = pd.read_csv(f"{d}/gs_vs_marginresult.csv")
    blocks = pd.read_csv(f"{d}/gs_blocks.csv")
    lots = pd.read_csv(f"{d}/gs_lots.csv")

    # ------------------------------------------------------------------ review workbook (no account data)
    wb = Workbook(); wb.remove(wb.active)

    # Summary
    ws = sheet(wb, "Summary", "GS futures margin: review of the statement analysis")
    keep = log.sort_values("mtime").groupby("statement_date").file.last()
    lines = [
        "",
        "Purpose:",
        "Estimate GS initial margin per instrument for the non-Japanese futures, test xc's JPX calculator output "
        "(MarginResult) against GS, and check whether FIFO lot closing affects margin. For xc's review.",
        "",
        "Source and scope:",
        f"{len(log)} GS prior-day statement PDFs; {log.statement_date.nunique()} statement dates from "
        f"{pd.Timestamp(log.statement_date.min()):%d %b %Y} to {pd.Timestamp(log.statement_date.max()):%d %b %Y}. "
        "Read from the PDF text layer (no OCR needed). Latest file used where a date has two files; "
        "the duplicates were identical on every Initial Margin figure. Dates are the statement date printed in the PDF.",
        "GS gives Initial Margin per account and currency column only (JPY OSE, USD, HKD, SGD, AUD), never per contract. "
        "Margin per contract is therefore inferred.",
        *R["summary_lines"],
        "",
        "Sheets:",
        "Rules by exchange · Rates daily · Oct 2026 rates · Markup test · SGX offset · Model accuracy · "
        "OSE vs MarginResult · Residual product · FIFO · Parse checks",
        "",
        "This workbook holds no account numbers, positions or balances. Account-level detail is in "
        "private_data\\position_futures\\gs_statement_parsed\\gs_margin_review_detail.xlsx (not in git).",
    ]
    text_block(ws, 3, lines)

    # Rules by exchange
    ws = sheet(wb, "Rules by exchange", "How GS charges initial margin, by exchange (inferred)")
    rules = pd.DataFrame(R["rules"], columns=["Exchange", "Currency column", "Rule", "Status", "Evidence"])
    table(ws, rules, 4, widths={"Rule": 55, "Evidence": 60, "Status": 18})

    # Rates daily
    ws = sheet(wb, "Rates daily", "GS initial margin per contract, by product and statement date",
               f"Prepared {PREPARED}. Rate = GS Initial Margin / contracts, from accounts holding the product alone on its "
               "exchange. Days without such an account take the nearest observed day (Fill days > 0). "
               "Residual product: see its own sheet.")
    r = rates.copy()
    r["Exchange"] = r["product"].map(EXCH)
    r["Currency"] = r["product"].map(inst.drop_duplicates("product").set_index("product").ccy)
    r = r.assign(Date=to_dt(r.statement_date), Observed=np.where(r.rate_fill_days == 0, "Y", "N"))
    r = r.rename(columns={"product": "Product", "rate": "Rate per contract", "rate_fill_days": "Fill days"})
    r = r[["Product", "Exchange", "Currency", "Date", "Rate per contract", "Observed", "Fill days"]] \
        .sort_values(["Exchange", "Product", "Date"])
    f0, f1 = table(ws, r, 4, {"Date": DATE_FMT, "Rate per contract": "#,##0.00"}, {"Product": 22})
    rates_rng = dict(prod=f"'Rates daily'!$A${f0}:$A${f1}", date=f"'Rates daily'!$D${f0}:$D${f1}",
                     rate=f"'Rates daily'!$E${f0}:$E${f1}", obs=f"'Rates daily'!$F${f0}:$F${f1}")

    # Oct 2026 rates (formulas over Rates daily)
    ws = sheet(wb, "Oct 2026 rates", "October 2026: rate per contract by product (formulas over 'Rates daily')")
    ws["A4"], ws["B4"] = "From", pd.Timestamp("2026-10-01"); ws["A5"], ws["B5"] = "To", pd.Timestamp("2026-10-30")
    for c in ("B4", "B5"):
        ws[c].number_format = DATE_FMT; ws[c].font = F_INPUT; ws[c].fill = FILL_INPUT
    ws["A4"].font = ws["A5"].font = F_BOLD
    ws["C4"] = "Inputs: change the dates to re-cut the table."; ws["C4"].font = F_NOTE
    prods = r[["Product", "Exchange", "Currency"]].drop_duplicates()
    hdr = ["Product", "Exchange", "Currency", "Days", "Days observed", "Average", "Min", "Max"]
    for j, h in enumerate(hdr, 1):
        c = ws.cell(row=7, column=j, value=h); c.font, c.fill = F_HEAD, FILL_HEAD
        ws.column_dimensions[get_column_letter(j)].width = 22 if j == 1 else 14
    for i, (p, ex, cc) in enumerate(prods.itertuples(index=False), 8):
        ws.cell(row=i, column=1, value=p); ws.cell(row=i, column=2, value=ex); ws.cell(row=i, column=3, value=cc)
        cond = f'{rates_rng["prod"]},$A{i},{rates_rng["date"]},">="&$B$4,{rates_rng["date"]},"<="&$B$5'
        ws.cell(row=i, column=4, value=f"=COUNTIFS({cond})")
        ws.cell(row=i, column=5, value=f'=COUNTIFS({cond},{rates_rng["obs"]},"Y")')
        ws.cell(row=i, column=6, value=f'=IFERROR(AVERAGEIFS({rates_rng["rate"]},{cond}),"")')
        ws.cell(row=i, column=7, value=f'=IF(D{i}=0,"",_xlfn.MINIFS({rates_rng["rate"]},{cond}))')
        ws.cell(row=i, column=8, value=f'=IF(D{i}=0,"",_xlfn.MAXIFS({rates_rng["rate"]},{cond}))')
        for j in range(1, 9):
            ws.cell(row=i, column=j).font = F_BASE
            if j >= 6:
                ws.cell(row=i, column=j).number_format = "#,##0"
    ws.cell(row=8 + len(prods) + 1, column=1,
            value=R["oct_note"]).font = F_NOTE

    # Markup test
    ws = sheet(wb, "Markup test", "Postulated GS markup over exchange margin",
               f"Prepared {PREPARED}. Each observed per-contract level divided by the multiplier for its exchange; a round "
               "result (multiple of 10) suggests the multiplier is right. Multipliers are inputs (yellow).")
    mult = CONFIG["markup_multipliers"]
    ws["A4"] = "Exchange"; ws["B4"] = "Multiplier"
    ws["A4"].font = ws["B4"].font = F_BOLD
    mrow = {}
    for i, (ex, m) in enumerate(mult.items(), 5):
        ws.cell(row=i, column=1, value=ex).font = F_BASE
        c = ws.cell(row=i, column=2, value=m); c.font, c.fill, c.number_format = F_INPUT, FILL_INPUT, "0.00x"
        mrow[ex] = i
    ws["C5"] = R["markup_note"]
    ws["C5"].font = F_NOTE
    obs = r[r.Observed == "Y"]
    lv = obs.groupby(["Product", "Exchange", "Currency"])["Rate per contract"].apply(
        lambda s: sorted(set(np.round(s, 2)))).explode().reset_index()
    lv = lv[lv.Exchange.isin(mult)]
    hdr = ["Product", "Exchange", "Currency", "Observed level", "Implied exchange margin", "Multiple of 10?"]
    for j, h in enumerate(hdr, 1):
        c = ws.cell(row=11, column=j, value=h); c.font, c.fill = F_HEAD, FILL_HEAD
        ws.column_dimensions[get_column_letter(j)].width = 22 if j in (1, 5) else 15
    for i, (p, ex, cc, v) in enumerate(lv.itertuples(index=False), 12):
        ws.cell(row=i, column=1, value=p); ws.cell(row=i, column=2, value=ex); ws.cell(row=i, column=3, value=cc)
        ws.cell(row=i, column=4, value=float(v)).number_format = "#,##0.00"
        ws.cell(row=i, column=5, value=f"=D{i}/$B${mrow[ex]}").number_format = "#,##0.00"
        ws.cell(row=i, column=6, value=f'=IF(ABS(E{i}/10-ROUND(E{i}/10,0))<0.0001,"Y","N")')
        for j in range(1, 7):
            ws.cell(row=i, column=j).font = F_BASE
    last = 11 + len(lv)
    ws["D7"] = "Share of levels round, by exchange:"; ws["D7"].font = F_BOLD
    ws["D8"] = "HKEX"; ws["E8"] = f'=COUNTIFS(B12:B{last},"HKEX",F12:F{last},"Y")/COUNTIF(B12:B{last},"HKEX")'
    ws["D9"] = "SGX"; ws["E9"] = f'=COUNTIFS(B12:B{last},"SGX",F12:F{last},"Y")/COUNTIF(B12:B{last},"SGX")'
    for c in ("E8", "E9"):
        ws[c].number_format = "0%"
    ws["F8"] = R["markup_quirk_note"]
    ws["F8"].font = F_NOTE

    # SGX offset
    pos = inst
    s = pos[pos.exch == "SGX"].assign(side=lambda t: np.where(t.signed > 0, "Long", "Short"))
    combo = s.groupby(["statement_date", "account"]).apply(
        lambda t: " & ".join(sorted(f"{CONFIG['short_names'].get(p, p)} {sd}"
                                    for p, sd in zip(t["product"], t.side))), include_groups=False)
    cnt = combo.value_counts().rename_axis("SGX holding (direction)").reset_index(name="Account-days")
    ws = sheet(wb, "SGX offset", "SGX: credit for opposite positions and how GS splits it")
    lines = R["sgx_lines"]
    row = text_block(ws, 3, lines)
    table(ws, cnt, row + 1, widths={"SGX holding (direction)": 60})
    ws.column_dimensions["A"].width = 110

    # Model accuracy
    c2 = chk.copy()
    fill = pos.groupby(["statement_date", "account", "ccy"]).rate_fill_days.max().rename("fill").reset_index()
    c2 = c2.merge(fill, on=["statement_date", "account", "ccy"])
    c2["abs_err"] = c2.err.abs()

    def stats(lbl, x):
        return [lbl, len(x), x.abs_err.median(), x.abs_err.quantile(.9), (x.abs_err <= .02).mean()]
    rows = [stats("All column-days", c2),
            stats("Rate observed same day, single product (exact by construction)", c2[(c2.fill == 0) & (c2.products == 1)]),
            stats("Rate observed same day, several products", c2[(c2.fill == 0) & (c2.products > 1)]),
            stats("Rate taken from another day (out of sample)", c2[c2.fill > 0])]
    for ccy in ["AUD", "HKD", "SGD", "USD"]:
        rows.append(stats(f"  out of sample, {ccy}", c2[(c2.fill > 0) & (c2.ccy == ccy)]))
    for ccy in ["AUD", "HKD", "SGD", "USD"]:
        rows.append(stats(f"October 2026, {ccy}", c2[c2.statement_date.str.startswith("2026-10") & (c2.ccy == ccy)]))
    acc = pd.DataFrame(rows, columns=["Test", "Column-days", "Abs error median", "Abs error 90th pct", "Within 2%"])
    ws = sheet(wb, "Model accuracy", "Account-level model vs GS Initial Margin, per currency column",
               f"Prepared {PREPARED}. Error = model / GS - 1. Model = sum over contracts of allocated margin "
               "(standalone rate x contracts, SGX credit applied).")
    table(ws, acc, 4, {"Abs error median": "0.0%", "Abs error 90th pct": "0.0%", "Within 2%": "0%"}, {"Test": 62})

    # OSE vs MarginResult (aggregated per date)
    m = mr.assign(abs_err=(mr.ratio - 1).abs())
    pd_ = m.groupby("statement_date").agg(accounts=("num", "nunique"),
                                          within_01=("abs_err", lambda e: (e <= .001).mean()),
                                          within_5=("abs_err", lambda e: (e <= .05).mean()),
                                          ratio_median=("ratio", "median")).reset_index()
    pd_ = pd_.assign(Date=to_dt(pd_.statement_date))[["Date", "accounts", "within_01", "within_5", "ratio_median"]]
    pd_.columns = ["Date", "Accounts compared", "Within 0.1%", "Within 5%", "MarginResult / GS, median"]
    ws = sheet(wb, "OSE vs MarginResult", "GS JPY OSE Initial Margin vs MarginResult (JPX calculator output)",
               f"Prepared {PREPARED}. Accounts matched GS account number -> Enfusion custodian mapping -> MASTER<n>. "
               "Per-account figures are in the detail workbook (private_data).")
    f0, f1 = table(ws, pd_, 4, {"Date": DATE_FMT, "Within 0.1%": "0%", "Within 5%": "0%",
                                "MarginResult / GS, median": "0.0000"})
    ws.cell(row=f1 + 2, column=1, value="All dates").font = F_BOLD
    ws.cell(row=f1 + 2, column=2, value=f"=SUM(B{f0}:B{f1})")
    ws.cell(row=f1 + 2, column=3, value=f"=SUMPRODUCT(B{f0}:B{f1},C{f0}:C{f1})/B{f1 + 2}").number_format = "0%"
    ws.cell(row=f1 + 2, column=4, value=f"=SUMPRODUCT(B{f0}:B{f1},D{f0}:D{f1})/B{f1 + 2}").number_format = "0%"
    ws.cell(row=f1 + 3, column=1,
            value="Weighted by accounts compared per date. Account-days, not distinct accounts.").font = F_NOTE

    # ICE
    ice = pd.read_csv(f"{d}/gs_instrument_margin.csv")
    ice = ice[ice["product"] == RESIDUAL_PRODUCT]
    im_ = ice.groupby("statement_date").rate.median().reset_index()
    im_ = im_.assign(Date=to_dt(im_.statement_date), Observed=np.where(
        ice.groupby("statement_date").rate_fill_days.max().values == 0, "Y", "N"))[["Date", "rate", "Observed"]]
    im_.columns = ["Date", "Implied rate per contract (USD)", "Observed"]
    ws = sheet(wb, "Residual product", R["residual_title"], f"Prepared {PREPARED}. " + R["residual_note"])
    table(ws, im_, 4, {"Date": DATE_FMT, "Implied rate per contract (USD)": "#,##0"})

    # FIFO
    both = lots[lots.section == "open_positions"].groupby(["file", "account", "contract"]).side.nunique()
    fifo = pd.DataFrame([
        ["Purchase-and-sales blocks testable (lots still open afterwards)", R["fifo_counts"]["testable"]],
        ["  closed lots were the oldest (FIFO)", R["fifo_counts"]["fifo"]],
        ["  a newer lot was closed while an older one stayed open", R["fifo_counts"]["not_fifo"]],
        ["  not decidable automatically", R["fifo_counts"]["undecided"]],
        ["Open-position contract lines", int(len(both))],
        ["  holding long and short lots at the same time", int((both > 1).sum())],
    ], columns=["Check", "Count"])
    ws = sheet(wb, "FIFO", "FIFO lot closing and its effect on margin",
               f"Prepared {PREPARED}. Source: tools\\gs_margin\\check_fifo.py.")
    f0, f1 = table(ws, fifo, 4, widths={"Check": 70})
    text_block(ws, f1 + 2, [
        "Conclusion:",
        "GS closes the oldest lots first, and long and short lots almost never stay open together, so positions are in "
        "effect netted. Margin per contract is the same for every account on a day whatever its lot history, so FIFO does "
        "not change the margin requirement. FIFO decides which trade prices stay open, which moves profit between "
        "realised cash and Open Trade Equity. If Enfusion relieves lots differently, that split will not match GS even "
        "when the totals do.",
    ], width=70)

    # Parse checks
    q = pd.DataFrame([
        ["Statement files", len(log)],
        ["Statement dates", log.statement_date.nunique()],
        ["Dates with two files (latest used; identical on Initial Margin)", int((log.groupby("statement_date").size() > 1).sum())],
        ["Files with a parse error", int(log.get("error", pd.Series(dtype=object)).notna().sum())],
        ["Accounts", int(blocks.account.nunique())],
        ["Contract blocks", len(blocks)],
        ["  lots not adding up to the statement's Average Long/Short total", int(log.blocks_qty_mismatch.sum())],
        ["Lots", len(lots)],
        ["  lots with no long/short side assigned", int(log.lots_side_unknown.sum())],
        R["parse_coverage"],
    ], columns=["Check", "Count"])
    ws = sheet(wb, "Parse checks", "Checks on reading the statements")
    table(ws, q, 4, widths={"Check": 70})

    for w in wb.worksheets:
        w.sheet_view.showGridLines = False
    os.makedirs(os.path.dirname(os.path.abspath(a.review)), exist_ok=True)
    wb.save(a.review)

    # ------------------------------------------------------------------ detail workbook (private)
    wd = Workbook(); wd.remove(wd.active)
    ws = sheet(wd, "Account column check", "Model vs GS Initial Margin per account, day and currency column (CONFIDENTIAL)")
    cc = chk.assign(Date=to_dt(chk.statement_date))[["Date", "account", "ccy", "products", "im", "model"]]
    cc.columns = ["Date", "GS account", "Currency column", "Products", "GS Initial Margin", "Model"]
    f0, f1 = table(ws, cc.sort_values(["Date", "GS account", "Currency column"]), 4,
                   {"Date": DATE_FMT, "GS Initial Margin": "#,##0.00", "Model": "#,##0.00"})
    ws.cell(row=4, column=7, value="Error (model / GS - 1)").font = F_HEAD
    ws.cell(row=4, column=7).fill = FILL_HEAD
    ws.column_dimensions["G"].width = 22
    for i in range(f0, f1 + 1):
        c = ws.cell(row=i, column=7, value=f'=IF(E{i}=0,"",F{i}/E{i}-1)'); c.number_format = "0.0%"; c.font = F_BASE

    ws = sheet(wd, "Instrument margin", "Margin per account, day and contract (CONFIDENTIAL)",
               f"Prepared {PREPARED}. Standalone = rate x contracts. Allocated = standalone with the SGX credit split applied.")
    im2 = inst.assign(Date=to_dt(inst.statement_date))[
        ["Date", "account", "exch", "ccy", "product", "month", "signed", "rate", "rate_fill_days", "standalone", "margin_alloc"]]
    im2.columns = ["Date", "GS account", "Exchange", "Currency", "Product", "Contract month", "Net contracts (+long)",
                   "Rate per contract", "Fill days", "Standalone margin", "Allocated margin"]
    table(wd["Instrument margin"], im2.sort_values(["Date", "GS account", "Exchange", "Product"]), 4,
          {"Date": DATE_FMT, "Rate per contract": "#,##0.00", "Standalone margin": "#,##0.00", "Allocated margin": "#,##0.00"})

    ws = sheet(wd, "OSE vs MarginResult", "GS JPY OSE Initial Margin vs MarginResult per account (CONFIDENTIAL)")
    m2 = mr.assign(Date=to_dt(mr.statement_date))[["Date", "account", "num", "value", "mr", "mr_file"]]
    m2.columns = ["Date", "GS account", "MASTER number", "GS JPY OSE Initial Margin", "MarginResult requirement", "MarginResult file"]
    f0, f1 = table(ws, m2.sort_values(["Date", "GS account"]), 4,
                   {"Date": DATE_FMT, "GS JPY OSE Initial Margin": "#,##0", "MarginResult requirement": "#,##0"},
                   {"MarginResult file": 34})
    ws.cell(row=4, column=7, value="Difference").font = F_HEAD; ws.cell(row=4, column=7).fill = FILL_HEAD
    ws.cell(row=4, column=8, value="Ratio").font = F_HEAD; ws.cell(row=4, column=8).fill = FILL_HEAD
    for i in range(f0, f1 + 1):
        ws.cell(row=i, column=7, value=f"=E{i}-D{i}").number_format = "#,##0;(#,##0);-"
        ws.cell(row=i, column=8, value=f'=IF(D{i}=0,"",E{i}/D{i})').number_format = "0.0000"
    for w in wd.worksheets:
        w.sheet_view.showGridLines = False
    wd.save(a.detail)
    print("saved", a.review, "and", a.detail)


if __name__ == "__main__":
    main()
