"""Desensitised structure extract of an Excel workbook. Runs locally only.

Reads the workbook through Excel (read-only, macros disabled, links not updated) and writes a
text file that describes sheets, labels and formulas with every value removed:

* numeric / date / boolean constants  -> only their type and count
* text (labels, sheet names, names, string literals, file paths) -> words on the allowlist stay,
  every other word becomes a token ``~xxxxxx`` (HMAC), every digit run becomes ``#``
* numbers inside formulas -> ``<num>`` unless a small whole number (0..366) or a power of ten;
  anything followed by ``%`` is always ``<num>``

The console shows counts only. The token lookup and error logs stay in ``private_data/``.
The output is scanned before it is written; if anything not allowlisted is found, nothing is written.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import re
import secrets
import sys
import traceback
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "private_data"
OUT = ROOT / "out" / "sanitised"
ALLOWLIST = Path(__file__).with_name("allowlist.txt")
DOMAIN = "ops_sn|v1|"

HEADER_ROWS = 12          # text in the first rows of a sheet is always listed
COL_TEXT_CAP = 60         # a column with more text cells than this is summarised
SHEET_TEXT_CAP = 1500
COL_FORMULA_CAP = 60      # distinct formulas listed per column
SHEET_FORMULA_CAP = 3000
CHUNK_ROWS = 20000
TEXT_LIMIT = 80

FUNCS = set("""
ABS ACCRINT AGGREGATE AND AVERAGE AVERAGEIF AVERAGEIFS CEILING CHOOSE CHOOSECOLS CHOOSEROWS CLEAN
COLUMN COLUMNS CONCAT CONCATENATE COUNT COUNTA COUNTBLANK COUNTIF COUNTIFS CUMIPMT DATE DATEDIF
DATEVALUE DAY DAYS DAYS360 EDATE EOMONTH EXACT EXP FALSE FILTER FIND FLOOR GETPIVOTDATA HLOOKUP
HOUR HYPERLINK IF IFERROR IFNA IFS INDEX INDIRECT INT ISBLANK ISERR ISERROR ISNA ISNUMBER ISTEXT
LARGE LEFT LEN LET LN LOG LOOKUP LOWER MATCH MAX MAXIFS MEDIAN MID MIN MINIFS MINUTE MOD MONTH
MROUND N NA NETWORKDAYS NOT NOW NPV OFFSET OR POWER PRODUCT PROPER RAND RANK REPLACE REPT RIGHT
ROUND ROUNDDOWN ROUNDUP ROW ROWS SEARCH SECOND SEQUENCE SIGN SMALL SORT SORTBY SQRT STDEV SUBSTITUTE
SUBTOTAL SUM SUMIF SUMIFS SUMPRODUCT SWITCH T TEXT TEXTJOIN TIME TODAY TRANSPOSE TRIM TRUE TRUNC
UNIQUE UPPER VALUE VLOOKUP WEEKDAY WEEKNUM WORKDAY XIRR XLOOKUP XMATCH XNPV YEAR YEARFRAC ANCHORARRAY
SINGLE IRR PMT RATE FV PV NUMBERVALUE TEXTBEFORE TEXTAFTER TEXTSPLIT VSTACK HSTACK TAKE DROP LAMBDA
ADDRESS AREAS CELL INFO ISFORMULA ISODD ISEVEN ISLOGICAL ISREF TYPE BDP BDH BDS
""".split())

_WORD_SPLIT = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
_TEXT_TOKENS = re.compile(r"[A-Za-z]+|\d+|[^\x00-\x7f]+|[\s\S]")
_ERR = r"#(?:N/A|REF!|VALUE!|DIV/0!|NAME\?|NUM!|NULL!|SPILL!|CALC!)"
_FORMULA_TOKENS = re.compile(
    r'(?P<str>"(?:[^"]|"")*")'
    r"|(?P<qsheet>'(?:[^']|'')*'!)"
    r"|(?P<brk>\[[^\[\]]*\])"
    r"|(?P<err>" + _ERR + r")"
    r"|(?P<ident>[A-Za-z_$\\][A-Za-z0-9_.$\\]*)"
    r"|(?P<num>[0-9]+\.?[0-9]*(?:[eE][+-]?[0-9]+)?|\.[0-9]+)"
    r"|(?P<uni>[^\x00-\x7f]+)"
    r"|(?P<other>[\s\S])"
)
_CELL_REF = re.compile(r"^\$?[A-Z]{1,3}\$?\d{1,7}$")
_COL_REF = re.compile(r"^\$?[A-Z]{1,3}$")
_ROW_REF = re.compile(r"^\$?\d{1,7}$")
_KEEP_INTS = {10 ** k for k in range(1, 10)}


class Unsafe(Exception):
    pass


def load_allowlist() -> set[str]:
    words: set[str] = set()
    for line in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0]
        words.update(w.lower() for w in line.split())
    return words


def load_key() -> bytes:
    path = PRIVATE / "keys" / "hmac.key"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(secrets.token_bytes(32))
    data = path.read_bytes()
    if len(data) != 32:
        raise Unsafe("key invalid length")
    return data


def _join_limited(parts: list[str], limit: int, marker: str) -> str:
    """Join whole parts up to the limit, so no word or token is ever cut in half."""
    total, kept = 0, []
    for part in parts:
        if total + len(part) > limit:
            return "".join(kept) + marker
        kept.append(part)
        total += len(part)
    return "".join(kept)


class Masker:
    def __init__(self, key: bytes, allow: set[str]) -> None:
        self._key = key
        self.allow = allow
        self.lookup: dict[str, list[str]] = {}
        self.sheet_alias: dict[str, str] = {}
        self.ext_alias: "OrderedDict[str, str]" = OrderedDict()
        self.ext_original: dict[str, str] = {}
        self.patterns: dict[str, set] = {}
        self.deps: dict[str, dict[str, int]] = {}
        self.indirect: dict[str, int] = {}

    def tok(self, value: str) -> str:
        digest = hmac.new(self._key, (DOMAIN + value.lower()).encode("utf-8"), hashlib.sha256)
        token = "~" + digest.hexdigest()[:6]
        seen = self.lookup.setdefault(token, [])
        if value not in seen:
            seen.append(value)
        return token

    def word(self, w: str) -> str:
        if len(w) == 1 or w.lower() in self.allow:
            return w
        return self.tok(w)

    def text(self, s: object, limit: int = TEXT_LIMIT) -> str:
        s = str(s)
        out: list[str] = []
        for m in _TEXT_TOKENS.finditer(s):
            t = m.group(0)
            if t[0].isascii() and t[0].isalpha():
                parts = _WORD_SPLIT.findall(t)
                out.append("".join(self.word(p) for p in parts) if "".join(parts) == t else self.tok(t))
            elif t[0].isdigit():
                out.append("#")
            elif not t.isascii():
                out.append(self.tok(t))
            elif t in "\r\n\t" or ord(t) < 32:
                out.append(" ")
            else:
                out.append(t)
        return _join_limited(out, limit, "...")

    def ext(self, book_path: str) -> str:
        key = book_path.strip().lower().replace("/", "\\")
        if key not in self.ext_alias:
            self.ext_alias[key] = f"EXT{len(self.ext_alias) + 1}"
            self.ext_original[self.ext_alias[key]] = book_path
        return self.ext_alias[key]

    def sheetref(self, content: str) -> str:
        content = content.replace("''", "'")
        m = re.match(r"^(.*)\[([^\]]*)\](.*)$", content)
        if m:
            path, book, sheet = m.groups()
            alias = f"[ext{book}]" if book.isdigit() and not path else f"[{self.ext(path + book)}]"
            return f"'{alias}{self.text(sheet)}'!"
        if content in self.sheet_alias:
            return f"'{self.sheet_alias[content]}'!"
        return f"'{self.text(content)}'!"

    def number(self, t: str, prev: str, nxt: str) -> str:
        if prev == ":" or nxt == ":":
            return t  # row reference such as 1:5
        if nxt == "%":
            return "<num>"
        if t.isdigit():
            n = int(t)
            if 0 <= n <= 366 or n in _KEEP_INTS:
                return t
        return "<num>"

    def formula(self, f: str, limit: int = 600) -> str:
        out: list[str] = []
        for m in _FORMULA_TOKENS.finditer(f):
            kind, t = m.lastgroup, m.group(0)
            prev = f[m.start() - 1] if m.start() else ""
            nxt = f[m.end()] if m.end() < len(f) else ""
            if kind == "str":
                out.append('"' + self.text(t[1:-1].replace('""', '"'), 60).replace('"', "'") + '"')
            elif kind == "qsheet":
                out.append(self.sheetref(t[1:-2]))
            elif kind == "brk":
                inner = t[1:-1]
                out.append(f"[ext{inner}]" if inner.isdigit() else "[" + self.text(inner, 60) + "]")
            elif kind == "err":
                out.append(t)
            elif kind == "ident":
                if nxt == "!":
                    out.append(self.sheetref(t)[:-1])
                elif nxt == "(":
                    name = re.sub(r"^(_xlfn\.|_xlws\.|_xludf\.)+", "", t).upper()
                    out.append(name if name in FUNCS else "fn" + self.tok(name))
                elif _CELL_REF.match(t) or _ROW_REF.match(t) or t in ("TRUE", "FALSE"):
                    out.append(t)
                elif _COL_REF.match(t) and (prev == ":" or nxt == ":"):
                    out.append(t)
                else:
                    out.append(self.text(t.replace("$", ""), 60))
            elif kind == "num":
                out.append(self.number(t, prev, nxt))
            elif kind == "uni":
                out.append(self.tok(t))
            else:
                out.append(" " if t in "\r\n\t" else t)
        return _join_limited(out, limit, " ...<truncated>")


def col_letter(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def as_grid(v: object, nrows: int, ncols: int) -> tuple:
    if nrows == 1 and ncols == 1:
        return ((v,),)
    return v  # type: ignore[return-value]


def value_kind(v: object) -> str:
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, dt.datetime):
        return "date"
    if isinstance(v, int):
        return "err"  # COM returns cell errors as integers
    if isinstance(v, str):
        return "text"
    return "num"


class ColStats:
    __slots__ = ("formulas", "kinds", "texts", "text_count", "distinct", "err_results")

    def __init__(self) -> None:
        self.formulas: dict[str, list] = {}   # r1c1 -> [count, first_row, last_row, a1, result_kind]
        self.kinds: dict[str, list] = {}      # kind -> [count, first_row, last_row]
        self.texts: list[tuple[int, str]] = []
        self.text_count = 0
        self.distinct: set[str] = set()
        self.err_results = 0


_REF_ANY = re.compile(r"\$?\b[A-Z]{1,3}\$?[0-9]+\b|\$?\b[A-Z]{1,3}:\$?[A-Z]{1,3}\b")
_RAW_SHEET = re.compile(r"'((?:[^']|'')*)'!|\b([A-Za-z_][A-Za-z0-9_.]*)!")
ROW_TEXT_CAP = 14


def scan_sheet(ws, masker: Masker, alias: str) -> list[str]:
    ur = ws.UsedRange
    r0, c0, nr, nc = ur.Row, ur.Column, ur.Rows.Count, ur.Columns.Count
    cols = [ColStats() for _ in range(nc)]
    header_text: list[tuple[int, int, str]] = []

    for start in range(0, nr, CHUNK_ROWS):
        n = min(CHUNK_ROWS, nr - start)
        rng = ws.Range(ws.Cells(r0 + start, c0), ws.Cells(r0 + start + n - 1, c0 + nc - 1))
        fa = as_grid(rng.Formula, n, nc)
        fr = as_grid(rng.FormulaR1C1, n, nc)
        try:
            va = as_grid(rng.Value, n, nc)
        except Exception:  # noqa: BLE001  (dates Excel cannot convert)
            va = as_grid(rng.Value2, n, nc)
        for i in range(n):
            row = r0 + start + i
            fa_row, fr_row, va_row = fa[i], fr[i], va[i]
            for j in range(nc):
                f = fa_row[j]
                v = va_row[j]
                if isinstance(f, str) and f.startswith("=") and len(f) > 1:
                    st = cols[j]
                    key = fr_row[j]
                    rec = st.formulas.get(key)
                    if rec is None:
                        st.formulas[key] = [1, row, row, f, value_kind(v)]
                    else:
                        rec[0] += 1
                        rec[2] = row
                    if isinstance(v, int) and not isinstance(v, bool):
                        st.err_results += 1
                    continue
                kind = value_kind(v)
                if not kind:
                    continue
                st = cols[j]
                rec = st.kinds.get(kind)
                if rec is None:
                    st.kinds[kind] = [1, row, row]
                else:
                    rec[0] += 1
                    rec[2] = row
                if kind == "text":
                    st.text_count += 1
                    if len(st.distinct) < 5000:
                        st.distinct.add(v)
                    if row < r0 + HEADER_ROWS:
                        header_text.append((row, j, v))
                    elif len(st.texts) <= COL_TEXT_CAP:
                        st.texts.append((row, v))

    lines: list[str] = []
    last = f"{col_letter(c0 + nc - 1)}{r0 + nr - 1}"
    n_formula = sum(r[0] for st in cols for r in st.formulas.values())
    n_const = sum(r[0] for st in cols for r in st.kinds.values())
    lines.append(f"used {col_letter(c0)}{r0}:{last} ({nr} rows x {nc} cols); "
                 f"formula cells {n_formula}; constant cells {n_const}")

    try:
        for lo in ws.ListObjects:
            lines.append(f"table: {masker.text(lo.Name)} range {lo.Range.Address.replace('$', '')}")
    except Exception:  # noqa: BLE001
        pass
    try:
        for pt in ws.PivotTables():
            try:
                src = masker.formula(str(pt.SourceData), 200)
            except Exception:  # noqa: BLE001
                src = "?"
            lines.append(f"pivot: {masker.text(pt.Name)} source {src}")
    except Exception:  # noqa: BLE001
        pass

    # text cells: header zone plus short label columns
    chosen: dict[int, list[tuple[int, str]]] = {}
    for row, j, v in header_text:
        chosen.setdefault(row, []).append((j, v))
    for j, st in enumerate(cols):
        if st.text_count - sum(1 for r, c, _ in header_text if c == j) <= COL_TEXT_CAP:
            for row, v in st.texts:
                chosen.setdefault(row, []).append((j, v))
    emitted = 0
    lines.append("TEXT:")
    for row in sorted(chosen):
        cells = sorted(chosen[row])
        if emitted + len(cells) > SHEET_TEXT_CAP:
            lines.append(f"  ... text truncated at cap {SHEET_TEXT_CAP}")
            break
        emitted += len(cells)
        cap = len(cells) if row < r0 + HEADER_ROWS else ROW_TEXT_CAP   # header rows are shown in full
        more = f" | +{len(cells) - cap} more" if len(cells) > cap else ""
        lines.append(f"  r{row}: " + " | ".join(
            f"{col_letter(c0 + j)}={masker.text(v, 60)}" for j, v in cells[:cap]) + more)

    lines.append("COLUMNS:")
    f_emitted = 0
    patterns: set = set()
    deps: dict[str, int] = {}
    indirect = 0
    for j, st in enumerate(cols):
        if not st.formulas and not st.kinds:
            continue
        letter = col_letter(c0 + j)
        # group formulas of the same shape (only the cell references differ)
        groups: list[list] = []
        for cnt, first, lastrow, a1, rk in sorted(st.formulas.values(), key=lambda r: r[1]):
            mf = masker.formula(a1)
            pat = _REF_ANY.sub("@", mf)
            patterns.add((letter, pat))
            if "INDIRECT(" in a1.upper():
                indirect += cnt
            for name in set(_RAW_SHEET.findall(a1)):
                key = name[0].replace("''", "'") or name[1]
                dep_alias = masker.sheet_alias.get(key)
                dep = dep_alias.split("_", 1)[0] if dep_alias else "other"
                deps[dep] = deps.get(dep, 0) + cnt
            if groups and groups[-1][0] == pat:
                g = groups[-1]
                g[1] += 1
                g[2] += cnt
                g[5], g[6] = mf, lastrow
            else:
                groups.append([pat, 1, cnt, first, mf, mf, lastrow, rk])
        parts = []
        for kind in ("num", "date", "text", "bool", "err"):
            rec = st.kinds.get(kind)
            if rec:
                extra = f", {len(st.distinct)} distinct" if kind == "text" and rec[0] > COL_TEXT_CAP else ""
                parts.append(f"{kind} x{rec[0]} (r{rec[1]}-r{rec[2]}{extra})")
        if st.formulas:
            total = sum(r[0] for r in st.formulas.values())
            parts.append(f"formula cells x{total}, {len(st.formulas)} distinct"
                         + (f", {st.err_results} with error result" if st.err_results else ""))
        lines.append(f"  {letter}: " + "; ".join(parts))
        if len(groups) > COL_FORMULA_CAP:
            lines.append(f"      ... {len(groups) - COL_FORMULA_CAP} more formula groups not listed")
            groups = sorted(sorted(groups, key=lambda g: -g[2])[:COL_FORMULA_CAP], key=lambda g: g[3])
        for pat, n_distinct, cnt, first, mf, mf_last, lastrow, rk in groups:
            if f_emitted >= SHEET_FORMULA_CAP:
                lines.append(f"      ... formulas truncated at cap {SHEET_FORMULA_CAP}")
                break
            f_emitted += 1
            span = f"{letter}{first}" if cnt == 1 else f"{letter}{first}..{letter}{lastrow} x{cnt}"
            if n_distinct == 1:
                lines.append(f"      {span} -> {rk or 'empty'} : {mf}")
            else:
                lines.append(f"      {span} [{n_distinct} formulas, same shape] -> {rk or 'empty'} : {mf}")
                lines.append(f"          last: {mf_last}")
    masker.patterns[alias] = patterns
    masker.deps[alias] = deps
    masker.indirect[alias] = indirect
    return lines


def safety_scan(lines: list[str], allow: set[str], reasons: dict | None = None) -> int:
    ok = allow | {f.lower() for f in FUNCS} | {"fn", "ext", "num", "xfa"}
    bad = 0
    reasons = reasons if reasons is not None else {}
    for line in lines:
        section = line.split(":", 1)[0].strip()[:1] or "-"
        before_line = bad
        if not line.isascii():
            bad += 1
            reasons["non_ascii"] = reasons.get("non_ascii", 0) + 1
            continue
        s = re.sub(r"~[0-9a-f]{6}", " ", line)
        s = re.sub(_ERR, " ", s)
        s = re.sub(r"\bEXT\d+\b", " ", s)
        s = re.sub(r"\$?\b[A-Z]{1,3}\$?\d+\b", " ", s)
        s = re.sub(r"\$?\b[A-Z]{1,3}:\$?[A-Z]{1,3}\b", " ", s)
        s = re.sub(r"\b[A-Z]{1,3}(?==|: |\.\.)", " ", s)
        s = re.sub(r"\.\.[A-Z]{1,3}", " ", s)
        for run in re.findall(r"[A-Za-z]+", s):
            parts = _WORD_SPLIT.findall(run)
            if "".join(parts) != run:
                bad += 1
                continue
            for w in parts:
                if len(w) > 1 and w.lower() not in ok:
                    bad += 1
        if bad > before_line:
            kind = ("formula_line" if " : =" in line else "heading" if line.startswith("#")
                    else "text_line" if "=" in line else "other_line")
            reasons[kind] = reasons.get(kind, 0) + (bad - before_line)
    return bad


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def run(workbook: Path) -> int:
    import win32com.client as wc  # local import: Windows + Excel only

    allow = load_allowlist()
    masker = Masker(load_key(), allow)
    before = sha256(workbook)

    xl = wc.DispatchEx("Excel.Application")
    wb = None
    lines: list[str] = []
    try:
        xl.Visible = False
        xl.DisplayAlerts = False
        xl.AutomationSecurity = 3      # macros disabled
        xl.EnableEvents = False
        xl.AskToUpdateLinks = False
        wb = xl.Workbooks.Open(str(workbook), UpdateLinks=0, ReadOnly=True, AddToMru=False)
        try:
            xl.Calculation = -4135     # manual
        except Exception:  # noqa: BLE001
            pass

        sheets = list(wb.Worksheets)
        for i, ws in enumerate(sheets, 1):
            masker.sheet_alias[ws.Name] = f"S{i:02d}_{masker.text(ws.Name, 40)}"

        lines.append("# Desensitised workbook structure")
        lines.append(f"sheets: {len(sheets)}; chart sheets: {wb.Charts.Count}; "
                     f"vba project present: {'yes' if wb.HasVBProject else 'no'}")
        lines.append("")
        lines.append("## SHEETS")
        vis = {-1: "visible", 0: "hidden", 2: "very hidden"}
        for ws in sheets:
            lines.append(f"  {masker.sheet_alias[ws.Name]} [{vis.get(ws.Visible, 'hidden')}]")

        for ws in sheets:
            lines.append("")
            lines.append(f"## SHEET {masker.sheet_alias[ws.Name]}")
            lines.extend(scan_sheet(ws, masker, masker.sheet_alias[ws.Name]))

        # which sheets each sheet reads from (formula cell counts), and who reads it
        lines.append("")
        lines.append("## DEPENDENCIES")
        used_by: dict[str, set] = {}
        for alias in masker.sheet_alias.values():
            short = alias.split("_", 1)[0]
            deps = {d: n for d, n in masker.deps.get(alias, {}).items() if d != short}
            for d in deps:
                used_by.setdefault(d, set()).add(short)
            reads = ", ".join(f"{d} x{n}" for d, n in sorted(deps.items(), key=lambda kv: -kv[1])[:40])
            ind = masker.indirect.get(alias, 0)
            lines.append(f"  {alias} reads from: {reads or 'none'}"
                         + (f"; INDIRECT formula cells x{ind}" if ind else ""))
        lines.append("")
        lines.append("## USED BY")
        for alias in masker.sheet_alias.values():
            short = alias.split("_", 1)[0]
            users = sorted(used_by.get(short, ()), key=lambda s: int(s[1:]))
            lines.append(f"  {alias} used by: {', '.join(users) if users else 'none'}")

        # sheets that share a layout with an earlier sheet
        lines.append("")
        lines.append("## SIMILARITY")
        aliases = list(masker.sheet_alias.values())
        for i, alias in enumerate(aliases):
            pa = masker.patterns.get(alias) or set()
            best, score = None, 0.0
            if pa:
                for other in aliases[:i]:
                    pb = masker.patterns.get(other) or set()
                    if pb:
                        s = len(pa & pb) / len(pa | pb)
                        if s > score:
                            best, score = other, s
            if best and score >= 0.5:
                lines.append(f"  {alias} similar to {best.split('_', 1)[0]} ({int(score * 100)}%); "
                             f"{len(pa)} formula shapes")
            else:
                lines.append(f"  {alias}: {len(pa)} formula shapes" + ("" if pa else " (no formulas)"))

        lines.append("")
        lines.append("## DEFINED NAMES")
        try:
            names = list(wb.Names)
            for nm in names[:300]:
                try:
                    lines.append(f"  {masker.text(nm.Name)} = {masker.formula(str(nm.RefersTo), 200)}")
                except Exception:  # noqa: BLE001
                    lines.append("  name: error")
            if len(names) > 300:
                lines.append(f"  ... {len(names) - 300} more names not listed")
        except Exception:  # noqa: BLE001
            lines.append("  error")

        lines.append("")
        lines.append("## EXTERNAL LINKS")
        try:
            for src in (wb.LinkSources(1) or ()):
                masker.ext(str(src))
        except Exception:  # noqa: BLE001
            pass
        for alias, original in masker.ext_original.items():
            p = original.replace("/", "\\")
            folder, _, fname = p.rpartition("\\")
            depth = folder.count("\\") + 1 if folder else 0
            lines.append(f"  {alias}: file {masker.text(fname)} (path depth {depth})")

        lines.append("")
        lines.append("## CONNECTIONS AND QUERIES")
        try:
            for cn in wb.Connections:
                lines.append(f"  connection: {masker.text(cn.Name)} type {int(cn.Type)}")
        except Exception:  # noqa: BLE001
            pass
        try:
            for q in wb.Queries:
                lines.append(f"  query: {masker.text(q.Name)} : {masker.text(q.Formula, 600)}")
        except Exception:  # noqa: BLE001
            pass
    finally:
        try:
            if wb is not None:
                wb.Close(SaveChanges=False)
        finally:
            xl.Quit()

    unchanged = sha256(workbook) == before
    reasons: dict = {}
    bad = safety_scan(lines, allow, reasons)
    if bad:
        print(f"REFUSED: {bad} item(s) failed the output scan; nothing written; by kind: {reasons}")
        return 3

    OUT.mkdir(parents=True, exist_ok=True)
    out_path = OUT / "workbook_structure.txt"
    out_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    (PRIVATE / "lookup").mkdir(parents=True, exist_ok=True)
    (PRIVATE / "lookup" / "tokens.json").write_text(json.dumps(
        {"tokens": masker.lookup, "sheets": masker.sheet_alias, "external": masker.ext_original},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"written: {len(lines)} lines, {out_path.stat().st_size} bytes; "
          f"tokens: {len(masker.lookup)}; workbook unchanged: {'yes' if unchanged else 'NO'}")
    return 0


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: extract_structure.py <workbook>")
        return 2
    try:
        return run(Path(sys.argv[1]).resolve())
    except Exception as exc:  # noqa: BLE001
        # Type and line only; the message may contain workbook content.
        tb = traceback.extract_tb(exc.__traceback__)
        mine = [f for f in tb if f.filename == __file__] or tb
        print(f"ERROR: {type(exc).__name__} at line {mine[-1].lineno}")
        try:
            (PRIVATE / "logs").mkdir(parents=True, exist_ok=True)
            stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
            (PRIVATE / "logs" / f"error_{stamp}.log").write_text(
                "".join(traceback.format_exception(exc)), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return 4


if __name__ == "__main__":
    sys.exit(main())
