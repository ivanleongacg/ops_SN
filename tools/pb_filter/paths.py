"""Folder and file locations used by the pb_filter scripts.

Order of precedence: command-line option, then ``tools/pb_filter/paths.ini``, then the defaults below.
To change a location, copy ``paths.example.ini`` to ``paths.ini`` and edit it. Another settings file can
be named in the environment variable PB_FILTER_PATHS. A relative path is taken from the repository folder.
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

DEFAULTS = {
    "pb_source": "private_data/pb",                            # PB daily files (only ever read)
    "output": "out/pb_classified",                             # classified rows and catalogue (real data)
    "decisions": "private_data/lookup/pb_decisions.csv",       # reviewed combinations of category values
    "nav_map": "tools/pb_filter/nav_map.csv",                  # NAV ledger column per misc category
    "ledger_entries": "private_data/lookup/ledger_entries.csv",  # typed ledger entries (match_nav_lag.py extract)
    "masked_summaries": "out/sanitised",                       # counts-only summaries
}


def settings_file() -> Path:
    return Path(os.environ.get("PB_FILTER_PATHS") or HERE / "paths.ini")


def load() -> dict[str, Path]:
    values = dict(DEFAULTS)
    path = settings_file()
    if path.is_file():
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read(path, encoding="utf-8-sig")
        except configparser.Error as exc:
            raise SystemExit(f"{path.name} cannot be read ({type(exc).__name__}): one 'name = value' per line under [paths]") from None
        if parser.has_section("paths"):
            unknown = sorted(set(parser["paths"]) - set(DEFAULTS))
            if unknown:
                raise SystemExit(f"{path.name}: unknown setting(s): {', '.join(unknown)}")
            values.update({k: v.strip().strip('"') for k, v in parser["paths"].items() if v.strip()})
    return {k: resolve(v) for k, v in values.items()}


def resolve(value: str | Path) -> Path:
    p = Path(os.path.expandvars(str(value))).expanduser()
    return (p if p.is_absolute() else ROOT / p).resolve()


def show(path: Path) -> str:
    """Path for messages: relative to the repository when inside it."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


if __name__ == "__main__":
    print(f"settings file: {settings_file()} ({'found' if settings_file().is_file() else 'not found, defaults used'})")
    for name, location in load().items():
        print(f"{name:<17} {location}  [{'exists' if location.exists() else 'missing'}]")
