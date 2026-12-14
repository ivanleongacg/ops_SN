# Task 2: Classify exceptional items — context, findings and next steps

Companion to `2_Classify_exceptional_items_details.txt` (the original instructions).
Last updated 13 Dec 2026.

## 1. Why this task exists

The shadow NAV project (`docs/requirements/1_initial_brief.txt`) replicates the NAV workbook as
database tables. Most of the NAV is driven by regular feeds (trade file, market values, lending fee,
futures and CFD P&L). A smaller set of cash movements is not part of normal trading and is entered
into the workbook by hand as cash adjustments: dividends, interest, deposits and withdrawals,
collateral and margin transfers, fees and similar.

These exceptional items first appear in the prime broker (PB) daily activity files. Task 2 isolates
them so that they can become an explicit adjustments feed in the rebuilt NAV instead of typed cells.
It is one piece of the initial brief, not the whole of it.

Two facts shape the design:

1. **The items end up in the NAV workbook.** Every item filtered out of the PB files should be
   traceable to an adjustment in the workbook (or be explained as not affecting NAV).
2. **There can be a time lag.** An item can appear in the PB file on one date and be adjusted in the
   NAV on another. The lag is thought to be between T-2 and T0 but has not been measured, and it may
   differ by item type and by PB.

## 2. Confidentiality

The PB files and the NAV workbook are confidential. Their values must not leave the machine.
Analysis is done only on masked output:

| Local, real data (not to be read by the assistant) | Masked output that may be analysed |
|---|---|
| `private_data/pb/**`, `private_data/NAV*`, `private_data/lookup/`, `private_data/keys/` | `out/sanitised/pb_profile*.txt` |
| `out/pb_classified/*.csv`, `private_data/lookup/ledger_entries.csv` | `out/sanitised/pb_classification_summary.txt`, `out/sanitised/pb_nav_lag_summary.txt` |
| | `out/sanitised/workbook_structure.txt` |

Historical PB records on N: are not to be accessed until the script has been accepted. Repointing
the script to the read-only N: location is a later step.

## 3. What has been built

| File | Purpose |
|---|---|
| `tools/pb_filter/classify_pb.py` | Reads the raw PB files (read-only) and labels every row as normal trading, misc or not a transaction. Writes `<pb>_all.csv`, `<pb>_normal.csv`, `<pb>_misc.csv` to `out/pb_classified/` |
| `tools/pb_filter/pb_io.py` | Read-only readers for csv, xls, xlsx |
| `tools/desensitise/profile_pb.py` | Masked profile of the PB files, used to derive the rules |
| `tools/pb_filter/match_nav_lag.py` | Matches PB misc rows to typed entries in the NAV account ledgers and reports the lag (counts only) |

Run: `python tools/pb_filter/classify_pb.py [--src FOLDER] [--out FOLDER]`

Rule of thumb applied: only rows that match an explicit trading rule are kept as normal. Anything
else, including anything not recognised, is misc. Judgement calls carry `review = TRUE`.

### PB file layout

- One file per account per day for each PB, which is why each date folder holds many files
  (about 40 GS, 31 to 33 MS, 11 Nomura). Files are stacked, not netted.
- `processed/` subfolders and the root `details_*.csv` / `summary_*.csv` files are outputs of the
  existing process and are ignored.
- A table repeated inside one folder (for example `name (1).xls`) is read once.

### Result on the sample in `private_data/pb` (8 date folders, 01 Oct 2026 to 03 Nov 2026)

| PB | Normal | Misc | Not a transaction | Total rows |
|---|---|---|---|---|
| GS | 6,496 | 674 | 118 | 7,288 |
| MS | 633 | 787 | 922 | 2,342 |
| Nomura | 3,385 | 1,203 | 0 | 4,588 |

Normal + misc + not a transaction equals the total for each PB.

## 4. Where the items land in the NAV workbook

From `docs/nav_calculation/01_core_calculation_chain.md` (analysis of the workbook dated 03 Dec 2026).

**Account sheets match the PBs.** The workbook has three families of account ledger sheets, and their
masked names are the same tokens as the three PB folder names: 39 `M#` sheets with GS, 23 with
Nomura and 14 with MS. So each PB account file should map to one account ledger sheet. The mapping
of PB fund number to sheet number is supported by the amount matching in section 5.

**The adjustments are typed columns in each account ledger** (one row per business date). Column
letters are those of the Master sheet; the per-account sheets carry the same blocks.

| Misc item from the PB files | Likely ledger column | Status |
|---|---|---|
| Dividend received / paid; cash payment on a position | G (received), K (paid); these reduce cum. receivable I / payable M, which are built up from accruals H and L | To confirm |
| Interest | AG–AJ (receivable and payable entries); AW, AX on the VM account | To confirm |
| Deposit, withdrawal, transfer between accounts | Q (to/from alloc) | To confirm |
| Collateral and variation margin movements | P (to/from VM acct), R (to future acct) | To confirm |
| Futures margin excess or deficit | AR (typed on older rows, formula on recent rows); the futures cash block is marked as lagged (`T-#`) in its header | To confirm |
| Stock borrow fee, stock loan journals | Z, AA (lending fee comes from the lending fee feed, with a typed add-on on one row) | To confirm |
| Fees, other costs, anything else | O (other cost), AN (futures others), F (manual adjustment) | To confirm |
| Swap reset or financing payment | AB (CFD realized PL) or AD, AE (CFD financing) | To confirm |
| FX forward | BM–BQ (USD), CH–CL (HKD) | To confirm |

All of these typed columns feed the JPY cash movement (column S) or the accrual balances, and so
the account NAV.

## 5. Time lag: first measurement

Script: `tools/pb_filter/match_nav_lag.py` (`extract <workbook>` then `match`). Report:
`out/sanitised/pb_nav_lag_summary.txt` (counts only).

Method. Typed numbers on the 76 account ledger sheets were taken from
`NAV_AKITO20261210_temp_USD.xlsb` (the latest version including US trades) for rows dated
14 Sep 2026 to 20 Nov 2026: 15,840 entries. Each PB misc row was paired with a ledger entry of the
same PB family and the same absolute amount (within 1) inside 7 weekdays either side of the PB file
date. Rows left over were summed per account, day and reason and the net was tried against the
account's own sheet. Lag = ledger row date minus PB file date in weekdays; negative means the ledger
row is earlier than the PB file.

| PB | Item | Rows | Matched 1:1 | Matched as daily net | Lag (weekdays: rows) | Ledger column (header) |
|---|---|---|---|---|---|---|
| MS | Collateral or margin movement | 164 | 164 | 0 | 0: 122, -2: 42 | IM and VM collateral columns; Excess Deficit (the 42 at -2) |
| Nomura | Futures margin excess or deficit | 48 | 27 | 0 | -1: 19, -2: 8 | AY Excess Deficit |
| Nomura | Stock borrow fee | 16 | 15 | 0 | 0: 7, -1: 8 | O Other Cost |
| GS | Deposit or withdrawal | 387 | 175 | 23 | 0: 100, -1: 95, other: 3 | AR Excess Deficit; Fut Others and CFD Others by currency; O Other Cost (net) |
| MS | Interest | 44 | 19 | 10 | 0: 17, -1: 4, -2: 8 | Interest receive/pay columns |
| MS | Swap cash payment | 42 | 9 | 0 | 0: 3, -1: 6 | F manual adjustment; CFD Others USD |
| GS | Dividend | 173 | 26 | 44 | mostly 0 (46) | K Pay (net) |
| Nomura | Dividend | 969 | 15 | 256 | 0: 207, -1: 50 | K Pay (net) |
| Nomura | Cash payment on a position | 165 | 8 | 4 | 0: 12 | G Dividend Receive |
| MS | Dividend | 10 | 0 | 5 | 0: 5 | G Dividend Receive (net) |
| GS | FX forward | 102 | 0 | 0 | none | none |

What this shows:

1. **The PB fund number is the ledger sheet number.** Where matching is clean, the match is on the
   sheet with the same number as the PB fund (MS collateral 164 of 164, Nomura margin 27 of 27,
   GS cash movements 171 of 175).
2. **The lag is between 0 and -2 weekdays, and it depends on the item.** Margin and collateral items
   on the futures side sit on a ledger row one or two days before the PB file date (Excess Deficit
   column, which the workbook header already marks as lagged). Fees, most interest and most
   collateral transfers sit on the same date.
3. **Many GS "deposits and withdrawals" are margin and futures or CFD cash movements**, not external
   cash: they land in Excess Deficit and the Fut Others / CFD Others columns.
4. **Dividends are entered as a daily net per account** in column K (pay) or G (receive), on the
   same date where matched. Most dividend rows are not matched yet (GS 103 of 173, Nomura 698 of
   969), so the netting rule is not established.
5. **Some misc rows carry no cash amount**: MS stock loan journals (385 of 395), futures position
   journals (75) and corporate action journals (12). These are position movements and would not be
   NAV cash adjustments.

Limits:

- Matching is on amount only. A few one-for-one matches are likely coincidences, mainly the
  dividend matches that fall on a sheet with a different number.
- Weekdays are counted without removing Japanese public holidays.
- The lag is measured against the ledger row date in one later workbook. It does not show on which
  day the entry was typed. That needs a comparison of the daily `_temp` and `_temp_USD` versions.
- Not matched does not mean not in the NAV: the item may be netted with other items, entered in
  another currency, or sit on a sheet outside the account ledgers.

Next:

1. Dividends: test netting across pay and receive, gross against withholding, and trade date or
   settle date in place of the file date.
2. FX forwards: check the FX trades sheet, which feeds the ledger by formula.
3. Compare daily workbook versions to see on which day each entry is typed (day close or USD version).

## 5a. Four-year run (history copied to `private_data/pb_history`)

Run on 13 Dec 2026 over the local copy of the historical PB reports (60,526 files, 23.9 GB, of which
22.1 GB are `.xlsm` working files that the classifier does not read). Dates covered: 04 Jan 2023 to
10 Dec 2026.

    python tools/pb_filter/classify_pb.py --src private_data/pb_history --out out/pb_classified/history --write misc --tag history

| PB | Files read | Normal rows | Misc rows | Of which flagged for review | Not a transaction |
|---|---|---|---|---|---|
| GS | 18,343 | 589,526 | 270,492 | 86,502 | 3,560 |
| MS | 16,795 | 30,756 | 39,632 | 9,137 | 55,060 |
| Nomura | 8,867 | 492,474 | 167,275 | 13,569 | 0 |

- Catalogue: 283 combinations of category values, in `out/pb_classified/history/catalogue.xlsx`
  (real labels, local) and `out/sanitised/pb_catalogue_history.txt` (masked).
- Layouts: GS and Nomura each have one main layout for the whole period (GS has 9 rare variants in
  91 files, Nomura 1 in 1 file). MS changed layout four times (154 to 162 columns; current layout
  since 04 Apr 2025). All are read by column name.
- Two files could not be used (one GS layout not recognised, one unreadable).
- Largest misc groups: GS interest (114,481 rows), Nomura dividend (113,916), GS swap reset booked as
  non-trade (85,697, review), GS deposits and withdrawals (39,102), Nomura cash payments on positions
  (38,900), GS dividend (26,157), MS stock loan journals (16,142), MS collateral movements (11,880).
- Rule gaps found: Nomura trade cancels and corrections are labelled in the activity text
  ("BUY / Cancel") and currently fall into misc for review (about 2,100 rows); they should follow
  the trade. Nomura has about 4,950 "other non-trade" rows with many distinct activity texts.
- The brokers also deliver separate dividend and swap financing reports, which are not read yet.

Next: review of the catalogue (decision per line), then the NAV link for each misc type.

## 5b. Catalogue review and NAV column matching (14 Dec 2026)

**Review decisions.** All 283 catalogue lines have a decision. `tools/pb_filter/read_decisions.py` reads them
(the catalogue is opened read-only) into `private_data/lookup/pb_decisions.csv`, with a masked summary in
`out/sanitised/pb_decisions_summary.txt`. The reviewer agreed with the script except:

| PB | Item | Script | Decision |
|---|---|---|---|
| GS | FX forward (2,560 rows) | misc | normal, a trade item |
| GS | CFD or trade section rows the rule did not recognise (116 rows) | misc, review | normal, a trade item |
| MS | One trade in another product type (1 row) | misc, review | normal, a trade item |
| MS | Futures P&L journal (1,067 rows) | normal | misc |
| GS, Nomura | Section not recognised (78 rows) | misc, review | not cash |
| Nomura | Cancels and corrections, some other non-trade items (17 lines, 4,736 rows) | misc, review | misc, reviewer not sure whether they are trade items |

**NAV column matching.** `match_nav_lag.py` now runs over the four-year misc files against the typed
entries of the 10 Dec 2026 `_temp_USD` workbook (ledger rows held from 04 Jan 2023 to 10 Dec 2026, 76 ledger
sheets, 697,277 typed entries). Matching is on amount (within 1), same account, within 7 weekdays; rows
under 100 in amount are only tested as a daily net. Results by catalogue line, with real labels and headers,
are in `out/pb_classified/history/nav_column_suggestions.xlsx`; the masked report is
`out/sanitised/pb_nav_lag_summary_history.txt`.

| PB | Item | Matched of tested | Main ledger column | Lag (weekdays) |
|---|---|---|---|---|
| Nomura | Stock borrow fee | 342 of 344 | O Other Cost | 0, some -1 |
| Nomura | Futures margin excess or deficit | 6,086 of 6,338 | R To Future acct | 0 |
| MS | Collateral or margin movement | 11,300 of 11,880 | R To Future acct, IM and VM columns | 0, some -2 |
| Nomura | Interest | 519 of 546 | O Other Cost | 0 |
| MS | Stock loan journals with cash | 97 of 102 | O Other Cost | 0 |
| GS | FX forward | 1,729 of 2,560 | FX adjustment columns, one per currency | 0 |
| MS | Futures commission journal | 1,294 of 1,905 | AO Commission | 0, wide spread |
| MS | Swap cash payment | 1,362 of 2,413 | AB CFD Realized PL | -2 and 0 |
| GS | Interest | 56,453 of 109,932 | O Other Cost, as a net per account and day | 0, some -1 |
| GS | Deposit or withdrawal | 15,461 of 33,946 | R To Future acct | 0, some -1 |
| Nomura | Cash payment on a position | 16,720 of 38,892 | G Receive and K Pay, as a daily net | 0 |
| GS | Dividend | 10,346 of 25,059 | K Pay, as a daily net | 0 |
| Nomura | Dividend | 23,635 of 113,910 | K Pay, as a daily net | 0 |
| MS | Dividend | 350 of 1,866 | K Pay | 0 |
| GS | Swap reset | 3,431 of 81,023 | AB CFD Realized PL, as a daily net | 0 |

Reading: the first group is settled (column and timing are clear). Dividends and GS interest are netted per
account and day before they are typed, and a large share is still unmatched, so the workbook figure is not a
simple sum of the PB rows for that day and reason. Swap resets hardly match at all, which fits their being
part of CFD P&L from another source and not a typed cash adjustment. Limits are as in section 5: matching
is by amount only, weekdays ignore public holidays, and the ledger row date is not the date of typing.

## 5c. Rules after review, and the final four-year run (14 Dec 2026)

Decisions given after the review: trust the script's NAV column mapping; Nomura cancels follow the trade;
GS swap resets are not misc because CFD P&L has its own process. The existing process scripts in
`private_data` may be read unmasked (scripts only; data stays masked).

Rule changes in `classify_pb.py`:
- GS swap reset: class `cfd_pnl` (normal side).
- GS FX forward: class `fx_trade`. GS rows in the trade or CFD section with an unusual side or no quantity: trade.
- MS futures P&L journal: misc. MS trade in another product type: `other_trade`.
- Nomura "side / Cancel" and similar: follow the trade, reason "cancel or correction".
- Section not recognised (GS, Nomura): not a transaction.
- A combination of category values not in the reviewed catalogue (`private_data/lookup/pb_decisions.csv`)
  is held as misc and flagged for review.
- Each misc row carries `nav_column`, `nav_basis`, `nav_lag`, `nav_confidence` from `tools/pb_filter/nav_map.csv`
  (editable; built from the matching in 5b).

Final run, 04 Jan 2023 to 10 Dec 2026, output in `out/pb_classified/history_v2/`:

| PB | Normal side | Misc | Of which flagged for review | Not a transaction |
|---|---|---|---|---|
| GS | 678,169 | 181,837 | 407 | 3,572 |
| MS | 29,690 | 40,698 | 9,136 | 55,060 |
| Nomura | 494,578 | 165,105 | 11,399 | 66 |

What the existing scripts show: dividend receivable and payable and accrued interest are currently read back
from the NAV workbook (`extract_divAccruals.py`, `extract_interest.py`), not derived from PB files; CFD P&L and
cash trades come from the Enfusion end-of-day files (`compile_cfdPnl.py`, `compile_tradesCash.py`). The
workbook holds dividends as accruals while PB dividend rows are cash on pay date, which explains the low
match rate for dividends.

## 5d. Enfusion dividend and interest cash flow report (sample of 14 Dec 2026)

File: `private_data/enfusion_reports/enfusion_all_dividend_and_interest_cash_flows.csv` (to come by API later).
The cash flow event date is the ex-date, which should be the accrual date in the NAV workbook.
Masked profile: `out/sanitised/enfusion_divint_profile.txt`; check: `out/sanitised/enfusion_divint_check.txt`
(`tools/pb_filter/check_enfusion_divint.py`, `extract_ledger_divcols.py`).

- 574 rows, 16 columns. Types: Dividend 387, Dividend Withholding Tax 183, Dividend Fee 2, Other Paid Dividend 2.
  No interest rows in this sample.
- Ex-dates 29 Sep 2026 to 14 Dec 2026; settle dates 14 Dec 2026 to 26 Feb 2027. Every row settles on or after the
  download date, so the report is the open accrual book at the time it is pulled, not a history.
- The sample was damaged by a spreadsheet program: 377 of 574 amounts read `#NAME?` (the negative ones: short-side
  dividends and withholding tax) and 75 date values were rewritten. Dates were repaired in the script; amounts cannot be.
- With only long-side gross amounts readable (195 rows), neither single rows nor daily totals per account matched
  the ledger dividend columns (G Receive, I Cum.Receivable, K Pay, M Cum.Payable) of the 10 Dec 2026 workbook,
  gross or net of 15.315%. Not conclusive: the tax and short-side amounts are missing, and the workbook is four
  days older than the report.

**Clean copy (xlsx, same day).** All 574 amounts readable: 195 long dividends, 192 short dividends, 183 withholding
tax, 2 dividend fee, 2 other paid dividend. Tested with `check_enfusion_accrual.py` against the dividend columns
of the 10 Dec 2026 workbook (`extract_ledger_divcols.py`). Result: the report does not reproduce the ledger.
- Open flows at 10 Dec against Cum.Receivable and Cum.Payable, per account: no account matched on receivable;
  on payable 2 of 35 accounts were within 5%. In total the report's open receivable is 4.9 times the ledger's
  Cum.Receivable (4.2 times net of tax) and its open payable is 0.82 times Cum.Payable.
- Flows by ex-date against the daily columns: the ledger types payable accruals (column L) on the large ex-dates
  (29 Sep, 29 Oct, 27 Nov 2026) and almost never uses the receivable accrual column (H, 3 cells in the window).
  The report's short dividends are 0.11, 0.36 and 0.05 times column L on those dates.
- Columns G Receive and K Pay are filled on most days and behave as pay-date cash, consistent with section 5b.
Open points: how the workbook treats long-side receivables (it holds far less than the report), what feeds
column L on ex-dates, and whether the report omits flows (already settled, or positions closed since ex-date).

Needed for a proper test: the raw file (not opened and saved in a spreadsheet program), pulled for a date for
which a NAV workbook is held, and if the report allows it, settled flows as well as open ones.

## 5e. How the workbook treats dividends (four years of ledger dividend columns)

Source for the ex-date payable entries is Enfusion (confirmed by the user, 14 Dec 2026). The Enfusion cash flow
report is forward looking: it leaves out flows already settled and positions since closed, so it is a guide to
types and dates, not a full history.

Counts of typed entries, 04 Jan 2023 to 10 Dec 2026, all ledger sheets:

| Column | Meaning | Typed entries | Sign |
|---|---|---|---|
| G Receive | cash received | 5,092 | positive |
| H Receivable | accrual of long dividends | 54, on one GS sheet only | positive |
| K Pay | cash paid | 8,405 | negative |
| L Payable | accrual of short dividends | 1,254, about 26 a month | negative |

- The cumulative columns move as previous + accrual - cash (I with H and G; M with L and K) on 12,522 of 13,991
  days that had an accrual or cash entry.
- Short side: accrued. A payable is typed in L, roughly one entry per account per month, and released through K
  when the cash is paid. The NAV takes the cost when accrued; the PB cash row on pay date should be neutral.
- Long side: not accrued, except on one GS sheet. Dividends received are typed in G on pay date, so the NAV takes
  the income on pay date, and Cum.Receivable is not a true receivable balance.
- For classification: a PB dividend row with a negative amount belongs to K Pay (against the L accrual); one with a
  positive amount belongs to G Receive.

## 5f. Hand-over workbook (14 Dec 2026)

`out/pb_classified/PB_misc_items_classification.xlsx`, built by `tools/pb_filter/build_report.py` from the
`history_v2` run. Sheets: Summary, Misc categories, Filter rules, Catalogue, Lag evidence, Dividends, Open
questions, How to run, and one sheet per PB with the miscellaneous rows from 01 Sep 2026 in the brokers' original
columns (GS 17,619, MS 8,199, Nomura 53,371 rows). Counts in the summary sheets cover 04 Jan 2023 to 10 Dec 2026.
The workbook holds real PB data and is for internal use. Confidence per category is derived from the share of
tested rows matched to the ledger (high 90% or more, medium 50% to 90%, low under 50%).

## 6. Open questions

1. MS futures journals (commission allocation, position allocation or roll; 110 rows): normal
   futures activity or misc? Currently misc with `review = TRUE`. Keeping them with the futures
   trade rows may double count.
2. Swap reset and financing payments (MS 42 rows, GS 4 rows) and Nomura futures margin excess or
   deficit (48 rows): trading P&L or cash adjustment? Currently misc with `review = TRUE`.
3. Nomura has 969 rows labelled "Dividend" that carry a quantity and a price, far more than GS
   (173). Are these true dividends or something else under that label?
4. Which PB date applies for the lag: trade date, settle date or the report date of the file?
5. Is the lag the same for all three PBs?

## 5g. Running the scripts from other folders (14 Dec 2026)

- Locations are read from `tools/pb_filter/paths.py`: command-line option first, then `tools/pb_filter/paths.ini` (copy `paths.example.ini`; not in git), then the defaults. `python tools/pb_filter/paths.py` prints what will be used.
- Settings: `pb_source`, `output`, `decisions`, `nav_map`, `ledger_entries`, `masked_summaries`. `classify_pb.py` also takes `--src`, `--out`, `--decisions`, `--nav-map`, `--summaries`; `build_report.py` takes `--run`, `--out`, `--decisions`, `--nav-map`.
- To run elsewhere, copy `tools/pb_filter` (with `nav_map.csv`), `tools/desensitise` and `private_data/lookup/pb_decisions.csv`; the two csv files are not in git.
- Checked on the sample folder: counts identical to the earlier sample run (`pb_classification_summary_recheck.txt`).
