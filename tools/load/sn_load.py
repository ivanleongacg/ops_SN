"""Shared helpers for the S_N raw loaders.

A loader turns one delivered file into rows of text columns and hands them to load_rows(), which
  1. uploads the delivered file, unchanged, to   gs://<bucket>/landing/<source>/dt=<date>/<name>
  2. writes the rows as newline-delimited json to gs://<bucket>/staged/<source>/dt=<date>/<name>.jsonl
  3. loads that file into <project>.sn_raw.<table>, replacing the rows of that business date only.

Every raw table gets the file's own columns as STRING, plus business_date, source_file, source_row
and loaded_at. Nothing here prints a data value: only names of objects, counts and (masked) column names.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = "project-acg-trade-recon-data"
LOCATION = "asia-southeast1"
BUCKET = "sn-data"
RAW_DATASET = "sn_raw"
STAGE_TMP = ROOT / "private_data" / "staged_tmp"
SCHEMA_DIR = ROOT / "private_data" / "schemas"
ADDED = ("business_date", "source_file", "source_row", "loaded_at")


def column_name(name: str) -> str:
    """A BigQuery-safe column name that stays as close to the delivered name as possible."""
    s = re.sub(r"[^A-Za-z0-9_]", "_", str(name).strip())
    s = re.sub(r"_{3,}", "__", s).strip("_") or "col"
    if s[0].isdigit():
        s = "c_" + s
    if s.lower() in ADDED or s.lower().startswith(("_table_", "_file_", "_partition")):
        s = "src_" + s
    return s[:300]


def unique_columns(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for n in names:
        c = column_name(n)
        k = c.lower()
        seen[k] = seen.get(k, 0) + 1
        out.append(c if seen[k] == 1 else f"{c}_{seen[k]}")
    return out


def as_text(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    s = str(v)
    return s if s != "" else None


def masked(names: list[str]) -> list[str]:
    """Column names as they may be shown on screen (through the project's masker)."""
    sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
    import extract_structure as xs
    allow = xs.load_allowlist()
    m = xs.Masker(xs.load_key(), allow)
    out = [m.text(n, 60) for n in names]
    return out if not xs.safety_scan(out, allow) else [f"({len(out)} names not shown)"]


def describe(table: str, source: str, day: dt.date, src_path: Path, columns: list[str], n_rows: int,
             dataset: str = RAW_DATASET) -> None:
    """Dry-run report: writes the real column list to private_data, prints masked names and counts."""
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    out = SCHEMA_DIR / f"{table}.columns.txt"
    out.write_text("\n".join(list(ADDED) + columns) + "\n", encoding="utf-8")
    print(f"table   : {PROJECT}.{dataset}.{table}  (partitioned by business_date)")
    print(f"landing : gs://{BUCKET}/landing/{source}/dt={day}/")
    print(f"rows    : {n_rows}   columns: {len(columns)} from the file + {len(ADDED)} added")
    print("columns : " + " | ".join(masked(columns)))
    print(f"real column names written to {out.relative_to(ROOT)}")


def load_rows(table: str, source: str, day: dt.date, src_path: Path, columns: list[str], rows,
              dataset: str = RAW_DATASET) -> int:
    """rows: iterable of lists of text (or None), one per data row, in the order of `columns`."""
    return load_parts(table, source, day, [(src_path, rows)], columns, dataset)


def load_parts(table: str, source: str, day: dt.date, parts, columns: list[str], dataset: str = RAW_DATASET) -> int:
    """parts: [(delivered file, rows)] that together make up one business date of one table."""
    from google.cloud import bigquery, storage

    gcs = storage.Client(project=PROJECT)
    bucket = gcs.bucket(BUCKET)
    STAGE_TMP.mkdir(parents=True, exist_ok=True)
    tmp = STAGE_TMP / f"{table}_{day:%Y%m%d}.jsonl"
    loaded_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    n = 0
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        for src_path, rows in parts:
            landing = f"landing/{source}/dt={day}/{src_path.name}"
            blob = bucket.blob(landing)
            if not blob.exists():
                blob.upload_from_filename(str(src_path), timeout=600)
            source_file = f"gs://{BUCKET}/{landing}"
            for i, r in enumerate(rows, 1):
                n += 1
                rec = {"business_date": str(day), "source_file": source_file, "source_row": i, "loaded_at": loaded_at}
                rec.update({c: v for c, v in zip(columns, r) if v is not None})
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    src_path = parts[0][0]
    staged = f"staged/{source}/dt={day}/{src_path.stem if len(parts) == 1 else table}.jsonl"
    bucket.blob(staged).upload_from_filename(str(tmp), timeout=600)
    tmp.unlink()

    bq = bigquery.Client(project=PROJECT, location=LOCATION)
    schema = [bigquery.SchemaField("business_date", "DATE", mode="REQUIRED"),
              bigquery.SchemaField("source_file", "STRING"),
              bigquery.SchemaField("source_row", "INT64"),
              bigquery.SchemaField("loaded_at", "TIMESTAMP")]
    schema += [bigquery.SchemaField(c, "STRING") for c in columns]
    cfg = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        schema=schema,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,      # replaces this date's partition only
        schema_update_options=[bigquery.SchemaUpdateOption.ALLOW_FIELD_ADDITION],
        time_partitioning=bigquery.TimePartitioning(type_=bigquery.TimePartitioningType.DAY, field="business_date"),
    )
    dest = f"{PROJECT}.{dataset}.{table}${day:%Y%m%d}"
    job = bq.load_table_from_uri(f"gs://{BUCKET}/{staged}", dest, job_config=cfg, location=LOCATION)
    job.result(timeout=900)
    check = bq.query(f"SELECT COUNT(*) AS n FROM `{PROJECT}.{dataset}.{table}` WHERE business_date = @d",
                     job_config=bigquery.QueryJobConfig(
                         query_parameters=[bigquery.ScalarQueryParameter("d", "DATE", day)])).result()
    in_table = next(iter(check)).n
    print(f"{table} {day}: file rows {n}, rows in table for the date {in_table}"
          + ("" if in_table == n else "  <-- MISMATCH"))
    return in_table
