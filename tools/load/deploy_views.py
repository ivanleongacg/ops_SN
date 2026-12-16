"""Create or replace the S_N views from the sql files in sql/<dataset>/, in layer order.

usage: python tools/load/deploy_views.py            every view
       python tools/load/deploy_views.py stg_enf    only files whose name contains the text
"""
import sys
from pathlib import Path
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[2]
ORDER = ["sn_stg", "sn_comp", "sn_nav", "sn_chk"]


def main() -> int:
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    bq = bigquery.Client(project="project-acg-trade-recon-data", location="asia-southeast1")
    for ds in ORDER:
        for f in sorted((ROOT / "sql" / ds).glob("*.sql")):
            if only not in f.name:
                continue
            bq.query(f.read_text(encoding="utf-8")).result()
            print(f"created {ds}.{f.stem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
