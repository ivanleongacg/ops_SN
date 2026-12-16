"""Profile a pulled Enfusion json report without showing values.

Prints, per field: position, masked name, value kinds, filled count, distinct count, and for
date-like fields the first and last date and the number of distinct dates. Nothing else.
usage: python tools/enfusion/profile_pull.py <file.json> [...]
"""
import json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
import extract_structure as xs  # noqa: E402

DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})")


def unwrap(v):
    return v.get("value") if isinstance(v, dict) and "value" in v else v


def main() -> int:
    allow = xs.load_allowlist()
    masker = xs.Masker(xs.load_key(), allow)
    for arg in sys.argv[1:]:
        path = Path(arg)
        payload = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        rows = payload.get("rows") if isinstance(payload, dict) else payload
        rows = [r for r in rows if isinstance(r, dict)]
        fields = list(dict.fromkeys(k for r in rows for k in r))
        print(f"{path.name}: {len(rows)} rows, {len(fields)} fields")
        for i, f in enumerate(fields, 1):
            vals = [unwrap(r.get(f)) for r in rows]
            filled = [v for v in vals if v not in (None, "")]
            kinds = Counter("num" if isinstance(v, (int, float)) and not isinstance(v, bool) else
                            "bool" if isinstance(v, bool) else
                            "date" if isinstance(v, str) and DATE.match(v) else
                            "text" if isinstance(v, str) else type(v).__name__ for v in filled)
            wrapped = any(isinstance(r.get(f), dict) for r in rows)
            name = masker.text(f, 60)
            if xs.safety_scan([name], allow):
                name = "(name not shown)"
            extra = ""
            if kinds.get("date"):
                ds = sorted({DATE.match(v).group(1) for v in filled if isinstance(v, str) and DATE.match(v)})
                extra = f"; dates {ds[0]}..{ds[-1]}, {len(ds)} distinct"
            distinct = len({json.dumps(v, sort_keys=True, default=str) for v in filled})
            print(f"  {i:2d}. {name:<34} {dict(kinds)} filled {len(filled)} distinct {distinct}"
                  f"{' wrapped' if wrapped else ''}{extra}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
