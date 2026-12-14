"""Split prime broker (PB) daily activity into normal trading rows and miscellaneous items.

    python tools/pb_filter/classify_pb.py [--src FOLDER] [--out FOLDER] [--decisions FILE] [--nav-map FILE]

Source (default ``private_data/pb``) is only ever read. Output (default ``out/pb_classified``)
holds real data and must stay local; it may not be inside the source folder.
Default locations can be changed in ``tools/pb_filter/paths.ini`` (see ``paths.example.ini``);
an option on the command line wins over that file.

Files are recognised by content, not by name or folder:
    GS      spreadsheet with a sheet "Trade Date Detail"
    Nomura  spreadsheet with a sheet "CashBalance_Detail"
    MS      csv whose header has "MainAccountNumber" (the per-account activity extract)
Folders called "processed" and Office lock files are skipped; a table repeated within one folder is read once.

Every row gets:
    class        equity_trade | cfd_trade | futures_trade | futures_pnl | misc | not_a_transaction
    is_misc      TRUE for class misc
    misc_reason  why (dividend, interest, cash movement, stock loan, fx forward, ...)
    review       TRUE where the rule is a judgement call or the value was not recognised

Only rows that match an explicit trading rule are kept as normal; everything else is misc
("when in doubt, filter it out").

Output (real data, local), one set per PB, year and column layout, written as the files are read:
    <out>/<pb>_<year>_L<n>_all.csv / _normal.csv / _misc.csv      (--write all | misc | none)
    <out>/catalogue.xlsx   one line per PB and combination of category values, with row counts,
                           first and last date, and empty columns for the reviewer's decision
Masked, counts only (safe to share with the assistant), <tag> from --tag:
    out/sanitised/pb_classification_summary<tag>.txt
    out/sanitised/pb_catalogue<tag>.txt
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import re
import sys
import traceback
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
import paths  # noqa: E402
from pb_io import read_tables, sheet_names  # noqa: E402

GS_SHEET, NOM_SHEET = "Trade Date Detail", "CashBalance_Detail"
SKIP_DIRS = {"processed"}
ADDED = ["pb", "date_folder", "source_file", "source_row", "class", "is_misc", "misc_reason", "review",
         "nav_column", "nav_basis", "nav_lag", "nav_confidence"]
# classes handled by the trade and P&L processes, not as cash adjustments
NORMAL = ("equity_trade", "cfd_trade", "futures_trade", "fx_trade", "other_trade", "cfd_pnl")

EQUITY_ACTS = {"BUY", "SELL", "SHORT SELL", "SELL SHORT", "BUY TO COVER", "BUY LONG", "SELL LONG"}
CFD_ACTS = EQUITY_ACTS | {"BUY TO OPEN", "SELL TO OPEN", "BUY TO CLOSE", "SELL TO CLOSE", "UNWIND", "SHORT", "LONG"}


class Layout(Exception):
    """File does not have the columns the rules need."""


class NoData(Exception):
    """A report that only says NO DATA (no header, no rows)."""


def norm(v: object) -> str:
    return re.sub(r"\s+", " ", "" if v is None else str(v)).strip()


def key(v: object) -> str:
    return re.sub(r"[^a-z0-9]", "", norm(v).lower())


def is_blank(v: object) -> bool:
    return v is None or (isinstance(v, float) and v != v) or norm(v) == ""


def num(v: object) -> float:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return 0.0 if v != v else float(v)
    s = norm(v).replace(",", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def header_row(rows: list[list[object]], must: list[str]) -> int:
    for i, r in enumerate(rows[:60]):
        keys = {key(v) for v in r}
        if all(any(k.startswith(m) for k in keys) for m in must):
            return i
    raise Layout("header")


def col(header: list[str], prefix: str) -> int:
    for i, h in enumerate(header):
        if h.startswith(prefix):
            return i
    raise Layout("column")


# ---------------------------------------------------------------- rules: (class, reason, review)

def rule_gs(section: str, act: str, qty: float, price: float) -> tuple[str, str, bool]:
    section, act = section.upper(), act.upper()
    if section in ("-", "NO DATA", "") and not act:
        return "not_a_transaction", "no activity line (balance only)", False
    cancel = act.startswith("CANCEL ")
    base = act[7:] if cancel else act
    tag = " (cancel)" if cancel else ""
    if section == "TRADE ACTIVITY":
        if base in EQUITY_ACTS and qty and price:
            return "equity_trade", tag.strip(" ()"), False
        return "equity_trade", "trade section, side or quantity not in the usual form", False   # reviewed 14 Dec 2026
    if section == "CFD ACTIVITY":
        if base in CFD_ACTS and qty and price:
            return "cfd_trade", tag.strip(" ()"), False
        return "cfd_trade", "cfd section, side or quantity not in the usual form", False        # reviewed 14 Dec 2026
    if section.startswith("F/X"):
        return "fx_trade", "fx forward" + tag, False                                             # reviewed 14 Dec 2026
    if section == "NON-TRADE ACTIVITY":
        if base == "DIVIDEND":
            return "misc", "dividend" + tag, False
        if base in ("DEPOSIT", "WITHDRAWAL"):
            return "misc", "cash movement (deposit or withdrawal)" + tag, False
        if base == "INTEREST":
            return "misc", "interest" + tag, False
        if base == "RESET":
            # swap resets belong to CFD P&L, which has its own process (reviewed 14 Dec 2026)
            return "cfd_pnl", "swap reset" + tag, False
        return "misc", "other non-trade item", True
    return "not_a_transaction", "section not recognised", False                                 # reviewed 14 Dec 2026


def rule_ms(act: str, cat1: str, cat2: str, cat3: str, ptype: str, pdesc: str) -> tuple[str, str, bool]:
    a, c1, c2, c3, pt, pd = (x.upper() for x in (act, cat1, cat2, cat3, ptype, pdesc))
    if not a:
        return "not_a_transaction", "no activity line (report trailer or empty account)", False
    if a.endswith("CASH BALANCE"):
        return "not_a_transaction", "opening or ending cash balance", False
    if c3 == "TRADE":
        if pd == "EQUITY SWAP":
            return ("cfd_trade", "", False) if c1 in CFD_ACTS else ("misc", "swap trade side not recognised", True)
        if pt == "FUTURE" or pd == "FUTURES TRADES":
            return ("futures_trade", "", False) if c1 in ("BUY", "SELL") else ("misc", "futures trade side not recognised", True)
        if pd == "EQUITY":
            return ("equity_trade", "", False) if c1 in EQUITY_ACTS else ("misc", "equity trade side not recognised", True)
        return "other_trade", "trade in a product that is not equity, future or swap", False    # reviewed 14 Dec 2026
    if c3 == "JOURNAL":
        if pt == "FUTURE":
            if c2.endswith("P&L"):
                return "misc", "futures P&L journal", False                                      # reviewed 14 Dec 2026
            if c2.endswith("COMMISSION"):
                return "misc", "futures journal: commission allocation", True
            return "misc", "futures journal: position allocation or position roll", True
        if c1 == "STOCK LOAN":
            return "misc", "stock loan or borrow journal", False
        if c2 == "COLLATERAL":
            return "misc", "collateral or margin cash movement", False
        if c2 == "INTEREST":
            return "misc", "interest", False
        if c1 == "SWAP":
            return "misc", "swap cash payment (reset or financing)", True
        if c1 == "CORPORATE ACTIONS":
            if c2.startswith("DIVIDENDS"):
                return "misc", "dividend", False
            return "misc", "corporate action", False
        return "misc", "other journal", True
    return "misc", "neither trade nor journal", True


def rule_nom(section: str, act: str, qty: float, price: float) -> tuple[str, str, bool]:
    s, a = section.lower(), act.upper()
    if s.startswith("non trade") or s.startswith("non-trade") or s.startswith("nontrade"):
        if a.startswith("DIVIDEND"):
            return "misc", "dividend", False
        if a.startswith("CASH PAYMENT"):
            return "misc", "cash payment on a position (dividend or corporate action)", False
        if "FUTURES MARGIN" in a:
            return "misc", "futures margin excess or deficit", True
        if "BORROW FEE" in a:
            return "misc", "stock borrow fee", False
        if "INTEREST" in a:
            return "misc", "interest", False
        return "misc", "other non-trade item", True
    # a cancel or correction is written after the side, e.g. "BUY / Cancel"; it follows the trade
    base, _, suffix = (x.strip() for x in a.partition("/"))
    tag = "cancel or correction" if suffix else ""
    if s.startswith("trade"):
        if base in EQUITY_ACTS and qty and price:
            return "equity_trade", tag, False
        return "misc", "trade section but not a recognised buy or sell", True
    if s.startswith("swap"):
        if base in CFD_ACTS and qty and price:
            return "cfd_trade", tag, False
        return "misc", "swap section but not a recognised open or unwind", True
    return "not_a_transaction", "section not recognised", False                                 # reviewed 14 Dec 2026


# ---------------------------------------------------------------- per PB table handling
# each handler yields the header first, then (row, source row number, (class, reason, review), label, amount)
# label = the category values the rule looked at, with digits and security-specific text removed

def _shape(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\d[\d.,/:-]*", "#", text)).strip()


def classify_gs(rows: list[list[object]]):
    try:
        h = header_row(rows, ["tradenontrade", "activity", "netamount"])
    except Layout:
        if any(norm(v).upper() == "NO DATA" for r in rows for v in r):
            raise NoData from None
        raise
    header = [key(v) for v in rows[h]]
    c_sec, c_act = col(header, "tradenontrade"), col(header, "activity")
    c_qty, c_px, c_amt = col(header, "tradequantity"), col(header, "tradeprice"), col(header, "netamount")
    yield [norm(v) for v in rows[h]]
    for n, r in enumerate(rows[h + 1:], start=h + 2):
        r = list(r) + [None] * (len(header) - len(r))
        if all(is_blank(v) for v in r):
            continue
        sec, act = norm(r[c_sec]), norm(r[c_act])
        yield r, n, rule_gs(sec, act, num(r[c_qty]), num(r[c_px])), (_shape(sec), _shape(act)), num(r[c_amt])


def _nomura_activity(act: str) -> str:
    """Nomura puts free text (position, security, rate) in the activity; keep only its kind."""
    a = act.upper()
    if a.startswith("CASH PAYMENT"):
        kind = "dividend" if "DIV ON" in a else "corporate action" if "CA:" in a else "other"
        return f"Cash Payment Pos <position text> ({kind})"
    return _shape(act)


def classify_nom(rows: list[list[object]]):
    h = header_row(rows, ["tradenontrade", "activity", "netamount"])
    header = [key(v) for v in rows[h]]
    c_sec, c_act = col(header, "tradenontrade"), col(header, "activity")
    c_qty, c_px, c_amt = col(header, "tradequantity"), col(header, "tradeprice"), col(header, "netamount")
    yield [norm(v) for v in rows[h]]
    for n, r in enumerate(rows[h + 1:], start=h + 2):
        r = list(r) + [None] * (len(header) - len(r))
        if all(is_blank(v) for v in r):
            continue
        sec, act = norm(r[c_sec]), norm(r[c_act])
        yield r, n, rule_nom(sec, act, num(r[c_qty]), num(r[c_px])), (_shape(sec), _nomura_activity(act)), num(r[c_amt])


def classify_ms(rows: list[list[object]]):
    h = header_row(rows, ["mainaccountnumber", "activity", "producttype"])
    raw = [norm(v) for v in rows[h]]
    header = [key(v) for v in raw]
    c_act = col(header, "activity")
    c_pt = header.index("producttype") if "producttype" in header else col(header, "producttype")
    c_pd = col(header, "producttypedesc")
    c_amt = col(header, "netamtsettle")
    # three "category" columns share one header apart from a final digit. The one holding only
    # Trade / Journal is the trade flag; of the other two the first is the broad category and the
    # second the specific one. Found by content so the digit order does not matter.
    trio = None
    for i, hname in enumerate(header):
        if hname[-1:].isdigit():
            same = [k for k, other in enumerate(header) if other[:-1] == hname[:-1] and other[-1:].isdigit()]
            if len(same) == 3:
                trio = same
                break
    if trio is None:
        raise Layout("category columns")
    flags = [k for k in trio
             if {norm(r[k]).upper() for r in rows[h + 1:] if k < len(r) and not is_blank(r[k])} <= {"TRADE", "JOURNAL"}]
    filled = any(not is_blank(r[k]) for r in rows[h + 1:] for k in trio if k < len(r))
    if not flags or (filled and len(flags) != 1):
        raise Layout("category columns")
    c3 = flags[-1]
    c1, c2 = [k for k in trio if k != c3]
    yield raw
    for n, r in enumerate(rows[h + 1:], start=h + 2):
        r = list(r) + [None] * (len(header) - len(r))
        if all(is_blank(v) for v in r):
            continue
        vals = [norm(r[i]) for i in (c_act, c1, c2, c3, c_pt, c_pd)]
        # corporate action journals carry the security name in the activity text
        act = "<security text>" if vals[1].upper() == "CORPORATE ACTIONS" == vals[2].upper() else _shape(vals[0])
        yield r, n, rule_ms(*vals), (act, *vals[1:]), num(r[c_amt])


HANDLERS = {"gs": (classify_gs, GS_SHEET), "nomura": (classify_nom, NOM_SHEET), "ms": (classify_ms, "csv")}
LABELS = {"gs": ["section", "activity"], "nomura": ["section", "activity"],
          "ms": ["activity type", "category a", "category b", "trade or journal", "product type", "product type desc"]}
MANY = 25      # masked catalogue: more distinct values than this in one position are shown as one line


def detect(path: Path) -> str | None:
    ext = path.suffix.lower()
    if ext == ".csv":
        with open(path, "rb") as fh:
            head = fh.read(4096).decode("latin-1")
        if "mainaccountnumber" not in key(head.splitlines()[0] if head else ""):
            return None
        # the raw per-account extract ends with a "Count=n" trailer; combined working files do not
        with open(path, "rb") as fh:
            fh.seek(max(0, path.stat().st_size - 2048))
            tail = [ln for ln in fh.read().decode("latin-1").splitlines() if ln.strip(" ,\"")]
        return "ms" if tail and tail[-1].lstrip(" \"").lower().startswith("count=") else None
    if ext in (".xls", ".xlsx"):
        names = sheet_names(path)
        if GS_SHEET in names:
            return "gs"
        if NOM_SHEET in names:
            return "nomura"
    return None


def cell(v: object) -> object:
    if isinstance(v, dt.datetime):
        return v.strftime("%Y-%m-%d") if (v.hour, v.minute, v.second) == (0, 0, 0) else v.isoformat(sep=" ")
    if isinstance(v, float) and v == int(v) and abs(v) < 1e15:
        return int(v)
    return "" if v is None else v


def path_date(rel: Path) -> str:
    """Business date of a file: an 8-digit folder name, else 8 digits in the file name."""
    for part in reversed(rel.parts[:-1]):
        if re.fullmatch(r"(19|20)\d{6}", part):
            return part
    m = re.search(r"(?<!\d)((?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))(?!\d)", rel.name)
    return m.group(1) if m else ""


class Writers:
    """One csv per PB, year, layout and subset, opened on first use."""

    def __init__(self, out: Path, mode: str) -> None:
        self.out, self.mode, self.files, self.layouts = out, mode, {}, {}

    def layout(self, pb: str, header: list[str]) -> int:
        return self.layouts.setdefault((pb, tuple(header)), sum(1 for k in self.layouts if k[0] == pb) + 1)

    def write(self, pb: str, year: str, lay: int, header: list[str], cls: str, row: list[object]) -> None:
        subsets = [] if self.mode == "none" else ["misc"] if self.mode == "misc" else ["all", "normal", "misc"]
        for sub in subsets:
            if sub == "normal" and cls not in NORMAL or sub == "misc" and cls != "misc":
                continue
            k = (pb, year, lay, sub)
            if k not in self.files:
                fh = open(self.out / f"{pb}_{year or 'nodate'}_L{lay}_{sub}.csv", "w", newline="", encoding="utf-8-sig")
                w = csv.writer(fh)
                w.writerow(ADDED + header)
                self.files[k] = (fh, w)
            self.files[k][1].writerow(row)

    def close(self) -> None:
        for fh, _ in self.files.values():
            fh.close()


def run(args: argparse.Namespace) -> int:
    src, out = paths.resolve(args.src), paths.resolve(args.out)
    NAV_MAP, KNOWN, sanitised = paths.resolve(args.nav_map), paths.resolve(args.decisions), paths.resolve(args.summaries)
    if out == src or src in out.parents:
        print("REFUSED: the output folder may not be inside the source folder")
        return 2
    if not src.is_dir():
        print(f"REFUSED: source folder not found: {paths.show(src)}  (set --src, or pb_source in paths.ini)")
        return 2
    print(f"source:    {paths.show(src)}")
    print(f"output:    {paths.show(out)}")
    print(f"decisions: {paths.show(KNOWN)}" + ("" if KNOWN.exists() else "  NOT FOUND: new combinations will not be held for review"))
    print(f"nav map:   {paths.show(NAV_MAP)}" + ("" if NAV_MAP.exists() else "  NOT FOUND: the NAV columns will be left empty"), flush=True)
    out.mkdir(parents=True, exist_ok=True)
    tag = f"_{args.tag}" if args.tag else ""

    counts: Counter = Counter()
    by_year: Counter = Counter()
    files: Counter = Counter()
    ignored: Counter = Counter()
    seen_hash: set = set()
    cat: dict[tuple, dict] = {}          # (pb, class, reason, review, label) -> stats
    lay_stats: dict[tuple, dict] = {}
    new_combos: Counter = Counter()
    writers = Writers(out, args.write)
    done = 0
    nav: dict[tuple, list[str]] = {}     # (pb, misc reason) -> NAV column, basis, lag, confidence
    if NAV_MAP.exists():
        with open(NAV_MAP, encoding="utf-8-sig", newline="") as fh:
            for m in csv.DictReader(fh):
                nav[(m["pb"], m["misc_reason"])] = [m["nav_column"], m["basis"], m["lag_weekdays"], m["confidence"]]
    known: set = set()                   # combinations of category values the reviewer has seen
    if KNOWN.exists():
        with open(KNOWN, encoding="utf-8-sig", newline="") as fh:
            known = {(m["pb"], m["label"]) for m in csv.DictReader(fh)}

    try:
        for path in sorted(p for p in src.rglob("*") if p.is_file()):
            done += 1
            if done % 5000 == 0:
                print(f"... {done} files looked at", flush=True)
            rel = path.relative_to(src)
            if path.name.startswith("~$") or any(part.lower() in SKIP_DIRS for part in rel.parts[:-1]):
                files["skipped (processed folder or lock file)"] += 1
                continue
            ext = path.suffix.lower()
            if ext not in (".csv", ".xls", ".xlsx"):
                files["not a PB activity file"] += 1
                ignored[(ext, "")] += 1
                continue
            try:
                pb = detect(path)
            except Exception:  # noqa: BLE001
                files["unreadable"] += 1
                continue
            if pb is None:
                files["not a PB activity file"] += 1
                ignored[(ext, re.sub(r"\d+", "#", path.name))] += 1
                continue
            handler, sheet = HANDLERS[pb]
            try:
                rows = dict(read_tables(path, {sheet} if sheet != "csv" else None))[sheet]
                # the same table twice in one folder is a repeated download, e.g. "name (1).xls"
                digest = hashlib.blake2b(repr((str(path.parent), rows)).encode("utf-8", "replace"), digest_size=16).digest()
                if digest in seen_hash:
                    files[f"{pb}: duplicate of a file already read"] += 1
                    continue
                seen_hash.add(digest)
                it = handler(rows)
                header = next(it)
                day = path_date(rel)
                year = day[:4]
                lay = writers.layout(pb, header)
                ls = lay_stats.setdefault((pb, lay), {"files": 0, "first": day or "9", "last": day, "cols": len(header)})
                ls["files"] += 1
                if day:
                    ls["first"], ls["last"] = min(ls["first"], day), max(ls["last"], day)
                for r, n, (cls, reason, review), label, amount in it:
                    if known and cls != "not_a_transaction" and (pb, "|".join(label)) not in known:
                        # never reviewed: hold it as misc, whatever the rule said
                        reason = f"new combination, not yet reviewed ({cls}: {reason})" if cls != "misc" else reason
                        cls, review = "misc", True
                        new_combos[pb] += 1
                    base_reason = reason[:-9] if reason.endswith(" (cancel)") else reason
                    writers.write(pb, year, lay, header, cls,
                                  [pb, day, str(rel), n, cls, "TRUE" if cls == "misc" else "FALSE", reason,
                                   "TRUE" if review else "FALSE"]
                                  + (nav.get((pb, base_reason), ["not mapped", "", "", ""]) if cls == "misc" else ["", "", "", ""])
                                  + [cell(v) for v in r[:len(header)]])
                    counts[(pb, cls, reason, review)] += 1
                    by_year[(pb, year or "no date", "misc" if cls == "misc" else "normal" if cls in NORMAL else "not_a_transaction")] += 1
                    c = cat.setdefault((pb, cls, reason, review, label),
                                       {"rows": 0, "amount": 0, "pos": 0, "neg": 0, "dates": set()})
                    c["rows"] += 1
                    c["amount"] += bool(amount)
                    c["pos"] += amount > 0
                    c["neg"] += amount < 0
                    if day:
                        c["dates"].add(day)
                files[f"{pb}: read"] += 1
            except NoData:
                files[f"{pb}: report says NO DATA"] += 1
            except Layout:
                files[f"{pb}: layout not recognised (skipped)"] += 1
            except Exception as exc:  # noqa: BLE001
                files[f"{pb}: error {type(exc).__name__} (skipped)"] += 1
    finally:
        writers.close()

    # ---- catalogue for the reviewer (real labels, local)
    import openpyxl
    book = openpyxl.Workbook()
    book.remove(book.active)
    for pb in HANDLERS:
        lines = sorted((k, v) for k, v in cat.items() if k[0] == pb)
        if not lines:
            continue
        ws = book.create_sheet(pb)
        ws.append(LABELS[pb] + ["class", "misc reason", "review", "rows", "rows with cash amount", "amount positive",
                                "amount negative", "days seen", "first date", "last date",
                                "DECISION (normal / misc / not cash)", "NAV column", "notes"])
        for (_, cls, reason, review, label), v in sorted(lines, key=lambda kv: (kv[0][1], -kv[1]["rows"])):
            ds = sorted(v["dates"])
            ws.append(list(label) + [cls, reason, "TRUE" if review else "", v["rows"], v["amount"], v["pos"], v["neg"],
                                     len(ds), ds[0] if ds else "", ds[-1] if ds else "", "", "", ""])
        ws.freeze_panes = "A2"
    if book.worksheets:
        try:
            book.save(out / "catalogue.xlsx")
        except PermissionError:          # the reviewer has it open in Excel: leave it, write alongside
            book.save(out / f"catalogue_{dt.datetime.now():%Y%m%d_%H%M%S}.xlsx")
            print("catalogue.xlsx is open elsewhere; a new dated copy was written next to it")

    # ---- masked outputs: counts only; any text taken from the files is masked before it is shown
    from extract_structure import Masker, load_allowlist, load_key, safety_scan
    allow = load_allowlist()
    masker = Masker(load_key(), allow)

    def shown(value: str, days: int) -> str:
        """Category words in clear only if on the allowlist and seen on 3 or more days; else tokens."""
        if value.startswith("<") and value.endswith(">"):
            return value
        if days >= 3:
            return masker.text(value, 80)
        return " ".join(masker.tok(w) if re.search(r"[A-Za-z]", w) else "#" for w in re.findall(r"[A-Za-z]+|\d+", value)) or "-"

    L = [f"# PB CLASSIFICATION SUMMARY{tag} (counts only)", "", "## FILES"]
    L += [f"  {n} | {k}" for k, n in sorted(files.items())]
    L += ["", "## COLUMN LAYOUTS (pb | layout | files | columns | first date | last date)"]
    for (pb, lay), v in sorted(lay_stats.items()):
        L.append(f"  {pb} | L{lay} | {v['files']} | {v['cols']} | {v['first'] if v['first'] != '9' else '-'} | {v['last'] or '-'}")
    L += ["", "## ROWS BY PB | CLASS | REASON | REVIEW"]
    for (pb, cls, reason, review), n in sorted(counts.items()):
        L.append(f"  {n} | {pb} | {cls} | {reason or '-'} | {'review' if review else '-'}")
    L += ["", "## ROWS IN COMBINATIONS NOT YET REVIEWED, HELD AS MISC (rows | pb)"]
    L += [f"  {n} | {pb}" for pb, n in sorted(new_combos.items())] or ["  0"]
    L += ["", "## ROWS BY PB | YEAR | GROUP"]
    for (pb, y, grp), n in sorted(by_year.items()):
        L.append(f"  {n} | {pb} | {y} | {grp}")
    L += ["", "## FILES NOT TREATED AS PB ACTIVITY (count | type | name pattern, masked; top 40)"]
    for (ext, pat), n in ignored.most_common(40):
        L.append(f"  {n} | {masker.text(ext.lstrip('.'), 12) or '-'} | {masker.text(pat, 120) if pat else '-'}")

    C = [f"# PB CATALOGUE{tag} (masked; one line per combination of category values)", "",
         "columns: rows | with cash amount | amount positive | amount negative | days seen | first | last | review | values", ""]
    for pb in HANDLERS:
        groups: dict[tuple, list] = {}
        for (p, cls, reason, review, label), v in cat.items():
            if p == pb:
                groups.setdefault((cls, reason, review), []).append((label, v))
        for (cls, reason, review), items in sorted(groups.items()):
            C.append(f"## {pb} | {cls} | {reason or '-'}")
            # a position with very many distinct values is free text: show it as one line
            for pos in range(len(LABELS[pb])):
                if len({lab[pos] for lab, _ in items}) > MANY:
                    merged: dict[tuple, dict] = {}
                    for lab, v in items:
                        k = lab[:pos] + ("<many values>",) + lab[pos + 1:]
                        m = merged.setdefault(k, {"rows": 0, "amount": 0, "pos": 0, "neg": 0, "dates": set()})
                        for f in ("rows", "amount", "pos", "neg"):
                            m[f] += v[f]
                        m["dates"] |= v["dates"]
                    items = list(merged.items())
            for lab, v in sorted(items, key=lambda kv: -kv[1]["rows"]):
                ds = sorted(v["dates"])
                C.append(f"  {v['rows']} | {v['amount']} | {v['pos']} | {v['neg']} | {len(ds)} | {ds[0] if ds else '-'} | "
                         f"{ds[-1] if ds else '-'} | {'review' if review else '-'} | "
                         + " / ".join(shown(x, len(ds)) if x else "-" for x in lab))
            C.append("")

    own = set(re.findall(r"[a-z]+", Path(__file__).read_text(encoding="utf-8").lower()))  # rule labels in this file
    own |= set(re.findall(r"[a-z]+", tag.lower()))                                        # the --tag given on the command line
    sanitised.mkdir(parents=True, exist_ok=True)
    for name, lines in ((f"pb_classification_summary{tag}.txt", L), (f"pb_catalogue{tag}.txt", C)):
        bad = safety_scan(lines, allow | own)
        if bad:
            print(f"{name} not written: {bad} item(s) failed the output scan")
        else:
            (sanitised / name).write_text("\n".join(lines) + "\n", encoding="ascii")
    total: Counter = Counter()
    for (pb, cls, _, review), n in counts.items():
        total[(pb, cls)] += n
        if review:
            total[(pb, "flagged for review")] += n
    for k, n in sorted(files.items()):
        print(f"files  {n:>7}  {k}")
    for (pb, cls), n in sorted(total.items()):
        print(f"rows   {n:>7}  {pb}  {cls}")
    print(f"catalogue lines: {len(cat)}")
    print(f"output: {out}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cfg = paths.load()
    ap.add_argument("--src", default=str(cfg["pb_source"]), help="folder of PB files to read, sub-folders included (never written to)")
    ap.add_argument("--out", default=str(cfg["output"]), help="local output folder")
    ap.add_argument("--decisions", default=str(cfg["decisions"]), help="reviewed combinations (pb_decisions.csv)")
    ap.add_argument("--nav-map", dest="nav_map", default=str(cfg["nav_map"]), help="NAV column per misc category (nav_map.csv)")
    ap.add_argument("--summaries", default=str(cfg["masked_summaries"]), help="folder for the counts-only summaries")
    ap.add_argument("--write", choices=["all", "misc", "none"], default="all", help="which row files to write")
    ap.add_argument("--tag", default="", help="suffix for the masked summary and catalogue file names")
    args = ap.parse_args()
    try:
        return run(args)
    except Exception as exc:  # noqa: BLE001
        # type and line only: the message may contain file content
        tb = traceback.extract_tb(exc.__traceback__)
        mine = [f for f in tb if f.filename == __file__] or tb
        print(f"ERROR: {type(exc).__name__} at line {mine[-1].lineno}")
        return 4


if __name__ == "__main__":
    sys.exit(main())
