# S_N: proposed Cloud Storage bucket structure

Structure agreed on 16 Dec 2026. The bucket `sn-data` and the seven empty `sn_` datasets were created on 16 Dec 2026, in `asia-southeast1`. No file has been uploaded. It applies to both parts of the tech stack
(`tech_stack.drawio`): the October backfill writes into this layout by hand, and the scheduled
collectors write into the same layout later, so nothing is moved or reloaded.

## Bucket

| Setting | Proposal | Status |
|---|---|---|
| Project | The S_N target GCP project | Agreed |
| Name | `sn-data`, with no project prefix. The project's other buckets carry the project ID as a prefix; this one deliberately does not, because S_N is a separate piece of work | Created |
| Location | `asia-southeast1` (Singapore), single region. The project's existing data buckets are all there (checked 16 Dec 2026) | Agreed |
| Access | Uniform bucket-level access, public access prevention on | Agreed |
| Object versioning | On, so an overwritten or deleted file can be recovered | Agreed |
| Lifecycle | `landing/` kept indefinitely; `staged/` deleted after 30 days | Agreed |

One bucket with two top-level folders is enough. A second bucket would only be needed if access to
the raw files and the converted files had to differ.

## Layout

```
gs://<bucket>/
  landing/                                files exactly as delivered; never edited
    <source>/dt=<yyyy-mm-dd>/<original file name>
  staged/                                 converted copies the load job makes; can be deleted and rebuilt
    <source>/dt=<yyyy-mm-dd>/<file>.csv or .jsonl
```

- **`<source>`** is one folder per raw table, so a folder maps to exactly one `sn_raw` table.
- **`dt`** is the business date the file is for, not the day it was loaded. Month-end files use the
  month-end date. Files with no date (reference lists) use the date in their name, or the date received.
- **`dt=` form**: BigQuery reads this folder form as a date column, which keeps the option of
  querying the files directly.
- **Original file names are kept.** A corrected file delivered later sits beside the first one; the
  load job takes the latest and keeps both. Enfusion pulls already carry the pull time in the name.
- **`staged/`** exists because some files cannot be loaded as delivered (Excel workbooks, the
  Enfusion JSON, PB files with banner rows). The load job writes a plain copy there and loads that.

## Source folders

| Folder under `landing/` | Content | Arrives | Raw table | Collector in the daily pipeline |
|---|---|---|---|---|
| `enfusion/positions/` | Position report | Daily | `raw_enf_position` | Enfusion pull job |
| `enfusion/pnl/` | P&L report | Daily | `raw_enf_pnl` | Enfusion pull job |
| `enfusion/trades/` | Trade blotter | Daily | `raw_enf_trade` | Enfusion pull job |
| `pb/gs/activity/`, `pb/ms/activity/`, `pb/nomura/activity/` | PB daily activity and balances | Daily | `raw_pb_activity_gs`, `_ms`, `_nomura` | PB SFTP fetch job |
| `pb/gs/dividend/`, `pb/ms/dividend/`, `pb/nomura/dividend/` | PB dividend and accrual reports | To confirm | `raw_pb_dividend_gs`, `_ms`, `_nomura` | PB SFTP fetch job |
| `pb/gs/futures_journal/` | GS futures journal entries | To confirm | `raw_pb_fut_journal_gs` | PB SFTP fetch job |
| `pb/nomura/futures_summary/` | Nomura futures account summary | Daily | `raw_pb_fut_summary_nomura` | PB SFTP fetch job |
| `pb/<pb>/misc_classified/` | Output of the PB misc classifier | Daily | `raw_pb_misc_item` | Load job (made from the activity files) |
| `ops/margin_result/` | Margin result | Daily | `raw_margin_result` | Dev PC upload job |
| `ops/lending_fee/` | Lending fee workbook | Daily | `raw_lending_fee` | Dev PC upload job |
| `admin/<report>/` | Administrator month-end reports | Monthly | one `raw_admin_<report>` per report used | Dev PC upload job |
| `ref/pb_account_list/` | PB account list | When it changes | `ref_account` | Dev PC upload job |
| `input/<table>/` | Hand-kept inputs: opening balances, fund expenses, adjustments, calendar | When they change | `in_<table>` | Dev PC upload job |
| `expected/xc/<component>/` | xc's offline result files for October 2026 | Backfill only | `chk_expected_<component>` | None; loaded once by hand |

Not in the bucket: FX rates, which the views read from the existing BigQuery FX rate table.

## What each file gets in BigQuery

Every `sn_raw` table has the file's own columns, all as text, plus four columns added by the load:

| Column | Meaning |
|---|---|
| `business_date` | The `dt` of the folder |
| `source_file` | Full object path of the file the row came from |
| `source_row` | Row number in the file |
| `loaded_at` | When the row was loaded |

Loading a date again replaces that date's rows for that source, so a rerun does not double count.

## Open points, with a proposed answer for each

These answers are proposals. None has been confirmed with xc or the PBs.

| Open point | Proposed answer | Who confirms |
|---|---|---|
| Do the PB dividend and accrual reports arrive daily | Ask each PB for daily delivery in the SFTP request. Treat each file as a snapshot: the views use the latest file on or before the business date. For the October backfill there is one snapshot only, so the daily accrual cannot be rebuilt exactly and is compared with xc's figures instead | xc, then each PB |
| GS futures journal entries | Ask GS for a daily file. For October, load the three files held, each under the last settlement date it covers, and drop duplicate entries in the staging view | xc, then GS |
| Which administrator reports are used | Put every file of the month folder into `landing/admin/` so nothing is lost. Create raw tables only for the reports a view reads: at first the report used for interest accrued and the NAV summary used by the check views. Add a table when a view needs another report | xc |
| Format and owner of the hand-kept inputs | One CSV file per input table, with a fixed header, kept in one folder on the shared drive. xc owns the content, Ivan the format. The load rejects a file whose header or dates are wrong and keeps the previous version. For the October backfill, xc's existing files are loaded as they are | xc |
| PB files with several sheets or sections | `landing/` keeps the file whole, one folder per file type. The load job splits it in `staged/`, one file per sheet or section, and each section with its own column layout gets its own raw table | Ivan, when each loader is written |
| Corrected or late files | The load takes the latest file for a date and records which file each row came from. Reloading a date replaces that date's rows. The ledger job reruns from the earliest date that changed | Ivan |
| How long files are kept | `landing/` is kept indefinitely. This should be checked against the firm's record retention policy, which was not consulted | Ivan |
