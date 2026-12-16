"""Parse GS prior-day futures statements (PDF) into tables.

The PDFs carry a text layer, so no OCR is needed: pdftotext -table gives rows with
columns kept in place. This script reads every statement in a folder and writes:

    gs_summary.csv    one row per statement file, account, line item and currency column
                      (Initial Margin Requirement, Open Trade Equity, ...)
    gs_blocks.csv     one row per file, account, section and contract block: long and short
                      totals from the "Average Long/Short" lines, settlement price
    gs_lots.csv       one row per lot (open positions, purchase and sales, confirmations,
                      positions to settle), with side, trade date, quantity and price
    gs_parse_log.csv  per file: statement date, accounts, counts and checks

Usage:
    python parse_gs_statements.py --pdf-dir <folder of PDFs> --out-dir <output folder>
                                  [--pdftotext <path to pdftotext.exe>]

All outputs hold real figures: write them under private_data, which git ignores.
"""
import argparse
import csv
import glob
import os
import re
import subprocess
from datetime import datetime

DATE = r"[A-Z][a-z]{2}\s+\d{1,2},\s+\d{4}"
RE_DATE_ROW = re.compile(rf"^\s*({DATE})\s+(?:({DATE})\s+)?(.*)$")
RE_AVG = re.compile(r"^\s*([\d,]+)\s+Average (Long|Short):\s+([\d,.]+)")
RE_SETTLE = re.compile(r"SETTLEMENT PRICE\s+([\d,.]+)")
RE_ACCOUNT = re.compile(r"ACCOUNT NUMBER:\s*(\S+(?: \S+)?)")
RE_STMT_DATE = re.compile(rf"STATEMENT DATE:\s*({DATE})")
RE_NUM = re.compile(r"^\(?-?[\d,]+(?:\.\d+)?\)?$")
MARKETS = {"OSE", "HKEX", "SGX", "CME", "ICE", "ASX", "EUREX", "CBOT", "KRX", "TAIFEX", "NSE", "TOCOM", "LIFFE"}
CCYS = {"JPY", "USD", "HKD", "SGD", "AUD", "EUR", "GBP", "KRW", "CNH", "TWD", "INR", "CAD", "CHF", "NZD"}

SUMMARY_ITEMS = {
    "Beginning Account Balance", "Execution commission", "Commission", "NFA Fee", "Exchange Fee",
    "Clearing Fee", "Total Fees and Commissions", "Gross P&L", "Net P&L from Trades", "Option Premium",
    "Cash Amount", "Ending Balance", "Open Trade Equity", "Positions to settle on T+1", "Total Equity",
    "Long Option Market Value", "Short Option Market Value", "Net Market Value of Options", "Long Option Cost",
    "Short Option Proceeds", "Option Unrealized Profit or Loss", "Account Value at Market",
    "Account Value at Market + SOD", "Initial Margin Requirement", "Maintenance Margin Requirement",
    "Excess Equity / Margin Deficit", "Converted Account Value at Market",
    "Currency Conversion Rate / Base Currency",
}

SECTIONS = {
    "JOURNAL ENTRIES": "journal",
    "CONFIRMATION": "confirmation",
    "PURCHASE & SALES": "purchase_sales",
    "Positions to Settle": "to_settle",
    "Options premium": "premium_to_settle",
    "SECURITIES ON DEPOSIT": "deposit",
    "OPEN POSITIONS": "open_positions",
    "BALANCE SUMMARY": "summary",
}
LOT_SECTIONS = {"confirmation", "purchase_sales", "to_settle", "premium_to_settle", "open_positions"}


def to_date(s):
    return datetime.strptime(re.sub(r"\s+", " ", s.strip()), "%b %d, %Y").date().isoformat()


def to_num(s):
    s = s.strip()
    neg = s.startswith("(") and s.endswith(")")
    v = float(s.strip("()").replace(",", ""))
    return -v if neg else v


def pdf_pages(path, exe):
    out = subprocess.run([exe, "-table", "-enc", "UTF-8", path, "-"], capture_output=True, check=True)
    return out.stdout.decode("utf-8", "replace").split("\f")


def is_ccy_header(cells):
    if not cells:
        return False
    for c in cells:
        if c == "Converted Total":
            continue
        parts = c.split()
        if not (parts and parts[0] in CCYS and len(parts) <= 2):
            return False
    return True


class Block:
    """Lots of one contract inside one section, closed by its Average line(s)."""

    def __init__(self):
        self.lots = []          # dicts with qty, qty_pos, ...
        self.avgs = {}          # side -> (qty, qty_pos, avg_price)
        self.settle = None
        self.contract = None
        self.ccy = None
        self.page = None


def parse_file(path, exe):
    pages = pdf_pages(path, exe)
    summary, blocks, lots = [], [], []
    log = dict(file=os.path.basename(path), mtime=datetime.fromtimestamp(os.path.getmtime(path)).isoformat(timespec="seconds"),
               pages=len(pages), statement_date=None, accounts=0,
               lot_rows=0, blocks=0, blocks_qty_mismatch=0, lots_side_unknown=0,
               summary_rows=0, summary_width_mismatch=0)
    account, stmt_date, section = None, None, None
    ccy_cols, last_header_line = None, -9
    block = Block()
    accounts = set()

    def close_block():
        nonlocal block
        b = block
        if b.lots or b.avgs:
            # side of each lot: nearest Average-line quantity column, else the only side present
            anchors = {s: v[1] for s, v in b.avgs.items()}
            for lot in b.lots:
                if len(anchors) == 1:
                    lot["side"] = next(iter(anchors))
                elif len(anchors) == 2:
                    lot["side"] = min(anchors, key=lambda s: abs(anchors[s] - lot["qty_pos"]))
                else:
                    lot["side"] = None
                    log["lots_side_unknown"] += 1
                lots.append({k: v for k, v in lot.items() if k != "qty_pos"})
            long_q = b.avgs.get("Long", (0,))[0]
            short_q = b.avgs.get("Short", (0,))[0]
            lot_sum = sum(l["qty"] for l in b.lots)
            ok = (lot_sum == long_q + short_q) if b.lots else None
            if ok is False:
                log["blocks_qty_mismatch"] += 1
            blocks.append(dict(file=log["file"], page=b.page, statement_date=stmt_date, account=account, section=section,
                               contract=b.contract, ccy=b.ccy, long_qty=long_q, short_qty=short_q,
                               long_avg_price=b.avgs.get("Long", (None, None, None))[2],
                               short_avg_price=b.avgs.get("Short", (None, None, None))[2],
                               settle_price=b.settle, n_lots=len(b.lots), lots_match_avg=ok))
            log["blocks"] += 1
        block = Block()

    for pno, page in enumerate(pages, 1):
        m = RE_ACCOUNT.search(page)
        if m:
            new_acct = re.sub(r"\s+", " ", m.group(1))
            if new_acct != account:
                close_block()
                section, ccy_cols = None, None
            account = new_acct
            accounts.add(account)
        m = RE_STMT_DATE.search(page)
        if m:
            stmt_date = to_date(m.group(1))
            log["statement_date"] = log["statement_date"] or stmt_date
        if "Disclaimer" in page:
            page = page.split("Disclaimer")[0]
        for i, raw in enumerate(page.split("\n")):
            line = raw.rstrip()
            s = line.strip()
            if not s:
                continue
            hit = next((v for k, v in SECTIONS.items() if s.startswith(k)), None)
            if hit:
                close_block()
                section = hit
                if hit == "summary":
                    ccy_cols = None
                continue
            if section in LOT_SECTIONS:
                if "Average Long" in s or "Average Short" in s:
                    m = RE_AVG.match(line)
                    if m:
                        block.avgs[m.group(2)] = (int(m.group(1).replace(",", "")), m.start(1) + len(m.group(1)),
                                                  to_num(m.group(3)))
                    continue
                m = RE_SETTLE.search(line)
                if m:
                    block.settle = to_num(m.group(1))
                    continue
                m = RE_DATE_ROW.match(line)
                if m and section != "journal":
                    rest = m.group(3)
                    q = re.match(r"([\d,]+)\s+", rest)
                    if not q:
                        continue
                    if block.avgs:          # a new lot after an Average line starts a new block
                        close_block()
                    qty = int(q.group(1).replace(",", ""))
                    qty_pos = m.start(3) + q.end(1)
                    # Split on single spaces: the price is the first number after the month/year that has a
                    # decimal point or is followed by a market/currency word or the end of the line.
                    # (Names hold integers too: "SEP 26", "NIKKEI 225", "TSE GM 250", "S&P 500".)
                    toks = rest[q.end():].split()
                    k = None
                    for j in range(2, len(toks)):
                        if RE_NUM.match(toks[j]) and ("." in toks[j] or j + 1 == len(toks)
                                                      or toks[j + 1] in MARKETS or toks[j + 1] in CCYS):
                            k = j
                            break
                    desc = toks if k is None else toks[:k]
                    price = None if k is None else to_num(toks[k])
                    tail = [] if k is None else toks[k + 1:]
                    contract = " ".join(desc)
                    ccy = next((t for t in reversed(tail) if t in CCYS), None)
                    market = tail[0] if tail and tail[0] not in CCYS else None
                    if block.contract and contract and contract != block.contract:
                        close_block()
                    block.contract = block.contract or contract
                    block.ccy = block.ccy or ccy
                    block.page = block.page or pno
                    block.lots.append(dict(file=log["file"], page=pno, statement_date=stmt_date, account=account,
                                           section=section, trade_date=to_date(m.group(1)),
                                           settle_date=to_date(m.group(2)) if m.group(2) else None,
                                           contract=contract, qty=qty, price=price, market=market, ccy=ccy,
                                           qty_pos=qty_pos))
                    log["lot_rows"] += 1
            elif section == "summary":
                cells = [c for c in re.split(r"\s{2,}", s) if c]
                if is_ccy_header(cells):
                    if cells == ["JPY"] and i - last_header_line <= 2:
                        continue        # the unit under "Converted Total"
                    ccy_cols = cells
                    last_header_line = i
                    continue
                label_parts = [c for c in cells if not RE_NUM.match(c)]
                vals = [to_num(c) for c in cells if RE_NUM.match(c)]
                if not label_parts or not vals or ccy_cols is None:
                    continue
                label = " ".join(" ".join(label_parts).split())
                if label not in SUMMARY_ITEMS:
                    continue
                log["summary_rows"] += 1
                if len(vals) != len(ccy_cols):
                    log["summary_width_mismatch"] += 1
                for col, v in zip(ccy_cols, vals):
                    summary.append(dict(file=log["file"], statement_date=stmt_date, account=account,
                                        item=label, column=col, value=v,
                                        width_ok=len(vals) == len(ccy_cols)))
    close_block()
    log["accounts"] = len(accounts)
    return summary, blocks, lots, log


def write(path, rows):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--pdftotext", default="pdftotext")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    S, B, L, G = [], [], [], []
    files = sorted(glob.glob(os.path.join(a.pdf_dir, "*.pdf")))
    for f in files:
        try:
            s, b, l, g = parse_file(f, a.pdftotext)
        except Exception as e:  # keep going; the log says which file failed
            s, b, l, g = [], [], [], dict(file=os.path.basename(f), error=type(e).__name__)
        S += s; B += b; L += l; G.append(g)
    write(os.path.join(a.out_dir, "gs_summary.csv"), S)
    write(os.path.join(a.out_dir, "gs_blocks.csv"), B)
    write(os.path.join(a.out_dir, "gs_lots.csv"), L)
    keys = sorted({k for g in G for k in g}, key=lambda k: (k != "file", k))
    with open(os.path.join(a.out_dir, "gs_parse_log.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(G)
    print(f"files {len(files)}  summary rows {len(S)}  blocks {len(B)}  lots {len(L)}")


if __name__ == "__main__":
    main()
