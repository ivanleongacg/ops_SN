"""Pull the S_N Enfusion reports and save them under private_data. Read-only against Enfusion.

What it does
* Reads the report URLs from private_data/enfusion_reports/enfusion_source_files.txt.
* Loads the Enfusion API user name and password from GCP Secret Manager into memory only
  (the same two secrets the short-sell reporting project uses). Nothing is written to disk
  or printed.
* Mints one API token (GET), then makes one GET per report on /api/reports with that token.
  The mobile exportReport service in the URL list rejects the API token (HTTP 401), so the
  report name is taken from the list and requested on /api/reports instead. --route mobile
  tries the mobile service.
* Saves each response as delivered to private_data/enfusion_reports/pulled/.
* Prints status, size and content type only. It never prints report content.
  With --structure it also prints the masked column names and the row count of each saved file.

usage:
  python tools/enfusion/pull_reports.py --list                 show the report names, no network
  python tools/enfusion/pull_reports.py --only EOD_FX_PBD_Dev  pull one report
  python tools/enfusion/pull_reports.py                        pull every report in the list
  add --structure to print masked column names after each pull
  add --date 2026-10-01 to ask for one business date (see docs/reference/enfusion_report_api.md).
  Without --date each report returns whatever date is saved in its definition.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import io
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
URL_LIST = ROOT / "private_data" / "enfusion_reports" / "enfusion_source_files.txt"
OUT_DIR = ROOT / "private_data" / "enfusion_reports" / "pulled"

HOST = "webservices.enfusionsystems.com"
EXPORT_PATH = "/mobile/rest/reportservice/exportReport"
API_PATH = "/api/reports"
TOKEN_PATH = "/auth/authentication/generateSecureAPIToken"
SECRET_PROJECT = "project-acg-sbl-data"
SECRETS = ("enfusion-api-username", "enfusion-api-password")
TIMEOUT = 300
MAX_BYTES = 600_000_000


def date_params(report: str, day: dt.date) -> dict[str, str] | None:
    """Documented date filters per report type. Enfusion wants MM/dd/yyyy; other formats are ignored silently."""
    d = day.strftime("%m/%d/%Y")
    ext = Path(report).suffix.lower()
    if ext == ".ppr":   # position report (positions and P&L)
        return {"valueDate": d}
    if ext == ".trb":   # trade blotter
        return {"tradeDateFrom": d, "tradeDateTo": d}
    if ext == ".mdq":   # market data query (FX rates)
        return {"fromDate": d, "toDate": d}
    return None         # no documented date filter (pricing report .ptr)


class PullError(Exception):
    """Message is safe to print: never contains a secret or report content."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        raise PullError(f"refusing HTTP {code} redirect")


OPENER = urllib.request.build_opener(_NoRedirect())


def report_names() -> list[str]:
    names = []
    for line in URL_LIST.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = urllib.parse.urlsplit(line)
        if parts.scheme != "https" or parts.hostname != HOST or parts.path != EXPORT_PATH:
            raise PullError("a line in the URL list is not an Enfusion exportReport URL")
        name = urllib.parse.parse_qs(parts.query).get("name", [""])[0]
        if not name or any(c in name for c in "\r\n\x00"):
            raise PullError("a line in the URL list has no usable report name")
        names.append(name)
    return names


def load_credentials() -> tuple[str, str]:
    try:
        from google.cloud import secretmanager
        client = secretmanager.SecretManagerServiceClient()
        out = []
        for secret in SECRETS:
            name = f"projects/{SECRET_PROJECT}/secrets/{secret}/versions/latest"
            out.append(client.access_secret_version(request={"name": name}).payload.data.decode("utf-8").strip())
    except Exception as exc:  # noqa: BLE001  the message may echo sensitive context
        raise PullError(f"could not read the Enfusion secrets ({type(exc).__name__})") from None
    if not all(out) or any(c in v for v in out for c in "\r\n\x00"):
        raise PullError("an Enfusion secret is empty or malformed")
    return out[0], out[1]


def _get(url: str, headers: dict[str, str]) -> tuple[int, bytes, str]:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname != HOST:
        raise PullError("refusing a URL outside the Enfusion web service host")
    req = urllib.request.Request(url, method="GET")
    for k, v in headers.items():
        req.add_unredirected_header(k, v)
    try:
        with OPENER.open(req, timeout=TIMEOUT) as resp:
            body = resp.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise PullError("response larger than the size limit")
            return int(resp.status), body, str(resp.headers.get("Content-Type") or "")
    except urllib.error.HTTPError as exc:
        return int(exc.code), b"", str(exc.headers.get("Content-Type") or "")
    except urllib.error.URLError as exc:
        raise PullError(f"network error ({type(exc.reason).__name__})") from None


def mint_token(username: str, password: str) -> str:
    basic = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
    status, body, _ = _get(f"https://{HOST}{TOKEN_PATH}",
                           {"Authorization": f"Basic {basic}", "X-Requested-With": "XMLHttpRequest", "Accept": "text/plain"})
    if status != 200:
        raise PullError(f"authentication failed with HTTP {status}")
    token = body.decode("utf-8", "replace").strip().strip('"')
    if not token or token.startswith(("<", "{")) or any(c in token for c in "\r\n\x00 "):
        raise PullError("authentication did not return a usable token")
    return token


def extension(content_type: str, body: bytes) -> str:
    ct = content_type.lower()
    if body[:2] == b"PK":
        return "xlsx"
    if "json" in ct or body[:1] in (b"{", b"["):
        return "json"
    if "csv" in ct or "text/plain" in ct:
        return "csv"
    if "html" in ct or body[:1] == b"<":
        return "html"
    return "bin"


def print_structure(path: Path) -> None:
    sys.path.insert(0, str(ROOT / "tools" / "desensitise"))
    import extract_structure as xs
    allow = xs.load_allowlist()
    masker = xs.Masker(xs.load_key(), allow)
    if path.suffix == ".json":
        import json
        payload = json.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        top = sorted(payload) if isinstance(payload, dict) else ["(list)"]
        rows = payload.get("rows") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            keys = [masker.text(k, 40) for k in top]
            print("    structure: json without a rows list; top-level keys: " + (" | ".join(keys) if not xs.safety_scan(keys, allow) else f"{len(keys)} (not shown)"))
            return
        fields: dict[str, int] = {}
        for r in rows:
            if isinstance(r, dict):
                for k in r:
                    fields[k] = fields.get(k, 0) + 1
        cols = [masker.text(c, 60) for c in fields]
        print(f"    structure: json, {len(rows)} rows, {len(fields)} fields")
        print("    fields   : " + (" | ".join(cols) if not xs.safety_scan(cols, allow) else "(names failed the output scan, not shown)"))
        return
    if path.suffix != ".csv":
        print(f"    structure: not a csv or json ({path.suffix}); profile it with the masker")
        return
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        reader = csv.reader(fh)
        header = next(reader, [])
        rows = sum(1 for _ in reader)
    cols = [masker.text(c, 60) for c in header]
    if xs.safety_scan(cols, allow):
        print(f"    structure: {len(header)} columns, {rows} rows (column names failed the output scan, not shown)")
    else:
        print(f"    structure: {len(header)} columns, {rows} rows")
        print("    columns  : " + " | ".join(cols))


def main() -> int:
    ap = argparse.ArgumentParser(description="Pull the S_N Enfusion reports (read-only).")
    ap.add_argument("--list", action="store_true", help="show report names and stop; no network")
    ap.add_argument("--only", action="append", default=[], help="report file name without extension; repeatable")
    ap.add_argument("--structure", action="store_true", help="print masked column names and row counts")
    ap.add_argument("--date", help="business date YYYY-MM-DD; api route only")
    ap.add_argument("--route", choices=("api", "mobile"), default="api", help="api = /api/reports (default)")
    args = ap.parse_args()
    try:
        names = report_names()
        if args.only:
            wanted = {w.lower() for w in args.only}
            names = [n for n in names if Path(n).stem.lower() in wanted]
        if args.list or not names:
            for n in names:
                print(Path(n).name)
            return 0
        day = dt.date.fromisoformat(args.date) if args.date else None
        if day and args.route != "api":
            raise PullError("--date works on the api route only")
        username, password = load_credentials()
        token = mint_token(username, password)
        del username, password
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        failed = 0
        for n in names:
            if args.route == "api":
                extra = date_params(n, day) if day else {}
                if day and extra is None:
                    print(f"{Path(n).name}: no date filter for this report type, skipped")
                    continue
                url = f"https://{HOST}{API_PATH}?" + urllib.parse.urlencode({"report": n, **extra})
                accept = "application/json"
            else:
                url = f"https://{HOST}{EXPORT_PATH}?" + urllib.parse.urlencode({"name": n})
                accept = "*/*"
            status, body, ctype = _get(url, {"Authorization": f"Bearer {token}",
                                             "X-Requested-With": "XMLHttpRequest", "Accept": accept})
            label = Path(n).name
            if status != 200 or not body:
                failed += 1
                print(f"{label}: HTTP {status}, nothing saved")
                continue
            tag = f"{day:%Y%m%d}_" if day else ""
            out = OUT_DIR / f"{Path(n).stem}_{tag}{stamp}.{extension(ctype, body)}"
            out.write_bytes(body)
            print(f"{label}: HTTP {status}, {len(body):,} bytes, {ctype.split(';')[0] or 'no content type'} -> {out.name}")
            if args.structure:
                print_structure(out)
        return 1 if failed else 0
    except PullError as exc:
        print(f"STOPPED: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
