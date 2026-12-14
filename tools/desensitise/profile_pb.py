"""Desensitised profile of the prime broker (PB) files. Runs locally only.

Walks a PB folder (default ``private_data/pb``) read-only and writes ``out/sanitised/pb_profile.txt``:

* file-name patterns (digit runs -> ``#``) and counts per folder
* per file kind and sheet: masked header row, per-column type mix and distinct counts
* low-cardinality text columns: their distinct values, masked with the same allowlist / token
  scheme as ``extract_structure.py`` (allowlisted generic words stay, the rest become ``~xxxxxx``)
* optional cross-tabs of chosen columns (``--xtab KIND|SHEET|col,col,...``; col = 1-based index)
* overlap of rows between files and between date folders

No amounts, quantities, prices, names, tickers or account codes are written: numbers appear only as
counts of rows. The output is scanned before it is written; if the scan fails, nothing is written.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import traceback
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pb_filter"))
from pb_io import read_tables  # noqa: E402
from extract_structure import OUT, PRIVATE, ROOT, Masker, load_allowlist, load_key, safety_scan  # noqa: E402

VALUE_CAP = 60        # list every value of a text column with at most this many distinct values
TOP_WHEN_OVER = 12    # otherwise list only this many most common masked shapes
XTAB_CAP = 150
HEADER_SCAN_ROWS = 40

_NUM = re.compile(r"^[-+(]?[$]?\d[\d,]*\.?\d*(?:[eE][-+]?\d+)?\)?%?$|^[-+]?\.\d+$")
_DATE = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}|^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|^\d{1,2}[- ]?[A-Za-z]{3}[- ]?\d{2,4}$|^20\d{6}$")
_FDATE = [
    (re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)"), "ymd"),
    (re.compile(r"(?<!\d)(\d{1,2})-?([A-Za-z]{3})-?(\d{4}|\d{2})(?!\d)"), "dMy"),
    (re.compile(r"(?<!\d)(\d{2})-(\d{2})-(\d{4})(?!\d)"), "mdy"),
]
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def kind_of(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, (int, float)):
        return "" if v != v else "num"
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return "date"
    s = str(v).strip()
    if not s or s.lower() in ("nan", "nat", "none"):
        return ""
    if _NUM.match(s):
        return "num"
    if _DATE.match(s):
        return "date"
    return "text"


def file_dates(name: str) -> list[dt.date]:
    found = []
    for rx, how in _FDATE:
        for m in rx.finditer(name):
            try:
                if how == "ymd":
                    found.append(dt.date(int(m[1]), int(m[2]), int(m[3])))
                elif how == "dMy":
                    y = int(m[3])
                    found.append(dt.date(y + 2000 if y < 100 else y, _MONTHS[m[2].lower()], int(m[1])))
                else:
                    found.append(dt.date(int(m[3]), int(m[1]), int(m[2])))
            except (ValueError, KeyError):
                pass
    return found


def name_pattern(name: str) -> str:
    return re.sub(r"\d+", "#", name)


def find_header(rows: list[list[object]]) -> int:
    """Index of the header row: the first row that is mostly text and as wide as the table."""
    width = max((sum(1 for v in r if kind_of(v)) for r in rows[:2000]), default=0)
    for i, r in enumerate(rows[:HEADER_SCAN_ROWS]):
        kinds = [kind_of(v) for v in r]
        filled = [k for k in kinds if k]
        if len(filled) >= max(2, 0.6 * width) and sum(k == "text" for k in filled) >= 0.9 * len(filled):
            return i
    return 0


class Col:
    def __init__(self) -> None:
        self.kinds: Counter = Counter()
        self.values: Counter = Counter()
        self.nonzero = 0
        self.neg = 0


class Group:
    """All files of one kind (folder role + name pattern) and one sheet."""

    def __init__(self) -> None:
        self.files = 0
        self.rows = 0
        self.headers: Counter = Counter()
        self.header_at: Counter = Counter()
        self.preamble: Counter = Counter()
        self.cols: dict[int, Col] = defaultdict(Col)
        self.rows_per_file: list[int] = []
        self.row_files: dict[bytes, set] = defaultdict(set)
        self.row_folders: dict[bytes, set] = defaultdict(set)
        self.folder_rows: Counter = Counter()
        self.xtab: Counter = Counter()
        self.trailer: Counter = Counter()


def to_float(v: object) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = str(v).strip().replace(",", "").replace("$", "")
    neg = s.startswith("(") and s.endswith(")")
    try:
        f = float(s.strip("()%"))
    except ValueError:
        return None
    return -f if neg else f


def run(args: argparse.Namespace) -> int:
    base = Path(args.folder).resolve()
    allow = load_allowlist()
    masker = Masker(load_key(), allow)
    xtabs: dict[tuple[str, str], list[int]] = {}
    for spec in args.xtab or []:
        k, s, cols = spec.split("|")
        xtabs[(k, s)] = [int(c) for c in cols.split(",")]

    patterns: Counter = Counter()
    fdates: dict[tuple[str, str], list] = defaultdict(list)
    groups: dict[tuple[str, str], Group] = defaultdict(Group)
    sheets_seen: dict[str, Counter] = defaultdict(Counter)
    unreadable: Counter = Counter()

    for path in sorted(p for p in base.rglob("*") if p.is_file()):
        rel = path.relative_to(base).parts
        folder = rel[0] if len(rel) > 1 else "."
        role = "/".join(rel[1:-1]) if len(rel) > 1 else ""
        if path.name.startswith("~$"):
            patterns[(role, "<office lock file>")] += 1
            continue
        pat = name_pattern(path.name)
        kind = f"{role}|{pat}" if role else pat
        if args.by_folder and role:
            kind = role
        if args.only and args.only.lower() not in kind.lower():
            continue
        patterns[(role, pat)] += 1
        fdates[(folder, role)].extend(file_dates(path.name)[:1] or [None])
        if path.suffix.lower() not in (".csv", ".xls", ".xlsx", ".xlsm"):
            continue
        try:
            tables = read_tables(path)
        except Exception as exc:  # noqa: BLE001
            unreadable[(kind, type(exc).__name__)] += 1
            continue
        for sheet, rows in tables:
            sheets_seen[kind][sheet] += 1
            if args.sheet and sheet not in args.sheet and sheet != "csv":
                continue
            g = groups[(kind, sheet)]
            g.files += 1
            h = find_header(rows)
            g.header_at[h] += 1
            header = tuple(str(v).strip() if kind_of(v) else "" for v in (rows[h] if rows else []))
            g.headers[header] += 1
            for r in rows[:h]:
                g.preamble[tuple(masker.text(v, 40) if kind_of(v) == "text" else ("<" + kind_of(v) + ">" if kind_of(v) else "") for v in r)] += 1
            body = [r for r in rows[h + 1:] if any(kind_of(v) for v in r)]
            g.rows_per_file.append(len(body))
            g.rows += len(body)
            g.folder_rows[folder] += len(body)
            want = xtabs.get((kind, sheet))
            for r in body:
                filled = 0
                for i, v in enumerate(r):
                    k = kind_of(v)
                    c = g.cols[i]
                    c.kinds[k] += 1
                    if not k:
                        continue
                    filled += 1
                    if k == "text":
                        c.values[str(v).strip()] += 1
                    elif k == "num":
                        f = to_float(v)
                        if f:
                            c.nonzero += 1
                            c.neg += f < 0
                if filled <= max(2, len(header) // 5):
                    g.trailer[tuple(masker.text(v, 40) if kind_of(v) == "text" else ("<" + kind_of(v) + ">" if kind_of(v) else "") for v in r)] += 1
                digest = hashlib.blake2b(repr([None if not kind_of(v) else str(v) for v in r]).encode(), digest_size=10).digest()
                g.row_files[digest].add(path)
                g.row_folders[digest].add(folder)
                if want:
                    key = []
                    for i in want:
                        v = r[i - 1] if i - 1 < len(r) else None
                        k = kind_of(v)
                        if k == "text":
                            key.append(masker.text(str(v).strip(), 50))
                        elif k == "num":
                            f = to_float(v)
                            key.append("<zero>" if not f else "<neg>" if f < 0 else "<pos>")
                        else:
                            key.append("<" + k + ">" if k else "")
                    g.xtab[tuple(key)] += 1

    L: list[str] = ["# PB PROFILE (desensitised)", ""]
    L.append("## FILE NAME PATTERNS (count | sub folder | pattern)")
    for (role, pat), n in sorted(patterns.items()):
        L.append(f"  {n} | {masker.text(role, 60) or '.'} | {masker.text(pat, 200)}")
    L += ["", "## FILES PER DATE FOLDER (folder | sub folder | files | distinct dates in file names | earliest | latest)"]
    for (folder, role), ds in sorted(fdates.items()):
        real = sorted({d for d in ds if d})
        span = f"{real[0]:%Y%m%d} | {real[-1]:%Y%m%d}" if real else "- | -"
        L.append(f"  {folder} | {masker.text(role, 60) or '.'} | {len(ds)} | {len(real)} | {span}")
    if unreadable:
        L += ["", "## UNREADABLE"]
        for (kind, err), n in sorted(unreadable.items()):
            L.append(f"  {n} | {masker.text(kind, 200)} | {masker.text(err, 40)}")
    L += ["", "## SHEETS PER KIND"]
    for kind, sh in sorted(sheets_seen.items()):
        L.append(f"  {masker.text(kind, 200)}")
        for s, n in sh.most_common():
            L.append(f"      {n} files: sheet {masker.text(s, 60)}")

    for (kind, sheet), g in sorted(groups.items()):
        L += ["", f"## KIND {masker.text(kind, 200)} :: sheet {masker.text(sheet, 60)}"]
        rp = sorted(g.rows_per_file)
        L.append(f"  files {g.files}; data rows {g.rows}; rows per file min {rp[0]} median {rp[len(rp) // 2]} max {rp[-1]}; "
                 f"files with no rows {sum(1 for x in rp if x == 0)}")
        L.append(f"  header row position (0-based: files) {dict(g.header_at)}; distinct header layouts {len(g.headers)}")
        distinct = len(g.row_files)
        multi_file = sum(1 for s in g.row_files.values() if len(s) > 1)
        multi_folder = sum(1 for s in g.row_folders.values() if len(s) > 1)
        L.append(f"  distinct rows {distinct}; distinct rows found in more than one file {multi_file}; "
                 f"in more than one date folder {multi_folder}")
        L.append("  rows by date folder: " + ", ".join(f"{k}={v}" for k, v in sorted(g.folder_rows.items())))
        if g.preamble:
            L.append("  rows above header:")
            for row, n in g.preamble.most_common(12):
                L.append(f"      {n}x " + " | ".join(x for x in row if x))
        if g.trailer:
            L.append(f"  sparse rows in body (possible totals / footers), {sum(g.trailer.values())} rows, top shapes:")
            for row, n in g.trailer.most_common(8):
                L.append(f"      {n}x " + " | ".join(x for x in row if x))
        header = g.headers.most_common(1)[0][0] if g.headers else ()
        for i in sorted(g.cols):
            c = g.cols[i]
            name = masker.text(header[i], 60) if i < len(header) and header[i] else "(no header)"
            kinds = ", ".join(f"{k or 'blank'} {n}" for k, n in c.kinds.most_common())
            extra = f"; nonzero {c.nonzero}, negative {c.neg}" if c.kinds.get("num") else ""
            L.append(f"  col {i + 1} [{name}] {kinds}{extra}")
            if c.values:
                masked: Counter = Counter()
                for v, n in c.values.items():
                    masked[masker.text(v, 70)] += n
                if len(c.values) <= VALUE_CAP:
                    for v, n in masked.most_common():
                        L.append(f"        {n}x {v}")
                else:
                    L.append(f"        {len(c.values)} distinct values, {len(masked)} masked shapes; most common:")
                    for v, n in masked.most_common(TOP_WHEN_OVER):
                        L.append(f"        {n}x {v}")
        if g.xtab:
            cols = xtabs[(kind, sheet)]
            L.append(f"  cross-tab of cols {cols} ({len(g.xtab)} combinations):")
            for key, n in g.xtab.most_common(XTAB_CAP):
                L.append(f"      {n}x " + " | ".join(key))

    reasons: dict = {}
    bad = safety_scan(L, allow | {"zero", "neg", "html", "office", "lock", "nonzero", "blank", "bool", "tab", "xtab",
                                  "footers", "sparse", "body", "possible", "shapes", "above", "position", "based",
                                  "layouts", "found", "than", "one", "most", "common", "masked", "combinations",
                                  "earliest", "unreadable", "median", "kind", "profile", "patterns", "pattern",
                                  "cross", "top", "more", "possible", "csv", "xls", "xlsx", "xlsm", "txt"}, reasons)
    if bad:
        print(f"REFUSED: {bad} item(s) failed the output scan; nothing written; by kind: {reasons}")
        return 3
    OUT.mkdir(parents=True, exist_ok=True)
    out_path = OUT / args.out
    out_path.write_text("\n".join(L) + "\n", encoding="ascii")
    lookup_path = PRIVATE / "lookup" / "pb_tokens.json"
    lookup_path.parent.mkdir(parents=True, exist_ok=True)
    old = json.loads(lookup_path.read_text(encoding="utf-8")) if lookup_path.exists() else {}
    for k, v in masker.lookup.items():
        old[k] = sorted(set(old.get(k, [])) | set(v))
    lookup_path.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"written: {len(L)} lines to {out_path.relative_to(ROOT)}; tokens {len(masker.lookup)}; groups {len(groups)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", default=str(PRIVATE / "pb"))
    ap.add_argument("--only", help="only kinds containing this text")
    ap.add_argument("--sheet", action="append", help="only these sheet names (repeatable)")
    ap.add_argument("--xtab", action="append", help="KIND|SHEET|1,2,3  cross-tab of 1-based columns")
    ap.add_argument("--by-folder", action="store_true", help="treat all files of one sub folder as one kind")
    ap.add_argument("--out", default="pb_profile.txt")
    args = ap.parse_args()
    try:
        return run(args)
    except Exception as exc:  # noqa: BLE001
        tb = traceback.extract_tb(exc.__traceback__)
        mine = [f for f in tb if f.filename == __file__] or tb
        print(f"ERROR: {type(exc).__name__} at line {mine[-1].lineno}")
        try:
            (PRIVATE / "logs").mkdir(parents=True, exist_ok=True)
            stamp = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
            (PRIVATE / "logs" / f"error_{stamp}.log").write_text("".join(traceback.format_exception(exc)), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        return 4


if __name__ == "__main__":
    sys.exit(main())
