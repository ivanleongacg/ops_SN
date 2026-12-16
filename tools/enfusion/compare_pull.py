"""Compare an Enfusion API pull (json) with the csv exported from the Enfusion application.

Prints counts and yes/no results only, never values. Column names are shown through the masker.

usage: python tools/enfusion/compare_pull.py <export.csv> <pulled.json>
"""
from __future__ import annotations

import collections
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
import extract_structure as xs  # noqa: E402


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", str(s).lower())


def norm_val(v) -> str:
    if isinstance(v, dict):
        v = v.get("value")
    if v is None:
        return ""
    if isinstance(v, bool):
        return str(v).lower()
    s = str(v).strip()
    if s.lower() in ("nan", "null", "none"):
        return ""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return "D" + m.group(1) + m.group(2) + m.group(3)
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return f"D{m.group(3)}{int(m.group(1)):02d}{int(m.group(2)):02d}"
    try:
        f = float(s.replace(",", ""))
        return "N" + repr(round(f, 4) + 0.0)
    except ValueError:
        return "S" + s.lower()


def main() -> int:
    csv_path, json_path = Path(sys.argv[1]), Path(sys.argv[2])
    allow = xs.load_allowlist()
    masker = xs.Masker(xs.load_key(), allow)

    def show(name: str) -> str:
        m = masker.text(name, 50)
        return m if not xs.safety_scan([m], allow) else "(name not shown)"

    with open(csv_path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        reader = csv.reader(fh)
        header = next(reader, [])
        crow = [r for r in reader if any(c.strip() for c in r)]
    rows = json.loads(json_path.read_text(encoding="utf-8-sig", errors="replace")).get("rows") or []
    # The application exports are the same json flattened to "<field>.<subkey>" columns.
    rows = [{f"{k}.{sk}": sv for k, v in r.items() for sk, sv in (v.items() if isinstance(v, dict) else [("value", v)])}
            for r in rows]
    jfields = list(collections.OrderedDict((k, 1) for r in rows for k in r))
    print(f"csv : {len(crow)} rows, {len(header)} columns")
    print(f"json: {len(rows)} rows, {len(jfields)} fields")

    jn = {norm_name(k): k for k in jfields}
    pairs = [(i, h, jn[norm_name(h)]) for i, h in enumerate(header) if norm_name(h) in jn]
    print(f"columns matched by name: {len(pairs)} of {len(header)} csv columns")
    same = diff = 0
    for i, h, k in pairs:
        a = collections.Counter(norm_val(r[i]) if i < len(r) else "" for r in crow)
        b = collections.Counter(norm_val(r.get(k)) for r in rows)
        if a == b:
            same += 1
        else:
            diff += 1
            common = sum((a & b).values())
            print(f"   differs: {show(h)}: {common} of {max(len(crow), len(rows))} values in common, "
                  f"distinct csv {len(a)} / json {len(b)}")
    print(f"matched columns with identical values (ignoring row order): {same}; differing: {diff}")
    for h in (h for h in header if norm_name(h) not in jn):
        print(f"   csv only : {show(h)}")
    matched = {k for _, _, k in pairs}
    for k in (k for k in jfields if k not in matched):
        print(f"   json only: {show(k)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
