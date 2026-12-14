"""Read the reviewer's DECISION column from the catalogue. Runs locally only.

    python tools/pb_filter/read_decisions.py [catalogue.xlsx]

Default catalogue: out/pb_classified/history/catalogue.xlsx (opened read-only, never changed).

Writes
    private_data/lookup/pb_decisions.csv        one line per catalogue line with the decision (real labels, local)
    out/sanitised/pb_decisions_summary.txt      counts, and the lines where the decision differs from the
                                                script's class, with labels masked
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
sys.path.insert(0, str(HERE))
import paths  # noqa: E402

_CFG = paths.load()      # locations: tools/pb_filter/paths.ini, see paths.example.ini
DEFAULT = _CFG["output"] / "catalogue.xlsx"
DECISIONS = _CFG["decisions"]
SUMMARY = _CFG["masked_summaries"] / "pb_decisions_summary.txt"

NORMAL = {"equity_trade", "cfd_trade", "futures_trade", "futures_pnl", "fx_trade", "other_trade", "cfd_pnl"}
FIXED = ["class", "misc reason", "review", "rows", "rows with cash amount", "amount positive", "amount negative",
         "days seen", "first date", "last date"]


def decision_of(text: str) -> str:
    t = re.sub(r"[^a-z]+", " ", (text or "").lower()).strip()
    if not t:
        return "blank"
    if t in ("normal", "misc", "not cash"):
        return t
    if t in ("notcash", "non cash", "no cash"):
        return "not cash"
    for word in ("normal", "misc", "not cash"):          # a decision followed by a comment
        if t.startswith(word + " "):
            return word + " (with comment)"
    return "other text"


def script_view(cls: str) -> str:
    return "normal" if cls in NORMAL else "misc" if cls == "misc" else "not cash"


def main() -> int:
    import openpyxl
    from extract_structure import Masker, load_allowlist, load_key, safety_scan
    path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT
    allow = load_allowlist()
    masker = Masker(load_key(), allow)

    def shown(value: str, days: int) -> str:
        if value.startswith("<") and value.endswith(">"):
            return value
        if days >= 3:
            return masker.text(value, 80)
        return " ".join(masker.tok(w) if re.search(r"[A-Za-z]", w) else "#" for w in re.findall(r"[A-Za-z]+|\d+", value)) or "-"

    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out_rows = []
    agg: Counter = Counter()
    differs, others, nav_filled, notes_filled = [], Counter(), 0, 0
    for ws in book.worksheets:
        pb = ws.title
        rows = ws.iter_rows(values_only=True)
        header = [str(v or "").strip() for v in next(rows)]
        try:
            i_cls = header.index("class")
            i_dec = next(i for i, h in enumerate(header) if h.upper().startswith("DECISION"))
            i_nav = header.index("NAV column")
            i_note = header.index("notes")
        except (ValueError, StopIteration):
            print(f"REFUSED: sheet {ws.title!r} does not have the expected columns")
            return 2
        for r in rows:
            r = list(r) + [None] * (len(header) - len(r))
            if all(v in (None, "") for v in r):
                continue
            label = [str(v or "") for v in r[:i_cls]]
            cls, reason, review = str(r[i_cls] or ""), str(r[i_cls + 1] or ""), bool(r[i_cls + 2])
            n, days = int(r[i_cls + 3] or 0), int(r[i_cls + 7] or 0)
            raw = str(r[i_dec] or "").strip()
            dec = decision_of(raw)
            nav, note = str(r[i_nav] or "").strip(), str(r[i_note] or "").strip()
            nav_filled += bool(nav)
            notes_filled += bool(note)
            out_rows.append([pb, "|".join(label), cls, reason, "TRUE" if review else "", n, dec, raw, nav, note])
            agg[(pb, cls, reason, "review" if review else "-", dec)] += n
            agg[(pb, cls, reason, "review" if review else "-", dec, "lines")] += 1
            if dec == "other text" or dec.endswith("(with comment)"):
                others[(pb, cls, reason, masker.text(raw, 200))] += 1
            if dec != "blank" and dec != "other text" and dec.split(" (")[0] != script_view(cls) or note:
                differs.append((pb, cls, reason, dec, n, days, " | ".join(shown(v, days) for v in label),
                                masker.text(note, 160) if note else ""))
    book.close()

    DECISIONS.parent.mkdir(parents=True, exist_ok=True)
    with open(DECISIONS, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["pb", "label", "class", "misc_reason", "review", "rows", "decision", "decision_text", "nav_column", "notes"])
        w.writerows(out_rows)

    L = ["# CATALOGUE DECISIONS (counts only; labels and notes masked)", "",
         f"lines: {len(out_rows)}; NAV column filled: {nav_filled}; notes filled: {notes_filled}", "",
         "## ROWS | LINES | PB | SCRIPT CLASS | REASON | REVIEW | DECISION"]
    for k in sorted(k for k in agg if len(k) == 5):
        pb, cls, reason, review, dec = k
        L.append(f"  {agg[k]} | {agg[k + ('lines',)]} | {pb} | {cls} | {reason or '-'} | {review} | {dec}")
    if others:
        L += ["", "## DECISIONS WITH A COMMENT OR OTHER TEXT (lines | pb | script class | reason | text, masked)"]
        L += [f"  {n} | {pb} | {c} | {r or '-'} | {t}" for (pb, c, r, t), n in sorted(others.items())]
    L += ["", "## LINES WHERE THE DECISION DIFFERS FROM THE SCRIPT, OR WITH A NOTE",
          "## rows | pb | script class | reason | decision | label (masked) | note (masked)"]
    for pb, cls, reason, dec, n, days, label, note in sorted(differs, key=lambda d: (d[0], -d[4])):
        L.append(f"  {n} | {pb} | {cls} | {reason or '-'} | {dec} | {label} | {note or '-'}")

    own = set(re.findall(r"[a-z]+", Path(__file__).read_text(encoding="utf-8").lower()))
    own |= set(re.findall(r"[a-z]+", (HERE / "classify_pb.py").read_text(encoding="utf-8").lower()))
    bad = safety_scan(L, allow | own)
    if bad:
        print(f"REFUSED: {bad} item(s) failed the output scan; nothing written")
        return 3
    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text("\n".join(L) + "\n", encoding="ascii")
    print(f"decisions saved locally: {len(out_rows)} lines; written: {paths.show(SUMMARY)} ({len(L)} lines)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {type(exc).__name__} at line {exc.__traceback__.tb_lineno}")
        sys.exit(4)
