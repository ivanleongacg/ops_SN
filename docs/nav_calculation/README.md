# How the NAV workbook calculates NAV

Analysis of the NAV workbook dated 03 Dec 2026 (203 sheets, 26 hidden, contains a VBA project).
Purpose: record the data sources, calculations and structure before rebuilding the calculation as
database tables and views.

## Documents

| Document | Contents |
|---|---|
| [01_core_calculation_chain.md](01_core_calculation_chain.md) | The NAV chain: account ledger, master fund total, feeder, share classes, performance |
| [sections/A_inputs.md](sections/A_inputs.md) | Raw input sheets: trade file, market values, lending fee, futures positions, futures/CFD P&L, FX rates, FX trades, cash statement, cash reconciliations by currency |
| [sections/B_reporting_and_cash_recon.md](sections/B_reporting_and_cash_recon.md) | Weekly reporting sheet, valuation and cash reconciliations, month-end recon collector, change log |
| [sections/C_share_class_mechanics.md](sections/C_share_class_mechanics.md) | Performance fee threshold, series tracking, weights, FX forwards, subscriptions and redemptions |
| [sections/D_pl_rollup_and_monthly_variants.md](sections/D_pl_rollup_and_monthly_variants.md) | Account ledger layouts by family, P&L roll-ups, performance checks |

## How this was produced

The workbook is confidential, so it was never read directly. `tools/desensitise/extract_structure.py`
opened it locally in Excel (read-only, macros disabled, links not updated) and wrote
`out/sanitised/workbook_structure.txt`, which is the only thing analysed. In that extract:

- Numbers, dates and booleans in cells are reduced to a type and a count.
- Text keeps only words on a generic allowlist (`tools/desensitise/allowlist.txt`). Every other word is
  a token `~xxxxxx` (the same word always gives the same token) and every digit run is `#`.
- Numbers inside formulas are `<num>` unless they are whole numbers from 0 to 366 or powers of ten.
- The script scans its own output and writes nothing if any non-allowlisted word remains.

The token-to-word lookup is in `private_data/lookup/tokens.json` on the owner's machine.

Limits of this analysis:

- No values were seen, so nothing here confirms that a formula gives the right number.
- VBA code was not extracted. Any step done by macro (for example pasting inputs or rolling dates) is
  not documented.
- Hard-coded rates and constants are known to exist but not their values.
- Sections A to D were each written from the extract in a single pass; the findings below marked
  "to confirm" have not been checked a second time.

## Glossary of masked names

Meanings marked *(inferred)* should be confirmed against the lookup file.

| Token | Where it appears | Meaning |
|---|---|---|
| `~ec2f1e`, `~dbeeb5`, `~914e60` | Column groups in input sheets; sheet families `M#`, `~dbeeb5#`, `~914e60#`; P&L sheets | Three account families. One book (`MASTER<n>`) can have one account in each *(inferred)* |
| `~c90c26` | `PL_~c90c26` (S14) | P&L roll-up for the `~dbeeb5#` accounts |
| `~cd7c04` | S59, S05, labels next to "Master Fund" | Feeder-level fund sheet *(inferred)* |
| `~6b7940`, `~27ad0f`, `~3be862` | Class sheets S21–S52 | Share class names; suffixes `-R` and `-~dedcb0` are two variants of a class |
| `~36a399` | Prefix on S21–S25 | USD-denominated classes *(inferred from the Performance sheet)* |
| `~3d189a` | S54–S57; column M of class sheets; feeder column Z | An amount allocated to classes outside the performance fee; meaning not established |
| `~8369ba` | Account sheet columns CO–CR; S03; recon blocks | Cash held outside the prime broker, and the party whose statement is reconciled *(inferred)* |
| `~bf6a40` | `Cash_~bf6a40_<CCY>` (S06–S11); "Row Number" in recon blocks | External statement used for reconciliation *(inferred)* |
| `~a377c3` | `Cash_~a377c3_<CCY>` (S146–S151) | Source of cash-equity long/short market values |
| `~17e9ce` | Account sheet columns BM–BQ, CH–CL | FX trades booked to the account *(inferred)* |
| `~8583f0` | Columns F, J, N, CU and others | Manual adjustment columns *(inferred)* |
| `~296398` | Trade file keys such as `date_E_~296398` | Portfolio code of the account; typed into each account sheet's formulas |

## Structure

| Layer | Sheets | Role |
|---|---|---|
| Raw inputs (pasted) | S160 TradeFile_ALL; S146–S151 Cash_`~a377c3`_CCY; S152 LendingFee_ALL; S153 Fut_Pos; S154–S159 Fut_CFD_PL_CCY; S161 FX trades; S145 USD-JPY; S12 Cash Balance | Daily data. The wide sheets hold one row per date and one column block per account |
| Account ledgers | S67 Master; S68–S106 `M#`; S107–S129 `~dbeeb5#`; S130–S143 `~914e60#` | 77 accounts, one row per business date; compute account NAV and daily P&L |
| Fund level | S67 columns CS–DZ; S59 feeder | Master fund total, expenses, feeder GAV and NAV |
| Share classes | S21–S32 live; S33–S52 hidden history; S53 Threshold; S54–S57 series tracking; S58 Weight; S60–S65 FX forwards; S162–S163 Redemption; S164–S201 investor/series sheets; S202 investor list | Units, NAV per unit, management and performance fees |
| Outputs | S18 Performance; S02 Reporting; S13–S16 P&L | Returns, AUM, weekly report, P&L by book |
| Controls | S03–S11, S19, S66, S203; recon blocks at the foot of ledger sheets | Reconciliations and checks; none feeds NAV |
| Not in the chain | S01 change log; S17, S20 old copies with errors; S144 Commission report | |

## Data sources

| Source | Sheet | Grain | Used for |
|---|---|---|---|
| PMS trade file | S160 (about 68,000 rows) | One row per trade | Buy and sell cash by currency; futures and options commission |
| Cash-equity market values | S146–S151 | Date x account, long and short | Market value in GAV |
| Lending fee | S152 | Date x account, two columns | Stock loan fee accrual; CFD interest accrual |
| Futures positions | S153 | Date x account, four columns | Required margin (the other three columns are not read) |
| Futures and CFD P&L | S154–S159 | Date x account, realized and unrealized, by currency | Realized into cash; unrealized into GAV |
| FX trades | S161 | One row per transaction | FX position per account |
| FX rates | S145 | Date, six currencies | All conversions to JPY and USD |
| FX forward contracts | S60–S65 | Contract x valuation date | Hedge P&L for USD classes |
| Subscriptions and redemptions | S162–S201 | One row per order or per investor | Units, redemption cash, fee crystallisation |
| Manual entries | Typed columns in ledgers, feeder and class sheets | Date | Dividends, other costs, transfers, interest, option values, expenses, adjustments |
| External statements | S03, S05, S12, recon blocks | Pasted per run | Reconciliation only |

## Business notes mapped to the workbook

| Note from the brief | Where it is in the workbook |
|---|---|
| 1. Cash position, per currency | Ledger columns S, T (JPY), BG (USD), CB (HKD) and further currency blocks; rule in core document 2.3 |
| 2. Estimated lending | S152 into ledger columns Z, AA (stock loan) and AD, AE (CFD interest) |
| 3. Futures position and estimated margin | S153 column "Margin" into ledger AQ; excess/deficit AR; futures cash AO; future account value AP |
| 4. CFD FIFO versus prime broker; CFD and futures P&L in house | P&L arrives already computed in S154–S159 as pasted numbers. **No FIFO calculation exists in this workbook**; it is done upstream |
| 5. Cash trades | S160 summed by date, class, buy/sell and currency into ledger columns V, W, AZ, BA, BU, BV |
| 6. Item to be confirmed | Not identifiable from the extract |

## Findings to raise with the workbook owner

Structural risks that matter for the rebuild:

1. **Accounts are identified by column position.** The wide input sheets have no account key; each
   ledger reads "its" column by letter. Section A reconstructs the full mapping.
2. **Sheets are joined by row number.** Totals and roll-ups add the same row across sheets, so they
   rely on every sheet having the same date on the same row.
3. **`INDIRECT(ADDRESS(row, typed column number))`** is used throughout the controls and the P&L
   roll-up; inserting a column silently changes what is read.
4. **Manual values sit inside formula columns** (month-end `+<num>` add-ons, typed overrides of
   excess/deficit, corrections embedded in pasted input cells) with no reason recorded.
5. **Rates are hard-coded** in formulas: management fee, performance fee, hurdle day counts, an FX
   valuation cap.
6. **New business dates use `WORKDAY` without a holiday list.**
7. **Month and year rolls are manual**, done by editing absolute row references.

Possible errors, to confirm (cell references are in the linked sections):

| # | Where | Observation |
|---|---|---|
| 1 | S106 | Not included in the master fund total (S67 CT) or the P&L roll-up. Balances on it would be missing from NAV |
| 2 | S67 BW, BX, CC, CD; S68; S74 | Lookups match the date against the wrong column (G, W, AR, BM), so they are likely to return zero |
| 3 | S67 BQ and CL | The FX valuation adjustment reads four month-end cells that differ between the USD and HKD versions and include unrelated columns |
| 4 | S68, S74, S75 KRW block | Reads AUD or HKD source sheets |
| 5 | S68; S141–S143 | HKD and AUD rate formulas differ from the other sheets (missing division; division by a margin column) |
| 6 | S105 and S106; S97–S99; S117; S127 | Read the same input columns as another account, or add another account's margin |
| 7 | S02 K26; S04 E6; S04 rows 47–85 | Column numbers point at a different column from the label (cash reads "Fut Realized PL - USD"; VM account reads "CFD Realized PL - USD") |
| 8 | S02 row 19 | Four currency totals stop at row 52 while account rows run to 57 |
| 9 | S03 U90:U129 | Account name taken from 80 rows above |
| 10 | S58 VF, WY, XB164 | Missing minus sign versus sibling columns; one reference outside the target sheet's used range |
| 11 | S54, S55, S60, S61, S161, S07, S09–S11 | Cells currently returning errors |

## Open questions

1. What do `~3d189a` and `~8369ba` stand for, and what is the sixth NAV component in the brief?
2. Where are the futures/CFD P&L, market value, lending fee and margin figures produced before they
   are pasted in, and are they daily flows or balances?
3. What do the macros do?
4. Are the month-end `+<num>` add-ons and typed overrides true-ups to the prime broker or
   administrator, and should the rebuild keep them as a separate adjustments table?
5. How is a new account added (S106 is not wired into the totals)?
6. Which fee rates, hurdle rate and day-count convention apply per class?
7. Which controls must be reproduced, with what tolerances and sign-off?
8. Should the rebuild reproduce the workbook as it is, including items in the table above, or the
   intended logic?
9. The brief names the "ops confo" GCP project; earlier discussion named the trade recon data project.
   Which one is the target?
