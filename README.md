# ops_SN

Working repo for the S_N project. At the moment it holds two things:

- notes on how the NAV workbook calculates (`docs/nav_calculation`)
- scripts that pull the miscellaneous items out of the prime broker daily files (`tools/pb_filter`)

This readme is mostly about the second one.

No data is kept in git. `private_data/`, `out/` and all csv / Excel files are ignored, so after cloning you have the scripts only.

## What the PB filter does

It reads the daily activity files from GS, MS and Nomura and puts every row into one of these classes:

| Class | Meaning |
|---|---|
| `equity_trade`, `cfd_trade`, `futures_trade`, `fx_trade`, `other_trade` | normal trades |
| `cfd_pnl` | GS swap resets, already covered by the CFD P&L process |
| `misc` | everything else that moves cash: dividends, interest, stock loan fees, margin and collateral, deposits and withdrawals, etc. |
| `not_a_transaction` | balance lines, trailers, empty accounts |

A row is only treated as normal if it matches an explicit trade rule. Anything the script does not recognise goes to `misc`, and any combination of category values that has not been reviewed before is also held as `misc` and flagged. So the misc file can contain too much, but should not miss anything.

Each misc row also gets a category (`misc_reason`) and, where we have one, the NAV ledger column it normally lands in, how it is entered and the usual lag. Those come from `nav_map.csv` and are based on matching four years of PB rows against the ledger. Some are solid and some are only a best guess. The hand-over workbook shows the match rate for each.

## Setup

Python 3.10 or later (written and tested on 3.14).

```
pip install openpyxl xlrd
```

`pywin32` and a local Excel are needed only for the step that reads the NAV workbook (`match_nav_lag.py extract`). The classifier itself does not need them.

Two files are not in git and have to be copied over by hand. Ask for them:

| File | Put it in | What happens without it |
|---|---|---|
| `nav_map.csv` | `tools/pb_filter/` | the NAV columns in the output are empty |
| `pb_decisions.csv` | `private_data/lookup/` | new combinations are not held back for review |

The script prints a NOT FOUND line at the start if either is missing.

## Pointing it at your folders

Defaults are `private_data/pb` for the PB files and `out/pb_classified` for the output. To change them, copy `tools/pb_filter/paths.example.ini` to `paths.ini` in the same folder and edit:

```ini
[paths]
pb_source = D:\somewhere\PB_Report
output = D:\somewhere\pb_classified
```

Then check what will be used:

```
python tools/pb_filter/paths.py
```

It lists every location and whether it exists. `paths.ini` is ignored by git, so everyone keeps their own. You can also override for a single run with `--src` and `--out`.

About the PB folder:

- The layout does not matter. Sub-folders are searched and files are recognised by content (GS: sheet "Trade Date Detail", Nomura: sheet "CashBalance_Detail", MS: the per-account csv ending with a `Count=` line).
- The business date comes from an 8-digit folder name (`yyyymmdd`), otherwise from 8 digits in the file name. Files with neither still get classified but have no date.
- Folders called `processed` are skipped, and a file whose content repeats one already read is counted once.
- The source folder is only read. The output folder must not be inside it.

## Running it

```
python tools/pb_filter/classify_pb.py --write misc --tag dec
```

- `--write misc` writes only the misc rows. `all` also writes the normal rows and a combined file, `none` gives counts only.
- `--tag` is just a suffix for the summary file names so runs do not overwrite each other.

A couple of thousand files take about half a minute. For the full history use `--write misc`, otherwise the output gets very large.

What comes out, in the output folder:

- `<pb>_<year>_L<n>_misc.csv`: the rows in the broker's own columns, with ours added in front (`pb`, `date_folder`, `source_file`, `source_row`, `class`, `is_misc`, `misc_reason`, `review`, `nav_column`, `nav_basis`, `nav_lag`, `nav_confidence`). `L<n>` is the column layout, because the brokers changed their columns over the years.
- `catalogue.xlsx`: one line per PB and combination of category values, with row counts, first and last date, and an empty DECISION column.

The console prints file and row counts per PB and class at the end. Worth a glance at "flagged for review".

**The output contains real PB data. Keep it local.**

## When something new shows up

If a broker starts using an activity or category we have not seen, those rows land in misc with the reason `new combination, not yet reviewed` and `review = TRUE`.

1. Open `catalogue.xlsx` from the run and fill the DECISION column for the new lines: `normal`, `misc` or `not cash`. You can add a comment after the word.
2. Save it, then:

```
python tools/pb_filter/read_decisions.py <path to catalogue.xlsx>
```

This updates `pb_decisions.csv`. If the decision disagrees with what the script did, the rule itself needs changing: see `rule_gs`, `rule_ms` and `rule_nom` in `classify_pb.py`. They are short and read top to bottom.

To change which NAV column a category maps to, edit `nav_map.csv`. No code change needed.

## Other scripts

Only needed if you want to redo the analysis behind `nav_map.csv` or rebuild the workbook.

| Script | Use |
|---|---|
| `match_nav_lag.py extract <NAV workbook.xlsb> <from> <to>` | saves every typed number on the account ledger sheets for the date range (opens the workbook read-only in Excel) |
| `match_nav_lag.py match <output folder>` | matches misc rows to those entries by account and amount, within 7 weekdays, and reports which column and what lag |
| `build_report.py --from <yyyymmdd> --run <output folder>` | builds `PB_misc_items_classification.xlsx` |
| `check_enfusion_accrual.py`, `check_enfusion_divint.py` | compare the Enfusion dividend and interest cash flow report with the ledger |
| `extract_ledger_divcols.py` | pulls the dividend columns from the ledger sheets |
| `tools/sync/sync_pb_history.bat` | one-way copy of the PB report archive to `private_data/pb_history`. Copies when double-clicked; run with `LIST` to list only. Never changes the source. |
| `tools/sync/sync_s_n.bat` | one-way copy of xc's working folder to `private_data`. Same usage. |
| `tools/sync/sync_sn_sources.bat` | one-way copy of the other S_N sources (xc's working folder, lending fee files, administrator reports, PB account list) to `private_data`. Same usage. |

## About `out/sanitised` and `tools/desensitise`

Each script also writes a counts-only summary to `out/sanitised`. In those files every value is removed: numbers become `#`, and any word not in `tools/desensitise/allowlist.txt` is replaced by a token like `~a1b2c3`. They exist so that results can be looked at or passed around without exposing account numbers, amounts or names. A summary is not written at all if it would contain a word that is not on the allowlist. If you hit that with a harmless word, add it to the allowlist.

You can ignore this folder for normal use.

## Known gaps

- Dividends match the ledger poorly on amount, so their NAV column mapping is indicative only. Shorts are accrued and released, longs are booked on cash. Details are in the workbook.
- Lag is counted in weekdays. Public holidays are not taken out.
- Review flags in the row files are set by rule, so some categories that have already been decided still show `review = TRUE`.
- Only tested on one machine so far, and not against the network drive directly.

More background, including the reasoning behind each rule, is in `docs/To_Do_List/2_Classify_exceptional_items_context.md`.
