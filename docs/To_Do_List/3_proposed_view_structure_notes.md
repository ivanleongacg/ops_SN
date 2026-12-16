# Task 3: Proposed BigQuery view structure for S_N

Companion to `docs/diagrams/architecture.drawio` (page 1: sources to NAV; page 2: feeder to share class NAV).
Status: design proposal for review, 15 Dec 2026. No table or view has been built and nothing was run
against BigQuery.

## 1. Basis

| Read | Used for |
|---|---|
| `docs/nav_calculation` (README, core chain, sections A to D) | What the workbook calculates and in what order |
| `docs/To_Do_List/2_Classify_exceptional_items_context.md`, `tools/pb_filter/nav_map.csv` | PB misc items, their ledger column and lag |
| Scripts in `private_data` (`compile_*.py`, `extract_*.py`, `generate_*.py`) | Which input files exist today and how they are shaped |

Limits:

- The workbook was analysed from a masked extract. No values were seen, so signs and units are assumptions.
- The VBA was not extracted. Any step done by macro is not in this design.
- Only scripts were read. No data file, PB file or workbook was opened, and the N: drive was not accessed.
- The diagram was checked by script for well-formed XML, overlapping boxes and arrows crossing boxes. It
  has not been opened in draw.io.

## 2. Decisions used for this version

| Point | Decision (15 Dec 2026) |
|---|---|
| Diagram scope | Full chain on page 1; share class detail on page 2 |
| BigQuery | Nothing exists yet for S_N. Names below are proposed. Project is written as `<project>` |
| History | Calculate forward from a cut-over date, with opening balances loaded from the workbook |
| Refresh | One run per day after the end-of-day files |

## 3. Datasets and naming

| Dataset | Holds | Object prefix |
|---|---|---|
| `sn_raw` | Tables: files as delivered, append-only, with file name, business date and load time | `raw_` |
| `sn_input` | Tables: entries typed by a person (adjustments, opening balances, expenses, orders, FX forwards) | `in_` |
| `sn_ref` | Tables: reference data | `ref_` |
| `sn_stg` | Views: typed, de-duplicated (latest file per business date), keyed by `account_id` | `stg_` |
| `sn_comp` | Views: one per NAV component | `comp_` |
| `sn_nav` | Views: ledger, account, master fund, feeder, share class. Two snapshot tables | `nav_`, `snap_` |
| `sn_chk` | Views: reconciliations and controls. None feeds NAV | `chk_` |

Common keys: `business_date`, `account_id` (book, `MASTER<n>`, plus PB), `currency` (ISO code),
`ledger_item` (code from `ref_ledger_item`), `class_series`.

## 4. Sources

| Source | File today | Grain | Arrives | Raw table |
|---|---|---|---|---|
| Enfusion positions | `EOD_Daily_Pos_*.csv` | Position | Daily | `raw_enf_position` |
| Enfusion P&L | `EOD_Daily_PnL_*.csv` | Position | Daily | `raw_enf_pnl` |
| Enfusion trades | `EOD_Trades_Ops_*.csv` | Trade | Daily | `raw_enf_trade` |
| PB dividend and accrual reports (GS, MS, Nomura) | One report format per PB | Dividend event | To confirm | `raw_pb_dividend_gs`, `raw_pb_dividend_ms`, `raw_pb_dividend_nomura` |
| PB futures account files | GS journal entries; Nomura daily account summary; MS to confirm | PB file row | Daily | `raw_pb_fut_journal_gs`, `raw_pb_fut_summary_nomura` |
| PB daily activity (GS, MS, Nomura) | One file per account per day, through `tools/pb_filter/classify_pb.py` | PB file row, with class, misc reason and review flag | Daily | `raw_pb_activity_gs`, `_ms`, `_nomura` |
| Futures margin requirement | `MarginResult_*.csv` | Account and PB | Daily | `raw_margin_result` |
| Lending fee and CFD financing | One lending fee workbook per day. System-produced or typed: to confirm | Date x account | Daily | `raw_lending_fee` |
| FX rates | Existing BigQuery FX rate table used by other projects, read in place. The Enfusion `EOD_FX_PBD` report was tested as an alternative and did not reproduce the workbook's USD/JPY rate | Currency x date | Daily | none (read in place) |
| FX transactions | Pasted custody report | Transaction leg | To confirm | `raw_fx_transaction` |
| PB cash statement, administrator reports | Pasted per run | Account x currency; account; series | To confirm | `raw_ext_cash_statement`, `raw_admin_valuation`, `raw_admin_balance`, `raw_admin_series` |
| NAV workbook results | The workbook, during the parallel run | Date x level (account, master, class) | Daily | `raw_workbook_nav` |
| Manual adjustments | Typed ledger cells | Entry | As they occur | `in_manual_adjustment` |
| Opening balances | Workbook at the cut-over date | Account x currency x ledger item | Once | `in_opening_balance` |
| Fund expenses | Typed daily amounts in USD | Date x fund level x expense type | Daily | `in_fund_expense` |
| Subscriptions and redemptions | Redemption and investor sheets | Order | Dealing dates | `in_subscription_order`, `in_redemption_order`, `in_series_roll_event` |
| FX forward contracts | FX forward sheets | Contract; contract x valuation date | As dealt; points frequency to confirm | `in_fx_forward_contract`, `in_fx_forward_point` |
| Share class data | Class sheets, threshold sheet, investor list | Class series; effective date; investor account | On change | `ref_share_class_series`, `ref_hurdle_rate`, `ref_investor_account` |

Reference tables:

| Table | Grain | Purpose |
|---|---|---|
| `ref_account` | Account | Book, PB, PB fund number, trade file portfolio code, currencies, settlement lag, open and close dates. Replaces the workbook's lookups by column position and sheet name |
| `ref_calendar` | Date | Business days with Japanese holidays. The workbook uses `WORKDAY` without a holiday list |
| `ref_ledger_item` | Ledger item | Code, workbook column, flow or balance, whether it moves cash, whether it is in GAV and NAV |
| `ref_pb_misc_map` | PB x misc reason | `nav_map.csv`: ledger item, basis (single or daily net), lag in weekdays, confidence |

## 5. Views

### Staging (`sn_stg`)

| View | Grain | Keys | Reads |
|---|---|---|---|
| `stg_enf_position` | Date x account x instrument | business_date, account_id, instrument | `raw_enf_position`, `ref_account` |
| `stg_enf_pnl` | Date x account x instrument | same | `raw_enf_pnl`, `ref_account` |
| `stg_enf_trade` | Trade, latest version | trade reference | `raw_enf_trade`, `ref_account` |
| `stg_pb_dividend` | Dividend event, three PBs in common columns | account_id, instrument, ex-date, type | `raw_pb_dividend_*`, `ref_account` |
| `stg_pb_futures_account` | Date x account; margin excess or deficit and cash moved, as reported by the PB | business_date, account_id | `raw_pb_fut_journal_gs`, `raw_pb_fut_summary_nomura`, `ref_account` |
| `stg_pb_activity` | PB file row, three PBs in common columns | pb, source file, source row | `raw_pb_activity_*`, `ref_account` |
| `stg_pb_misc_item` | Misc row, or daily net per account and reason | pb, account_id, pb_date, misc_reason | `stg_pb_activity`, `ref_pb_misc_map`, `ref_calendar` |
| `stg_adjustment` | Date x account x currency x ledger item x source row | business_date, account_id, currency, ledger_item, source id | `in_manual_adjustment`, `stg_pb_misc_item`, `in_pb_misc_decision` |
| `stg_margin` | Date x account | business_date, account_id | `raw_margin_result`, `ref_account` |
| `stg_lending_fee` | Date x account | business_date, account_id | `raw_lending_fee` |
| `stg_fx_trade` | FX leg | account_id, trade date, currency pair | `raw_fx_transaction`, `ref_account` |
| `stg_fx_rate` | Date x currency, rate to JPY | business_date, currency | existing BigQuery FX rate table, `ref_calendar` |
| `stg_ext_statement` | Date x account or series x item | business_date, key, item | `raw_ext_cash_statement`, `raw_admin_*` |
| `stg_workbook_nav` | Date x level x key | business_date, level, key | `raw_workbook_nav` |

### Components (`sn_comp`)

| View | Grain | Measures | Reads |
|---|---|---|---|
| `comp_equity_mv` | Date x account x currency | Long and short market value | `stg_enf_position` |
| `comp_cash_trade` | Date x account x currency | Buy and sell settlement amount, equities | `stg_enf_trade` |
| `comp_cfd_pnl` | Date x account x currency | Realized, unrealized | `stg_enf_pnl` |
| `comp_cfd_pnl_pb` | Date x account x currency | CFD P&L per the PB. Check only | `stg_pb_activity` |
| `comp_futures_pnl` | Date x account x currency | Realized, unrealized | `stg_enf_pnl` |
| `comp_option_value` | Date x account x currency | Market value, cost | `stg_enf_pnl` |
| `comp_fut_opt_trade_cash` | Date x account x currency | Futures and option commission, option premium | `stg_enf_trade` |
| `comp_futures_margin` | Date x account | Required margin; excess or deficit tied to the PB futures file | `stg_margin`, `stg_pb_futures_account`, `stg_adjustment` |
| `comp_lending_fee` | Date x account | Stock loan fee, CFD financing, daily amounts | `stg_lending_fee` |
| `comp_dividend` | Date x account x currency | Accrued, received, paid | `stg_pb_dividend`, `stg_adjustment` |
| `comp_fx_position` | Date x account x currency pair | JPY leg, foreign leg | `stg_fx_trade` |
| `comp_adjustment` | Date x account x currency x ledger item | Other cost, transfers, interest, variation margin account, cash outside the PB | `stg_adjustment` |

### Ledger and fund (`sn_nav`)

| View | Grain | Content | Reads |
|---|---|---|---|
| `nav_ledger_movement` | Date x account x currency x ledger item x source view | All component views stacked in one long form | All `comp_` views except `comp_cfd_pnl_pb` |
| `nav_account_ledger_daily` | Date x account x currency x ledger item | Movement and balance. Balance = opening balance + running sum. Cash by currency, accruals, futures account with estimated excess or deficit, FX position | `nav_ledger_movement`, `in_opening_balance`, `stg_fx_rate`, `ref_ledger_item`, `ref_calendar` |
| `nav_account_daily` | Date x account | GAV, NAV, daily P&L in JPY | `nav_account_ledger_daily`, `stg_fx_rate` |
| `nav_book_pnl_daily` | Date x book x PB | Daily, MTD, YTD P&L | `nav_account_daily`, `ref_account` |
| `nav_master_fund_daily` | Date | Sum of account NAV + adjustment + cumulative expenses | `nav_account_daily`, `in_fund_expense`, `stg_adjustment`, `stg_fx_rate` |
| `nav_feeder_gav_daily` | Date | Master fund value, FX forward P&L, feeder cash, expense accruals | `nav_master_fund_daily`, `nav_fx_forward_valuation_daily`, `nav_redemption_valuation`, `in_fund_expense`, `stg_adjustment` |
| `nav_fx_forward_valuation_daily` | Contract x date | Revaluation rate, unrealized P&L | `in_fx_forward_contract`, `in_fx_forward_point`, `stg_fx_rate` |
| `nav_redemption_valuation` | Redemption order | Price, units, proceeds, performance fee | `in_redemption_order`, `snap_share_class_daily` |
| `nav_class_units_daily` | Class series x date | Units in issue | `in_subscription_order`, `in_series_roll_event`, `nav_redemption_valuation` |
| `nav_investor_holding_daily` | Class series x investor account x date | Units held | Orders, roll events, `nav_redemption_valuation`, `ref_investor_account` |
| `nav_class_weight_monthly` | Month-end x class series | Share of fund NAV used for the next month | `snap_share_class_daily`, `in_subscription_order`, `nav_redemption_valuation`, `nav_fx_forward_valuation_daily` |
| `nav_class_alloc_tbc_daily` | Class series x date | Class share of the amount shown in the workbook under the masked name `~3d189a` | `nav_class_weight_monthly`, `nav_redemption_valuation`, fund-level amount (source to confirm) |
| `nav_class_threshold_daily` | Class series x date | Hurdle base, threshold per unit | `ref_hurdle_rate`, `snap_share_class_daily` |
| `nav_share_class_daily` | Class series x date | Weight, GAV, fees, NAV, units, NAV per unit | `nav_feeder_gav_daily` and the six class views above, `ref_share_class_series` |
| `nav_feeder_nav_daily` | Date | Feeder GAV + management and performance fees from the classes | `nav_feeder_gav_daily`, `nav_share_class_daily` |
| `nav_performance` | Class series x date | Weekly, MTD, YTD, ITD returns; AUM | `nav_share_class_daily`, `stg_fx_rate` |
| `snap_share_class_daily` (table) | Class series x date | Class results written by the daily run, read back for earlier dates | `nav_share_class_daily` |
| `snap_nav_daily` (table) | Date x level x key | Each day's NAV as calculated on that day | Account, master, feeder and class views |

### Checks (`sn_chk`)

| View | Grain | Compares | Reads |
|---|---|---|---|
| `chk_load_completeness` | Date x source | Files expected, loaded, row counts | `sn_raw`, `ref_account`, `ref_calendar` |
| `chk_pb_misc_pending` | Misc item | Items not yet in the ledger | `stg_pb_misc_item`, `in_pb_misc_decision` |
| `chk_cfd_pnl_vs_pb` | Date x account x currency | In-house CFD P&L less PB | `comp_cfd_pnl`, `comp_cfd_pnl_pb` |
| `chk_margin_vs_pb` | Date x account | Estimated less actual excess or deficit | `nav_account_ledger_daily`, `stg_pb_misc_item` |
| `chk_cash_vs_statement` | Date x account x currency | Ledger cash less PB statement | `nav_account_ledger_daily`, `stg_ext_statement` |
| `chk_valuation_vs_admin` | Date x account x asset type | Positions less administrator valuation | `sn_comp` views, `stg_ext_statement` |
| `chk_account_nav_vs_admin` | Month-end x account x item | Ledger balances less administrator | `nav_account_ledger_daily`, `stg_ext_statement` |
| `chk_series_vs_admin` | Date x class series x metric | Class figures less administrator report | `nav_share_class_daily`, `stg_ext_statement` |
| `chk_class_weight` | Month-end | Weights sum to 1; weight date is the prior month-end | `nav_class_weight_monthly` |
| `chk_fx_forward_vs_third_party` | Hedge book x month-end | Forward valuation less third-party figure | `nav_fx_forward_valuation_daily` |
| `chk_performance` | Class series x date x rule | Return rules of the performance check sheet | `nav_performance` |
| `chk_nav_vs_workbook` | Date x level x key | BigQuery less workbook, for the parallel run | `snap_nav_daily`, `stg_workbook_nav` |

## 6. Where the six components sit

| Meeting note | Proposed view | Comment |
|---|---|---|
| 1. Cash Pos, Ccy +/- | `comp_equity_mv`; cash balance by currency in `nav_account_ledger_daily` | Two readings exist. `compile_cashPos.py` builds cash equity positions, long and short by currency. The calculation notes mapped this item to the cash balance columns. Both are in the design; which one the note means is a question below |
| 2. Estimated Lending | `comp_lending_fee` | Source is the daily lending fee workbook |
| 3. Fut Position, Estimated Margin | `comp_futures_margin`, `comp_futures_pnl`, futures account in `nav_account_ledger_daily`, `chk_margin_vs_pb` | Estimate from the margin file; tied to the PB futures file, as xc's script does |
| 4. CFD FIFO versus PB; CFD and futures P&L in house | `comp_cfd_pnl`, `comp_futures_pnl` (in-house), `comp_cfd_pnl_pb`, `chk_cfd_pnl_vs_pb` | The workbook holds no FIFO calculation. Where FIFO is done is a question below |
| 5. Cash Trade +/- | `comp_cash_trade` | Buy and sell amounts by currency |
| 6. PWD TBC | None | Not identified in the workbook notes or the scripts |

## 7. Manual entries and PB misc items

**Manual entries.** Every typed number in the workbook becomes a row in a table, never a value inside a
view:

- `in_manual_adjustment`: business_date, level (account, master, feeder, class), key, currency,
  ledger_item, amount, reason, entered_by, entered_at. Covers the typed ledger columns, the month-end
  add-ons inside formula cells and the corrections found inside pasted inputs.
- `in_fund_expense`, the order tables and the FX forward tables hold the remaining typed inputs.
- Rates now hard-coded in formulas (management fee, performance fee, hurdle) go to
  `ref_share_class_series` and `ref_hurdle_rate`, with effective dates.

**PB misc items.**

1. The task 2 classifier output is loaded to `raw_pb_activity_*` with its class, misc reason and review
   flag.
2. `stg_pb_misc_item` joins misc rows to `ref_pb_misc_map` and adds the ledger item, the basis and the
   NAV date. NAV date = PB date moved by the mapped lag in business days (measured lag is 0 to -2
   weekdays, by item). Items mapped as "daily net per account" are summed per account, date and reason.
3. `stg_adjustment` takes items with high confidence and no review flag directly. Any other item enters
   only after a row in `in_pb_misc_decision` accepts it or changes its ledger item or date.
   `chk_pb_misc_pending` lists what is waiting.
4. Dividends follow the pattern found in task 2: short side accrued on ex-date and released when paid,
   long side taken on pay date.
5. Rows with no cash amount (position journals, corporate action journals) stay in `stg_pb_activity` and
   do not reach the ledger.

## 8. Assumptions

1. `account_id` is the book (`MASTER<n>`) plus the PB, as in the Enfusion files. The PB fund number equals
   the ledger sheet number (supported by the task 2 matching).
2. Enfusion files are the source for positions, P&L and trades, as in the current scripts. The workbook
   itself reads a pasted PMS trade file.
3. The Enfusion hierarchy and instrument filters in the scripts (`MAIN`, `CFDEQ`, instrument type, swap
   flag) define cash equity, CFD, futures and options.
4. One table per PB for the raw activity rows, because the brokers' columns differ and changed over time.
5. The rebuild follows the intended logic. The formula anomalies listed in the calculation notes are not
   reproduced.
6. Balances can be built as opening balance plus running sum. The workbook rounds the cash balance down
   each day, which a running sum does not repeat exactly.
7. A late or corrected file changes the views for past dates. `snap_nav_daily` keeps what was calculated
   on the day.
8. The high-confidence rule in section 7 point 3 is a proposal, not something measured.

## 9. Not known yet

- What the macros do.
- Source of the lending fee and CFD financing estimate, of FX rates, and of the margin result file.
- Whether the GS journal export read by `generate_futures_cash.py` is covered by the PB daily activity
  files.
- Meaning and source of the amount under the masked name `~3d189a`, and of the cash held outside the PB.
- The FX position valuation formula, which the calculation notes flag as needing confirmation.
- Which PB date the lag is counted from (trade date, settle date or file date).
- Frequency of the administrator reports.

## 10. Open questions for xc

1. What is item 6, "PWD TBC"?
2. Item 1, "Cash Pos, Ccy +/-": cash equity positions by currency, or cash balance by currency?
3. Item 4: where is the CFD FIFO calculation done, and what is "PMS Trade File Fifo Aug"? Does BigQuery
   need to compute FIFO lots from trades, or take realized P&L from Enfusion?
4. Trade source for cash trades and commission: Enfusion `EOD_Trades_Ops` or the PMS trade file?
5. Where does the lending fee estimate come from?
6. Should the rebuild reproduce the workbook as it is, or the intended logic (assumption 5)?
7. Is the futures account roll-forward acceptable as running sums in a view, or should the account ledger
   be written to a table each day, as proposed for share classes?
8. Is a frozen daily snapshot (`snap_nav_daily`) wanted, and should a past NAV ever be restated?
9. Which GCP project is the target, and are the dataset names acceptable?
10. Which cut-over date, and who supplies the opening balances?
11. Which checks are required, with what tolerances and sign-off?
12. Should PB misc items with high confidence enter the ledger without review?
