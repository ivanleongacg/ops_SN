# S_N view structure diagram: how to read it and how to check it against the NAV workbook

Files in this folder:

| File | What it is |
|---|---|
| `architecture.drawio` | The proposal, two pages. Open with draw.io (desktop or app.diagrams.net) |
| `architecture.pdf` | Both pages on one PDF page, for reading without draw.io. Rendered from the `.drawio` file, so fonts and wrapping can differ slightly |
| `architecture_1_sources_to_nav.pdf` | Page 1 only (sources to NAV), rendered the same way |
| `architecture_2_share_class_detail.pdf` | Page 2 only (share class detail), rendered the same way |
| `source_file_locations.txt` | Where each source file is, by diagram cell, with what is still missing |
| `tech_stack.drawio` | Two pages on how data moves into BigQuery and what runs it. Part 1: the one-off October backfill, run by hand. Part 2: the daily pipeline, where scheduled jobs put files into Cloud Storage. Colours show what exists, what is to build and what is not decided |
| `tech_stack_1_october_backfill.pdf`, `tech_stack_2_daily_pipeline.pdf` | One-page PDF of each part |
| `bucket_structure.md` | Cloud Storage bucket layout: folders per source, what the load adds, and the open points with a proposed answer for each |

Detail per view (grain, keys, inputs), assumptions and open questions are in
`docs/To_Do_List/3_proposed_view_structure_notes.md`. How the workbook calculates is in
`docs/nav_calculation`.

Status: design proposal, 15 Dec 2026. Nothing in the diagram exists in BigQuery yet.

## 1. How to read the diagram

**Page 1, sources to NAV.** Read top to bottom. Each band is one layer and one dataset.

| Band | Dataset | Meaning |
|---|---|---|
| 1. Source files | none | The file as it arrives, with grain and frequency |
| 2. Raw landing tables | `sn_raw` | The file loaded as it is |
| 3. Staging views | `sn_stg` | Same data, typed, one version per date, with an explicit account |
| 4. Component views | `sn_comp` | One view per NAV component |
| 5. Ledger and fund views | `sn_nav` | Account ledger, account NAV, master fund, feeder, share classes |
| 6. Check views | `sn_chk` | Reconciliations. None feeds NAV |
| Left lane | `sn_input`, `sn_ref` | Entries typed by a person, and reference tables |

**Page 2, feeder to share class NAV.** Expands the box "Share class inputs and views" of page 1.

**Each box** shows the object name in bold, then its grain (one row per what), then what it holds.

**Arrows** point from what is read to what reads it.

**Colours and borders:**

| Look | Meaning |
|---|---|
| Blue | Table loaded from a file, or a snapshot table |
| Purple | Table typed by a person |
| White | Reference table |
| Green, yellow, orange | Views: staging, component, ledger and fund |
| Pink | Check view |
| Red, dashed | Not known yet, or to confirm |
| Yellow, dashed | Calculated for a check only, not part of NAV |

**Arrows that are left out**, to keep the page readable:

- Reference tables (`ref_*`) and `stg_fx_rate` are read by many views.
- Check views name what they read inside the box.
- `[prior]` on page 2 marks a view that reads `snap_share_class_daily` for an earlier date.

The notes file lists every input of every view.

## 2. How the diagram relates to the workbook sheets

Sheet ids (`S67` and so on) are the sheet order used in `docs/nav_calculation`. Names shown as `~xxxxxx`
are masked there; the real names are in the local lookup file. Column letters are those of the Master
sheet.

### Input sheets

| Workbook sheet | Holds | In the diagram |
|---|---|---|
| S160 `TradeFile_ALL` | Trades, one row each | `raw_enf_trade`, `stg_enf_trade`, then `comp_cash_trade` and `comp_fut_opt_trade_cash` |
| S146 to S151 `Cash_~a377c3_<CCY>` | Cash equity long and short market value, date x account | `raw_enf_position`, `stg_enf_position`, `comp_equity_mv` |
| S154 to S159 `Fut_CFD_PL_<CCY>` | Futures and CFD realized and unrealized P&L, date x account | `raw_enf_pnl`, `stg_enf_pnl`, then `comp_cfd_pnl` and `comp_futures_pnl` |
| S153 `Fut_Pos` | Required margin, date x account | `raw_margin_result`, `stg_margin`, `comp_futures_margin` |
| S152 `LendingFee_ALL` | Stock loan fee and CFD financing, date x account | `raw_lending_fee`, `stg_lending_fee`, `comp_lending_fee` (source: daily lending fee workbook) |
| S145 `USD-JPY` | FX rates, six currencies | existing BigQuery FX rate table (read in place), `stg_fx_rate` |
| S161 FX transactions | FX legs per account | `raw_fx_transaction`, `stg_fx_trade`, `comp_fx_position` |
| S12 `Cash Balance` | External cash statement | `raw_ext_cash_statement`, `stg_ext_statement` |

In the workbook an account is found by its column position on these sheets. In the diagram it is a key,
`account_id`, held in `ref_account`.

### Account ledger sheets

| Workbook | In the diagram |
|---|---|
| S67 `Master`, S68 to S106 `M#`, S107 to S129 and S130 to S143 (the two other PB families): 77 sheets, one row per business date | `nav_account_ledger_daily` (one row per date, account, currency and ledger item) and `nav_account_daily` (one row per date and account) |
| Typed cells in those sheets | `in_manual_adjustment`, and PB misc items through `stg_pb_misc_item` and `stg_adjustment` |
| Typed history above the live rows | `in_opening_balance` at the cut-over date |

Ledger columns (Master sheet) and the view that supplies them:

| Columns | Item | Supplied by |
|---|---|---|
| G to N | Dividends: received, accrued, paid, cumulative | `comp_dividend` |
| O, P, Q | Other cost, to/from VM account, to/from allocation | `comp_adjustment` |
| R, AQ, AR | To future account, required margin, excess or deficit | `comp_futures_margin` |
| S, T | Cash movement and cash balance, JPY | Calculated in `nav_account_ledger_daily` |
| V, W | Buy and sell, JPY | `comp_cash_trade` |
| X, Y | Long and short market value, JPY | `comp_equity_mv` |
| Z, AA, AD, AE | Lending fee and CFD financing, daily and cumulative | `comp_lending_fee` |
| AB, AC | CFD realized and unrealized P&L | `comp_cfd_pnl` |
| AG to AJ | Interest receivable and payable | `comp_adjustment` |
| AK, AL | Futures realized and unrealized P&L | `comp_futures_pnl` |
| AM | Futures and option commission | `comp_fut_opt_trade_cash` |
| AO, AP | Futures cash, future account value | Calculated in `nav_account_ledger_daily` |
| AS to AU | Option value and cost | `comp_option_value` |
| AV to AX | PB variation margin account | `comp_adjustment` |
| Currency blocks (USD, HKD and others) | The same items per currency | The same views, one row per currency |
| FX trade columns in each currency block | FX position | `comp_fx_position` |
| CO to CR | Cash outside the PB | `comp_adjustment` |
| E, C, D | GAV, NAV, daily P&L | `nav_account_daily` |

### Fund, share class and output sheets

| Workbook sheet | In the diagram |
|---|---|
| S67 columns CS to DZ: total value, expenses, master fund NAV | `nav_master_fund_daily`, `in_fund_expense` |
| S59 feeder | `nav_feeder_gav_daily`, `nav_feeder_nav_daily` |
| S21 to S32 class and series sheets | `nav_share_class_daily` |
| S33 to S52 hidden closed series | Not rebuilt. History only |
| S53 `Threshold` | `nav_class_threshold_daily`, `ref_hurdle_rate` |
| S54 to S57 allocation of the masked item `~3d189a` | `nav_class_alloc_tbc_daily` |
| S58 `Weight` | `nav_class_weight_monthly` |
| S60 to S65 FX forward sheets | `in_fx_forward_contract`, `in_fx_forward_point`, `nav_fx_forward_valuation_daily` |
| S162, S163 `Redemption - JPY / USD` | `in_redemption_order`, `nav_redemption_valuation` |
| S164 to S201 investor and series sheets | `in_subscription_order`, `in_series_roll_event`, `nav_investor_holding_daily` |
| S202 investor list | `ref_investor_account` |
| S18 `Performance` | `nav_performance` |
| S13 to S15 P&L per PB family | `nav_book_pnl_daily` |

### Control sheets

| Workbook sheet | In the diagram |
|---|---|
| S06 to S11 cash reconciliation per currency | `chk_cash_vs_statement` |
| S03 portfolio valuation check | `chk_valuation_vs_admin` |
| S66 `Master_Recon` and the recon block at the foot of each ledger sheet | `chk_account_nav_vs_admin` |
| S05 series check | `chk_series_vs_admin` |
| S19 `Perf check` | `chk_performance` |
| S58 weight totals | `chk_class_weight` |
| Side block of the FX forward sheets | `chk_fx_forward_vs_third_party` |

### Sheets with no box

| Workbook sheet | Why |
|---|---|
| S02 `Reporting`, S16 P&L summary (returns, payout), S144 `Commission` | Reports built on top of NAV. Outside this proposal |
| S04 master cash balance check | Settled-basis cash check. Not yet a view; to decide with the list of required checks |
| S01 change log, S17, S20, S203 | Notes, old copies or one-off investigation |

### Boxes with no sheet

| Box | Why it exists |
|---|---|
| `raw_pb_activity_*`, `stg_pb_activity`, `stg_pb_misc_item`, `in_pb_misc_decision`, `chk_pb_misc_pending` | PB files are not in the workbook. They replace typing the misc items by hand |
| `comp_cfd_pnl_pb`, `chk_cfd_pnl_vs_pb`, `chk_margin_vs_pb` | In-house figures against the PB. In the workbook this is done by eye |
| `raw_pb_dividend_*`, `stg_pb_dividend` | Source for dividend accruals on ex-date |
| `raw_pb_fut_*`, `stg_pb_futures_account` | PB figure the futures margin excess or deficit is tied to |
| `ref_account`, `ref_calendar`, `ref_ledger_item`, `ref_pb_misc_map` | Replace column positions, `WORKDAY` and typed mappings |
| `snap_nav_daily`, `snap_share_class_daily` | Keep each day's result; the workbook keeps history as typed values |
| `raw_workbook_nav`, `stg_workbook_nav`, `chk_nav_vs_workbook`, `chk_load_completeness` | For the parallel run against the workbook |

## 3. How to validate

1. **Coverage.** Go down the sheet list of the workbook. Every sheet should appear in section 2, either
   mapped to a box or listed under "Sheets with no box". Anything missing is a gap in the proposal.
2. **Inputs.** For each input sheet, confirm the source file named in band 1 is the one pasted today,
   and that the grain in the box matches (per trade, per date and account, and so on).
3. **One ledger column at a time.** On the Master sheet, take a column from the ledger table above,
   click a live row, and read the formula. The sheets it reads should be the ones mapped to the view in
   the "Supplied by" column.
4. **Typed cells.** For a column that is typed, confirm it can be expressed as a row of
   `in_manual_adjustment` (date, account, currency, item, amount, reason) or comes from a PB misc item.
5. **Totals.** Check the chain account NAV, master fund NAV, feeder, class NAV against the order of
   the orange boxes on page 1 and page 2.
6. **Controls.** For each reconciliation used in the daily process, find its check view. A control with
   no view is a gap.
7. **Red boxes.** Each one is a question in section 10 of the notes file. Answering it removes the box
   or turns it into a normal one.

Known points to look at first:

- Component 1, "Cash Pos": cash equity positions (`comp_equity_mv`) or cash balance (in
  `nav_account_ledger_daily`).
- Component 6, "PWD TBC": no box could be drawn.
- The lending fee has no source file.
- The workbook reads a PMS trade file; the diagram assumes the Enfusion trade file.
