# B. Reporting and cash reconciliation sheets

Sheets covered: S01 (change log), S02 `~b0573b_Reporting`, S03 `#_~8369ba_~8b42ac~f6f3b5`, S04 `#_MasterCashBalance`,
S05 `#_~cd7c04~bf6a40`, S66 `Master_Recon`, S203 `M# ~ec2f1e Cash Check`.

Source: the sanitised structural extract only. Masked tokens are kept verbatim. Where a column of another sheet
is named, the name is the row-1 block header and row-2 column header of that sheet, cross-checked against the
formula sitting in that column.

Common points for all sheets in this group:

- None of these sheets feeds the NAV. USED BY shows "none" for all of them except S03, whose valuation date
  cell `D4` is read by S04. They are reports and controls that sit on top of the calculation sheets.
- They locate "today's row" with `MATCH(date, <sheet>!B:B, 0)` and then read cells with
  `INDIRECT(ADDRESS(row, column number, 1, 1, "sheet name"))`. The column numbers are typed constants, so any
  inserted or deleted column in a target sheet silently changes what is read. Several such cases look stale
  (listed under each sheet).
- The same row number is reused across different sheets (for example a row found in S59 `~cd7c04` is used to
  read S67 `Master` and a series sheet). This only works because all daily sheets keep the same date on the
  same row (the extract shows the live formula rows as r1553 to r1629 on S59, S67, the account sheets and the
  series sheet S30).
- FX convention (S145 `USD-JPY`, header row 1): `B` = SPOT - USD, `D` = SPOT - HKD, `H` = SPOT - AUD,
  `J` = SPOT - SGD, `L` = SPOT - KRW. USD, SGD and KRW rates are used as "JPY per unit" directly; HKD and AUD
  are derived as USD rate divided by column `D` / `H` (so `D` and `H` are quoted per USD) (inferred from the
  formulas).

---

## S01 `~29ac6d ~491988` (change log)

A pure constants sheet (0 formulas, 1,770 constant cells): 294 numbered entries with columns `#`, Date, a masked
issue/request column, "Action `~7d1f83`", "Details" and a masked final column, describing changes made to other
sheets (the visible fragments mention Threshold, Weight, Redemption and series sheets). It has no links to or
from any other sheet and is documentation, not part of the calculation.

---

## S02 `~b0573b_Reporting`

### Purpose
Weekly reporting sheet (inferred from H5 "cell to be `~55847d` to `~b0573b` weekly files"): a list of numbered
risk/limit lines with their limits, a small asset-composition and cash-ratio calculation, a weekly history of
JPY NAV per unit, and a large helper block that totals CFD unrealised P&L per account and currency in JPY.

### Layout
- `F2` = report date (`='S16_PL_#'!E1`); `G2` = row number of that date in S59 `~cd7c04` column B.
- `O2:S2` = FX to JPY on the report date for USD, HKD, AUD, SGD, KRW (labels in `O1:S1`).
- Rows 4 to 34, columns A to F: the metric list. `A` = item number (typed), `B` = metric name, `C` = limit text
  (typed, masked numbers), `F` = current value.
- Rows 16 to 36, columns I to L: the working area for composition and cash.
- Rows 36 to 122, columns D to G: weekly NAV per unit history (`D` date, `E` JPY value, `G` helper row number;
  `F` is headed USD but holds no values in the extract).
- Rows 17 to 57, columns N to BB: the SUMIF block over S154 to S159.

### Metric lines (column B/C label, column F value)

| Row | Metric (B) | Limit text (C) | Value in F |
|---|---|---|---|
| 5 | NaV `~af33f7` | USD #,#,# | Formula: `='S18_Performance'!R2`. On S18, `R3 = SUM(R4:R118)` is AUM in JPY and `R2 = R3 / USD rate`, so this is fund AUM in USD. |
| 6-8 | Performance `~75e3a4` JPY `~9b34b0` | -#.#% Monthly / -#% Quarterly / -#% Annually | Typed text "`~7c8cbc` Report `~9c1a18`" (a pointer to another report, not a calculation). |
| 9-11 | Performance `~75e3a4` USD `~9b34b0` | same three horizons | Typed text, as above. |
| 12 | Gross Exposure | #% of NaV | Typed text, as above. |
| 13 | Net Exposure | +/-#% of Gross Exposure | Typed text. |
| 14 | Max position size long | #% of NaV | Typed text. |
| 15 | Max short `~2f47e3` name position (`~c3f32c` index `~11e25f`) | #.#% of NaV | Typed text. |
| 16-17 | `~8e6464` # Positions `~193bcc` and `~11e25f` cap | #% of NaV for Long / for Short | Typed text. |
| 18-20 | Assets `~49905b` | three "`~f36119` ...: #%" lines | Formula `=J18`, `=J19`, `=J20` (see below). |
| 21-22 | `~53481e ~b71dfe` JPY / USD `~9b34b0` | typed number in C21, C22 | Typed text in F. |
| 23-24 | Max `~b6b8d4`-cap Long / Gross Exposure | #% of Gross Exposure | Typed text. |
| 25-26 | Min `~2f35ab` (% of Gross book) | two GMV-based conditions | Typed text. |
| 27 | Min `~5ced5a` Cash | #% of NaV | Formula `=SUM(F28:F29)`. |
| 28 | - admin cash | | Formula `=K31/L16`. |
| 29 | - PB Margin Excess | | Formula `=K36/L16`. |
| 30 | Key `~7e1e78 ~75c862` | free text condition | "-" (typed). |
| 31 | Max `~2f47e3` `~b6b8d4`-cap position | #% of NaV | Typed text. |
| 33 | NAV estimated JPY `~9b34b0` Share Class | | Formula: NAV per unit from a series sheet (below). |
| 34 | NAV estimated USD `~9b34b0` Share Class | | No formula in the extract. |

So only rows 5, 18-20, 27-29 and 33 are calculated here; all other lines carry a typed reference to another
report. This sheet does not itself test any value against its limit.

### Calculations

AUM denominator:

```
L16 = +'S18_Performance'!R3          (fund AUM in JPY)
```

Asset composition (rows 18 to 22, labels in I/K):

```
L19 = SUM(O19,Q19,S19,V19,X19,Z19,AC19,AE19,AG19,AJ19,AL19,AN19,AQ19,AS19,AU19,AX19,AZ19,BB19)
L20 = +INDIRECT(ADDRESS(G$2,9,1,1,"~cd7c04"))
J19 = ROUND(+SUM(L19:L20)/L16,4)
J18 = ROUND(1-SUM(J19:J21),4)
J22 = SUM(J18:J21)
```

- `L19` "CFD" = total CFD unrealised P&L in JPY, all accounts and currencies (from the block below).
- `L20` "FX Forward Cash" = S59 `~cd7c04` column 9 = `I`, header "FX Forward PL" (on S59 this is the sum of the
  two `Fx Forward ~6b7940 A` sheets, S63 and S64, for the date).
- `J19` = (CFD unrealised P&L + FX forward P&L) / AUM. `J20` is a typed number. `J21` ("Assets & Liabilities")
  has no value in the extract. `J18` is the balancing figure, 1 minus the others.

Cash ratio (rows 26 to 36):

```
K26 = +INDIRECT(ADDRESS(G$2,60,1,1,"Master"))      label J26 "Master Fund (JPY)", under I26 "~8369ba Cash"
K27 = +INDIRECT(ADDRESS(G$2,18,1,1,"~cd7c04"))     label "~cd7c04 Fund (JPY)"
K28 = +INDIRECT(ADDRESS(G$2,9,1,1,"~cd7c04"))      label "FX Forward PL (JPY)"
K29 = +INDIRECT(ADDRESS(G$2,24,1,1,"~cd7c04"))     label "~cd7c04 Fund (USD)"
K30 = +INDIRECT(ADDRESS(G$2,11,1,1,"~cd7c04"))     label "Margin Account (JPY)"
K31 = SUM(K26:K30)
K36 = SUM(K33:K35)
F28 = K31/L16
F29 = K36/L16
F27 = SUM(F28:F29)
```

- S59 column 18 = `R`: header block "JPY", sub-header "Cash`~e2e1c1`"; a running JPY cash balance
  (`R = R(prev) + M + N + P + Q`).
- S59 column 9 = `I`: "FX Forward PL".
- S59 column 24 = `X`: header "Cash`~e2e1c1`(JPY)" in the "USD" block; formula `ROUND(W*V,0)` = USD cash
  balance (`V`, "Cash`~e2e1c1`") times `W` ("Rate"), i.e. the USD cash expressed in JPY.
- S59 column 11 = `K`: "Margin"; running total `K = J + K(prev)`.
- S67 `Master` column 60 = `BH`, header "Fut Realized PL - USD"
  (`SUMIFS('S155_Fut_CFD_PL_USD'!$B:$B, ... date)`). That is a daily USD futures P&L figure and does not match
  the label "Master Fund (JPY)" under "`~8369ba` Cash". Master does have cash columns that would fit the label
  (`T` "Cash Balance *", and `CP` "Cash Balance" in the block "`~8369ba` - JPY"), so the number 60 looks stale,
  probably left behind when the USD/HKD blocks were inserted (inferred; see open questions).
- `K33:K35` = "Margin Excess" for `~ec2f1e`, `~dbeeb5`, `~914e60`: three typed numbers, source noted in L as
  "`~5a1fd0`PB report`~235aa3`". Manual input every reporting date.

NAV per unit (row 33 and weekly history rows 37 to 122):

```
G2..G122 = +MATCH(F2,'S59_~cd7c04'!B:B,0)        (row of the date; G37.. uses D37..)
F33      = +INDIRECT(ADDRESS($G2,5,1,1,"~3be862-~dedcb0 #"))
E37..E122 = +INDIRECT(ADDRESS($G37,5,1,1,"~3be862-~dedcb0 #"))
D38..    = D37+7      (with a few one-off variants: =D70+7-1, =D71+8, =D73+6, and 17 typed dates)
```

Column 5 = `E` of the series sheet `~3be862-~dedcb0 #`, header "NAV per unit (`~e204bf` perf fee)". Three sheets
share that masked name (S30, S31, S32; the series digit is masked), so the extract cannot say which one.
The row number comes from S59 but is applied to the series sheet (row alignment assumption).

The SUMIF block (N17 to BB57): CFD unrealised P&L per account, in JPY

Six groups of columns, one per currency sheet, each with three sub-groups for the three account families:

| Currency sheet | Label col | `~ec2f1e` accounts | `~dbeeb5` accounts | `~914e60` accounts | FX applied |
|---|---|---|---|---|---|
| S154 `Fut_CFD_PL_JPY` | N | O20:O57 | Q20:Q46 | S20:S41 | none |
| S155 `Fut_CFD_PL_USD` | U | V20:V57 | X20:X46 | Z20:Z41 | `$O$2` |
| S156 `Fut_CFD_PL_HKD` | AB | AC20:AC57 | AE20:AE46 | AG20:AG41 | `$P$2` |
| S157 `Fut_CFD_PL_AUD` | AI | AJ20:AJ57 | AL20:AL46 | AN20:AN41 | `$Q$2` |
| S158 `Fut_CFD_PL_SGD` | AP | AQ20:AQ57 | AS20:AS46 | AU20:AU41 | `$R$2` |
| S159 `Fut_CFD_PL_KRW` | AW | AX20:AX57 | AZ20:AZ46 | BB20:BB41 | `$S$2` |

Each cell is one account (labels "Master #", "`~dbeeb5` #", "`~914e60` #" in the column to its left):

```
O20 = SUMIF('S154_Fut_CFD_PL_JPY'!A:A,$F$2,'S154_Fut_CFD_PL_JPY'!CE:CE)          ... last FE:FE (38 accounts)
Q20 = SUMIF('S154_Fut_CFD_PL_JPY'!A:A,$F$2,'S154_Fut_CFD_PL_JPY'!II:II)          ... last KO:KO (27 accounts)
S20 = SUMIF('S154_Fut_CFD_PL_JPY'!A:A,$F$2,'S154_Fut_CFD_PL_JPY'!OM:OM)          ... last QK:QK (22 accounts)
V20 = $O$2*SUMIF('S155_Fut_CFD_PL_USD'!A:A,$F$2,'S155_Fut_CFD_PL_USD'!CE:CE)     (same pattern, times FX)
O2  = INDEX('S145_USD-JPY'!B:B,MATCH($F$2,'S145_USD-JPY'!A:A,0))
P2  = $O$2/INDEX('S145_USD-JPY'!D:D,MATCH($F$2,'S145_USD-JPY'!A:A,0))
Q2  = $O$2/INDEX('S145_USD-JPY'!H:H,MATCH($F$2,'S145_USD-JPY'!A:A,0))
R2  = INDEX('S145_USD-JPY'!J:J,MATCH($F$2,'S145_USD-JPY'!A:A,0))
S2  = INDEX('S145_USD-JPY'!L:L,MATCH($F$2,'S145_USD-JPY'!A:A,0))
```

Meaning: on the Fut_CFD_PL sheets, column A is the date and every account has a pair of columns
"Realized PL" / "Unrealized PL" (header row 3). The picked columns (`CE`, `II`, `OM` and every second column
after) are the "Unrealized PL" column of the CFD section for each account: the same columns are read by the
account sheets as their CFD unrealised P&L (S67 `Master` reads `CE`, S107 `~dbeeb5#` reads `II`,
S130 `~914e60#` reads `OM`). Every formula in the block is a separate hand-pointed formula
(counted as "38 distinct" etc.), so the mapping account-to-column is positional, not keyed.

Totals in row 19:

```
O19 = +SUM(O20:O57)     V19 = +SUM(V20:V57)
AC19 = +SUM(AC20:AC52)  AJ19, AQ19, AX19 likewise stop at row 52
Q19 = +SUM(Q20:Q52)     S19 = +SUM(S20:S52)   (and equivalents for other currencies)
```

Fragile point: for HKD, AUD, SGD and KRW the `~ec2f1e` total stops at row 52 while the account formulas run to
row 57, so the last five accounts are left out of `L19` for those four currencies. JPY and USD totals include
them.

### Inputs
- Typed: item numbers, limit texts, "see report" texts, `J20`, `C21:C22`, `K33:K35` (PB margin excess),
  17 of the weekly dates.
- Read: S16 `PL_#` (`E1`, date), S18 `Performance` (`R2`, `R3`), S59 `~cd7c04` (date column B; columns 9, 11,
  18, 24), S67 `Master` (column 60), series sheet `~3be862-~dedcb0 #` (column 5), S145 (FX),
  S154 to S159 (CFD unrealised P&L).

### Outputs
Nothing in the workbook reads this sheet. Per the note in H5, cells are copied by hand into the weekly files.
S30 carries a header note "`~b0573b_Reporting!A#`" in `E1`, a text label only.

### Open questions
1. `K26` reads Master column 60 (`BH` "Fut Realized PL - USD"). Which Master column is intended for
   "Master Fund (JPY)" cash: `CP` (column 94, "Cash Balance" under "`~8369ba` - JPY") or `T` (column 20)?
   Until fixed, the "admin cash" ratio in `F28` is wrong.
2. Row-19 totals for HKD/AUD/SGD/KRW exclude account rows 53 to 57. Intended?
3. Which of S30/S31/S32 is the series used for the JPY NAV per unit, and where should the USD value in row 34
   and column F of the weekly table come from?
4. Rows 6 to 17, 21 to 26 and 31 only say "`~7c8cbc` Report `~9c1a18`". Is that report produced outside this
   workbook (for example by a risk system)?
5. What is the typed value `J20`, and what is `J21` meant to hold?
6. Is `S18!R3` (sum of series NAVs) the right denominator for the cash and composition ratios?

---

## S03 `#_~8369ba_~8b42ac~f6f3b5`

### Purpose
Portfolio valuation check: compares a pasted external portfolio valuation report (`~8369ba`, the party the
workbook reconciles against; inferred to be the administrator) with the workbook's own position values, per
account, for equity, futures, CFD and options. Title in B2: "`~8369ba` Portfolio Valuation Check".

### Layout
- `D4` = valuation date (typed). `F4` = row of that date in S67 `Master` column B. `G4:K4` = FX for USD, HKD,
  AUD, SGD, KRW on that date.
- One row per account, 120 rows in three sections of 40: rows 10 to 49 `~ec2f1e` (labels "Master#"),
  rows 50 to 89 `~dbeeb5`, rows 90 to 129 `~914e60`.
- Left block `C:H` (pasted, the defined name `_~c738ebDatabase` = `$A$7:$H$124` covers it): `C` account,
  `D` Equity MarketValueBook, `E` Futures Quantity, `F` Futures UnrealisedPriceGainLoss,
  `G` CFD UnrealisedPriceGainLoss, `H` OPTION Value.
- Right block `R:V` ("NAV value"): `R` workbook sheet name of the account, `S` equity market value,
  `T` futures unrealised P&L, `U` CFD unrealised P&L, `V` option value, all from the workbook.
- Middle block `K:O` (the check): `K` account, `L:O` = pasted minus workbook for the four asset types.

### Inputs
- Pasted: `C10:H129` (120 rows x 6), `D4`.
- Read: S146 to S151 `Cash_~a377c3_<CCY>` (equity market value by account, long and short),
  S154 to S159 `Fut_CFD_PL_<CCY>` (unrealised P&L), the individual account sheets by name through INDIRECT,
  S145 (FX), S67 (date row).

### Calculations

Differences (all 120 rows):

```
L10 = IF(S10="No ~fd56bb","",D10-S10)     equity
M10 = IF(T10="No ~fd56bb","",F10-T10)     futures unrealised
N10 = IF(U10="No ~fd56bb","",G10-U10)     CFD unrealised
O10 = IF(V10="No ~fd56bb","",H10-V10)     options
```

Workbook equity value, `~ec2f1e` accounts (rows 10 to 49): for each of the six currency sheets, take the row of
the valuation date, add every column whose header row 1 equals `$Q$10` (`~aaf816`) and whose header row 2 equals
the account name in upper case (this picks up both the LONG and SHORT columns), and convert to JPY. The formula
is cut off in the extract after the third currency; DEPENDENCIES confirms all six sheets (S146 to S151) are
read 40 times each.

```
S10 = IFERROR(SUMPRODUCT(('S146_Cash_~a377c3_JPY'!$B$1:$HU$1=$Q$10)*('S146_Cash_~a377c3_JPY'!$B$2:$HU$2=UPPER($C10))
        *INDEX('S146_Cash_~a377c3_JPY'!$B$1:$HU$39,MATCH($D$4,'S146_Cash_~a377c3_JPY'!$A:$A,0),0)),0)
    + IFERROR(SUMPRODUCT( ...same on 'S148_Cash_~a377c3_USD'... ),0)*$G$4
    + IFERROR(SUMPRODUCT( ...same on 'S147_Cash_~a377c3_HKD'... ),0)* ...<truncated>
```

Workbook futures and CFD unrealised P&L, `~ec2f1e` accounts: look up the date row and the column whose three
stacked headers equal family + type + account + "Unrealized PL" (`T8` = "Fut", `U8` = "CFD"), on each currency
sheet, converted to JPY. No IFERROR, so a missing account/column gives an error.

```
T10 = INDEX('S154_Fut_CFD_PL_JPY'!$A$1:$RM$39, MATCH($D$4,'S154_Fut_CFD_PL_JPY'!$A:$A,0),
            MATCH($B$10&T$8&UPPER($C10)&"Unrealized PL",
                  'S154_Fut_CFD_PL_JPY'!$A$1:$RM$1&'S154_Fut_CFD_PL_JPY'!$A$2:$RM$2&'S154_Fut_CFD_PL_JPY'!$A$3:$RM$3,0))
    + INDEX('S155_Fut_CFD_PL_USD'! ... )*$G$4 + INDEX('S156_Fut_CFD_PL_HKD'! ... ) ...<truncated>
U10 = same with U$8 ("CFD")
```

`~dbeeb5` and `~914e60` accounts (rows 50 to 129) read the account's own sheet at row `F4`:

```
S50 = IFERROR(INDIRECT(ADDRESS(F$4,24,1,1,$R50))+INDIRECT(ADDRESS(F$4,25,1,1,$R50)),"No ~fd56bb")
T50 = IFERROR(INDIRECT(ADDRESS(F$4,39,1,1,$R50)),"No ~fd56bb")
U50 = IFERROR(INDIRECT(ADDRESS($F$4,29,1,1,$R50)),"No ~fd56bb")        (rows 50 to 89 only)
U90 = INDEX('S154_Fut_CFD_PL_JPY'! ... MATCH($B$90&U$8&UPPER($C10)&"Unrealized PL", ...)) + ...   (rows 90 to 129)
V10 = IFERROR(INDEX(INDIRECT("'"&$R10&"'!$A:$~5b3f7a"),$F$4,MATCH("Option Value*",INDIRECT("'"&$R10&"'!$#:$#"),0)),"No ~fd56bb")
```

On the `~dbeeb5#` / `~914e60#` account sheets (S107, S130, row-2 headers): column 24 = `X`
"Long Market Value *" and 25 = `Y` "Short Market Value *" (block "Cash Equity"); column 39 = `AM`
"Unrealized PL *" (block "Future"); column 29 = `AC` "`~f06767` PL *" (block "CFD", the CFD unrealised P&L read
from `Fut_CFD_PL_JPY`). `V` searches a header row of the account sheet for a label starting "Option Value";
the visible row-2 headers on these sheets read "OPTION Value *" (`AQ`) and "Net Option Value *" (`AS`), and the
searched row number is masked, so which column is picked cannot be confirmed from the extract. These account
sheets hold JPY-labelled columns only (no per-currency blocks), unlike the M# sheets.

Points to note:
- The date row `F4` is found on S67 `Master` but applied to every account sheet.
- `R10:R49` are typed sheet names ("Master", "M#"); `R50:R129` are formulas `=$C50`, so for the second and
  third family the pasted account label must equal the sheet name exactly. Otherwise the result is the text
  "No `~fd56bb`" and the difference is blank, which hides the break.
- `U90:U129` (CFD for `~914e60`) is shown in the extract as using `$B$90` with `UPPER($C10)`: the account-name
  reference points 80 rows up, to the `~ec2f1e` section, not to the row's own account. This looks like a
  copy error unless the two sections list accounts in a deliberately parallel order.
- Ad hoc cells: `N1` (typed number), `N2 = N45/N1`, `X46 = N46/H4`, a typed number in `U134`, and free-text
  notes in columns X/Y about "Futures FIFO" differences against the `~dbeeb5` statement. These are working
  notes, not part of the check.

### Outputs
`D4` (valuation date) is read by S04 `E2`. Nothing else.

### Open questions
1. Is `~8369ba` the fund administrator, and is the paste a daily or month-end report?
2. `U90:U129` account reference (`$C10` instead of the row's own account): intended?
3. Why do `~ec2f1e` accounts use the raw PMS extract sheets while the other two families use the account
   sheets? Should the rebuild use one method?
4. What tolerance applies to columns L to O? None is coded here.
5. Futures: the pasted quantity (`E`) is not compared with anything. Is a position (quantity) check wanted?

---

## S04 `#_MasterCashBalance`

### Purpose
Cash reconciliation per account against pasted `~8369ba` balances: (a) cash balance, (b) futures account balance,
(c) payables/receivables. The workbook holds trade-date cash; this sheet rebuilds a settlement-basis figure by
backing out unsettled trades and unsettled CFD P&L, then compares it with the pasted balance.

### Layout
- Control cells: `E2` = valuation date (`='S03...'!D4`); `G1` = row of that date in S67 `Master`;
  `G2`, `H2` = `G1-1` (previous business day row, headed "BUY(T-#)"/"SELL(T-#)"); `I2`, `J2` = `G1`
  (valuation day row); `B2 = SUM(B5:B135)`.
- Column `A` = account label as pasted, `B` = pasted balance ("`~8369ba` Cash Balance End" for cash rows,
  the pasted futures balance for futures rows, "Payable" in the last block), `C` = second pasted figure
  ("USD FUT" in the futures block, "Receivable" in the last block), `D` = workbook sheet name ("Master", "M#")
  or, for the other two families, the account number that is appended to the prefix held in `A87` / `A164`
  to form the sheet name.

| Rows | Block | Accounts |
|---|---|---|
| 6-44 | Cash balance | `~ec2f1e` family (Master and M# sheets), 39 rows |
| 47-85 | Futures balance (header row 46) | same family; sheet name taken from column `G` |
| 88-124 | Cash balance (header row 87) | second family, 37 rows, sheet = `A87 & D` |
| 126-162 | Futures balance (header row 125) | second family |
| 165-201 | Cash balance (header row 164) | third family, 37 rows, sheet = `A164 & D` |
| 203-239 | Futures balance (header row 202) | third family (S130 onwards are `~914e60#` sheets) |
| 244-282, 284-320, 322-358 | Payable/receivable check (header rows 242-243) | the three families again |

### Inputs
- Pasted: columns `A`, `B`, `C` (about 340 balances in `B`, 114 in `C`), account numbers in `D`.
- Read: every account sheet by name through INDIRECT (1,198 INDIRECT cells), S67 (date row),
  S03 (date), and a few direct links to S71, S130, S131, S133, S135, S139.

### Calculations

Cash blocks (shown for rows 6 to 44; rows 88+ and 165+ are the same with the sheet name built as
`$A$87&$D88` / `$A$164&$D165`):

```
G6 = IFERROR(+INDIRECT(ADDRESS(G$2,22,1,1,$D6)),0)      BUY (T-1)
H6 = IFERROR(+INDIRECT(ADDRESS(H$2,23,1,1,$D6)),0)      SELL (T-1)
I6 = IFERROR(+INDIRECT(ADDRESS(I$2,22,1,1,$D6)),0)      BUY (T)
J6 = IFERROR(+INDIRECT(ADDRESS(J$2,23,1,1,$D6)),0)      SELL (T)
K6 = +G6+I6                                             BUY Total
L6 = +H6+J6                                             SELL Total
M6 = IFERROR(+VLOOKUP($E$2,INDIRECT($D6&"!"&"$B:$T"),19,FALSE),0)     CASH
N6 = IFERROR(+IF(INDIRECT(ADDRESS($G$2,28,1,1,$D6))>0,INDIRECT(ADDRESS($G$2,28,1,1,$D6)),0)
            +IF(INDIRECT(ADDRESS($I$2,28,1,1,$D6))>0,INDIRECT(ADDRESS($I$2,28,1,1,$D6)),0),0)     CFD Profit
O6 = same with <0                                                                              CFD Loss
Q6 = E6+K6-L6+M6-N6-P6-O6                               TOTAL
R6 = Q6-B6                                              DIFF
```

Target columns on the account sheets (row-2 headers; the same positions on S67 `Master`, the M# sheets and the
`~dbeeb5#` / `~914e60#` sheets):
- column 22 = `V`: "Buy - JPY" ("Buy *" on the other two families): equity purchases of the day from S160
  `TradeFile_ALL` (the cash column `T` subtracts it).
- column 23 = `W`: "Sell - JPY" ("Sell *"): equity sales of the day (the cash column adds it).
- column 19 of `B:T` = `T`: "Cash Balance *", the running trade-date cash balance,
  `T = ROUNDDOWN(T(prev) + S - V + W, 2)`.
- column 28 = `AB`: "CFD Realized PL - JPY" ("Realized PL *"): CFD realised P&L of the day.

Only the JPY columns are read. On the M# sheets the USD, HKD, SGD, AUD and KRW blocks (from `AV` onwards:
Buy/Sell, "Cash - <CCY>", CFD realised P&L per currency) are not part of this reconciliation.

Plain meaning of `Q`: workbook trade-date cash, plus the last two days' purchases (not yet paid), minus the
last two days' sales (not yet received), minus the last two days' CFD realised P&L (not yet settled), should
equal the pasted settled cash balance. The two-day window is hard-wired (row `G1-1` and row `G1`), which
assumes a T+2 cycle and takes no account of holidays or of other currencies' cycles (inferred).
`P` ("`~5ffb99 ~b9fdd9`") is in the formula but has no formula or typed numbers in the cash rows.

`E6` only ("VM acct balance"):

```
E6 = +INDIRECT(ADDRESS($I$2,56,1,1,$D6))        ($D6 = "Master")
```

Column 56 of S67 `Master` = `BD`, header "CFD Realized PL - USD"
(`SUMIFS('S155_Fut_CFD_PL_USD'!$CD:$CD,...)`), not a variation margin balance. Master's "VM acct" column is
`AV` (column 48, block "PB Variation Margin"). This looks like a stale column number, and it feeds straight
into `Q6` and the DIFF for the Master row.

Futures blocks:

```
I47  = IFERROR(+INDIRECT(ADDRESS(I$2,37,1,1,$G47)),0)                     Realized PL
J47  = IFERROR(+INDIRECT(ADDRESS(J$2,41,1,1,$G47)),0)                     Future Commission
Q47  = IFERROR(+VLOOKUP($E$2,INDIRECT($G47&"!"&"$B:$~f8b944"),52,FALSE),0) Future Balance (JPY)
I126 = IFERROR(+INDIRECT(ADDRESS(I$2,37,1,1,$A$87&$D88)),0)   J126: column 41   Q126: VLOOKUP column 52
Q203 = +VLOOKUP($E$2,'S130_~914e60#'!B:BA,52,FALSE)           (some rows are direct links: S130, S131, S133, S135, S139)
R47  = Q47-B47                                                             DIFF
O51  = +VLOOKUP($E$2,'S71_M#'!B:AU,46,FALSE)      P51 = O51-C51            USD FUT BAL and its DIFF (one account only)
```

On the `~dbeeb5#` / `~914e60#` layout (S107, S130): column 37 = `AK` "Realized PL *" (block "Future"),
column 41 = `AO` "Commission *", and column 52 counted from `B` = `BA` "Future Balance". These match the
row-46/125/202 headers (Realized PL, Future Commission, Future Balance).

On the M# layout (S68 to S106) and on S67 the same numbers land on different columns: 37 = `AK`
"Fut Realized PL - JPY" (correct), but 41 = `AO` "Fut Cash - JPY" (commission is `AM`, column 39), and `BA`
is "CFD Realized PL - USD" on the M# sheets ("Sell - USD" on S67); the futures account value there is `AP`
"Future Acct Value - JPY". The sheet names in `G47:G85` are masked text, so the extract cannot confirm which
sheets rows 47 to 85 point at, but the block sits in the `~ec2f1e` section; if they are M# sheets, columns 41
and 52 read the wrong fields for that block. Likewise `O51` reads S71 `M#` column `AU`, which is
"Net Option Value - JPY", under the heading "USD FUT BAL".

Combined view (rows 6 to 44):

```
U6 = +Q6+Q47+Q126     (rows 6-7)        U8 = +Q8+Q49   (rows 8-44)       "Cash All" = cash + futures balance
W6 = +C244   X6 = +B244                  pasted receivable / payable
Z6 = +W6-L6-N6                           receivable less unsettled sales less CFD profit
AA6 = +X6+K6-J47-O6-I47                  payable plus unsettled buys less futures commission, CFD loss, futures realised
AB6 = +AA6+Z6
```

`U6:U7` add a row from the second family's futures block (`Q126`, `Q127`) while rows 8 to 44 do not, and
`U8 = Q8+Q49` pairs cash row 8 with futures row 49 (offset 41, whereas rows 6-7 use offset 41 as well:
6 with 47). The `Q126` term for the first two rows is unexplained.

Payable/receivable block (rows 244 to 358; headers: B Payable, C Receivable, then pairs for the trade,
`~b9fdd9`, Future and Option categories, N Difference, P Net):

```
E244 = -K6        F244 = +L6        unsettled buys (payable) / sells (receivable)
G244 = +O6        H244 = +N6        CFD loss / CFD profit
I244 = +P6        J244 = +J47       K244 = +I47      futures commission / futures realised
N244 = +B244-E244-G244-J244-I244+L244               payable not explained by the above
O244 = +C244-F244-H244-K244-M244                    receivable not explained by the above
P244 = +O244+N244                                   Net
G322 = IFERROR(+IF(INDIRECT(ADDRESS($G$2,28,1,1,A322))<0, ...) ...,0)   (third family reads the account sheet directly, sheet name = column A)
```

The block title is "Dividend `~bf53ed`": the residual after removing unsettled trades, CFD and futures items
is expected to be dividends payable/receivable (inferred). Option columns `L`, `M` have no formulas.

### Outputs
None (USED BY: none). The DIFF columns (`R`, `P51`, `N:P` of the last block, `Z:AB`) are read by eye. There is
no tolerance test or overall pass/fail cell.

### Open questions
1. `E6`: which Master column should "VM acct balance" read (column 56 now points at a USD CFD P&L column)?
2. Rows 47 to 85: which sheets are named in column `G`? If M# sheets, column 41 is "Fut Cash - JPY" (not
   commission) and column 52 is "CFD Realized PL - USD" (not a futures balance). And `O51` reads
   "Net Option Value - JPY" as "USD FUT BAL": intended?
3. Is the fixed two-day window (T-1 and T) for unsettled trades and CFD P&L correct for all markets
   (HKD, USD, AUD, SGD, KRW accounts) and around holidays?
4. Only JPY columns of the account sheets are read (columns 19, 22, 23, 28). The M# sheets also carry
   "Cash - USD/HKD/SGD/AUD/KRW". Are those reconciled anywhere? (S06 to S12 `Cash_~bf6a40_<CCY>` /
   `Cash Balance` may do this; not in this group.)
5. What is column `P` (`~5ffb99 ~b9fdd9`) meant to hold in the cash blocks?
6. Why do `U6:U7` add `Q126`/`Q127`?
7. Is the last block a dividend check, and should its residual agree to the account sheets' dividend columns
   `I` "Cum.Receivable" / `M` "Cum.Payable" (block "Dividend")? No formula makes that comparison.

---

## S05 `#_~cd7c04~bf6a40`

### Purpose
Share class / series check for the `~cd7c04` fund level (inferred: the feeder): for each series sheet it
compares the workbook's figures on the valuation date with the corresponding figures in a report pasted lower
on the same sheet, metric by metric. Notes in `B1:B3` describe the steps (valuation date, pasting, a difference
tolerance); the text is masked.

### Layout
- `C6` = valuation date (typed); `D6` = row of that date in S67 `Master` column B.
- `C7` = start row of the pasted block on this sheet (typed).
- Row 9 ("Column no. of NAV >>"): for each metric, the column number on the series sheets (typed).
- Row 10 ("Row no. of `~a3d65d` >>"): for each metric, the row offset inside the pasted block (typed).
- Row 11 = metric names, every second column from `D`: Performance (%), Threshold, NAV per unit, NAV,
  Performance fee, GAV per unit, GAV $ `~082046` perf fee, GAV `~082046` perf fee, `~8fd514` cost (`~3d189a`),
  NAV $ `~082046` `~3d189a`, NAV `~082046` `~3d189a`, `~9fe70e` fee, Management fee, Gross NAV (column `AD`).
  The column to the right of each metric is headed "diff".
- Rows 14 to 74: 30 pairs of rows, one pair per series. `B` = series sheet name (on the first row of the pair),
  `C` (second row) = column number of that series inside the pasted block.
- Rows 77 to 167: the pasted report. Row 80 = currency per column (JPY/USD), row 81 = class names
  (`~296398` Fund ... Class JPY/USD ...), rows 85 to 87 = series labels; `A78:A167 = A77+1` is a row counter.

### Inputs
- Typed/pasted: `C6`, `C7`, rows 9 and 10, column `B` names, column `C` numbers, the pasted block (rows 77+),
  and numbers in `AG`, `AI`.
- Read: 30 series sheets by name through INDIRECT (840 INDIRECT cells); S67 for the date row.

### Calculations

```
D6  = +MATCH(C6,'S67_Master'!B:B,0)
D14 = +INDIRECT(ADDRESS($D$6,D$9,1,1,$B14))            workbook value: series sheet B14, date row, column from row 9
D15 = +INDIRECT(ADDRESS($C$7+D$10-1,$C15,1,1))         pasted value: this sheet, row C7 + offset - 1, column C15
D60 = +INDIRECT(ADDRESS($C$7+D$10-1,$C60+1,1,1))       variant: one column to the right (rows 60 to 74, most metrics)
E15 = D14-D15                                          diff (same pattern in G, I, K, ... AE)
AH15 = -AG15
```

The `+1` variant is used for the later pairs (rows 60+) on the metrics Performance, NAV per unit, NAV,
Performance fee, GAV per unit, GAV $ and NAV $; for USD classes the pasted report has two columns per series
(row 80 shows "USD" then "JPY"), so the offset selects the second one (inferred). Metrics in `R`, `T`, `X`,
`Z`, `AB`, `AD` never use the offset.

Fragile points:
- Error results: the extract flags 1 error in `F`/`G` and 2 errors in each of `R` to `AE`, plus two typed
  error values in `AG60:AG62` / `AH60:AH62`. At least one series pair currently fails to resolve.
- The date row is found on S67 but used on the series sheets.
- Everything is positional: column numbers in row 9, row offsets in row 10, column numbers in `C`.
  A layout change in a series sheet or in the pasted report breaks the check without warning.
- The tolerance mentioned in `B3` is not applied by any formula; the diff columns are reviewed by eye.
- `E13`, `G13`, `I13` ... and row 77 hold typed numbers (not explained by the extract).

### Outputs
None (USED BY: none).

### Open questions
1. What is the pasted report (administrator NAV pack per series?) and how often is it pasted?
2. Which series pairs give the error results, and are those series closed?
3. What tolerance applies per metric (B3)?
4. What are the typed columns `AG`, `AI` and the `AH = -AG` column used for?

---

## S66 `Master_Recon`

### Purpose
One-page summary that collects the reconciliation "Diff" cell from the bottom of every account sheet and gives
a hyperlink to it.

### Layout and calculations
- `B5:B81` = 77 sheet names (typed): "Master", "M#", and so on.
- `C4` = a column letter (typed, "C"); `C3` turns it into a column number; `C1` finds the "Diff" row.

```
C1 = MATCH("Diff",'S67_Master'!$B:$B,0)
C3 = COLUMN(INDIRECT(C4&"#"))
C5..C81 = INDIRECT(ADDRESS($C$1,C$3,1,,$B5))
A5..A81 = HYPERLINK("#'"&$B5&"'!"&ADDRESS($C$1,C$3),"~5faea5 ~dbea0a")
```

Each account sheet (S67 and the M#, `~dbeeb5#`, `~914e60#` sheets; one row per business date, all on the same
rows) ends with a month-end block
"*** `~8369ba` Reconciliation ***" (rows 1632 to 1638): a row number to compare (r1633), pasted "Assets" and
"Liabilities" (r1634, r1635), their sum or pasted balance (r1636), and "Diff" (r1637) =
pasted figure minus the workbook figure in the same column at the chosen row, for example on S68:

```
C1636 = SUM(C1634:C1635)
C1637 = C1636-INDIRECT(ADDRESS($C1633,COLUMN()))
```

Row 1638 of those sheets is labelled "`~2a6c97` to Master_Recon". With `C4` = "C", S66 shows the NAV-column
difference per account (column `C` of the account sheets is headed "NAV"). The same block also computes diffs
for dividends receivable/payable, cash, accrued stock loan fee, accrued CFD interest and others; S66 shows only
the one column selected in `C4`. On S67 the NAV diff also adds `D1636` = Master column 94 (`CP` "Cash Balance",
block "`~8369ba` - JPY") + column 96 (`CR` "Cash Balance", block "- USD") x column 100 (`CV` "FX Rate") before
comparing, and `C1639 = C1637/<hard-coded constant>` is labelled "SGD balance".

### Inputs / outputs
Reads the Diff row of 77 sheets through INDIRECT and S67 for the row position. Nothing reads S66.

### Open questions
1. The "Diff" row is located on S67 and assumed to be the same row on all 77 sheets. Confirm all sheets keep
   the recon block on the same rows.
2. Should the summary show all reconciled columns, not only the one typed in `C4`?
3. Is there a tolerance for the Diff, and who signs it off?

---

## S203 `M# ~ec2f1e Cash Check`

### Purpose
A one-off investigation note (dated October, last sheet in the workbook) for one `~ec2f1e` account sheet
(S77 `M#`): it explains a NAV break by comparing an external trade-date cash figure (`~706d03 ~7a89d1`, JPY)
with the workbook, and traces the difference to CFD realised P&L booked to cash.

### Layout
Columns: `A` item, `B` date, `C` external figure (JPY, typed), `D` workbook figure (JPY), `E` difference.
Rows 4 to 7: opening cash, net change, ending cash, and a roll-forward check. Rows 9 to 15: CFD realised P&L
per external cash ledger versus workbook. Rows 17 to 25: detail of the ledger entries by CFD counterpart line
(typed ledger row numbers in `B`, typed amounts in `C` and `D`), with totals and checks.

### Calculations

```
D4 = 'S77_M#'!T1571                    workbook opening trade-date cash (column T = "Cash Balance *")
D5 = 'S77_M#'!T1572-'S77_M#'!T1571     net change
D6 = 'S77_M#'!T1572                    ending cash
D10 = 'S77_M#'!AB1570                  workbook CFD realised P&L (column AB = "CFD Realized PL - JPY")
E4..E23 = D-C                          difference per line
E7 = C4+C5-C6                          external roll-forward check
E12 = D10-C11                          workbook CFD P&L vs ledger
E15 = E4-E12                           opening cash difference less CFD P&L difference
E21 = D21-(C21+C22)                    one line compared with two ledger lines combined
C23 = SUM(C18:C22)   D23 = SUM(D18:D22)
E24 = D23-C11        E25 = D10-D23
```

All references are to fixed rows (1570 to 1572) of S77, so the sheet is frozen to one date. Nothing reads it.

### Open questions
1. Is this a kept record of a resolved break, or a check that should become routine for every account?
2. The labels suggest the workbook books CFD realised P&L to cash on a different day from the external ledger
   (row 1570 P&L against rows 1571/1572 cash). Is that timing difference the accepted explanation?

---

## Suggested database shape

Raw inputs (load as dated tables, one row per account per date):
- External portfolio valuation report: account, equity market value, futures quantity, futures unrealised P&L,
  CFD unrealised P&L, option value (S03 `C:H`).
- External cash balances, futures balances, payables and receivables per account (S04 `A:C`).
- External per-series report: performance, threshold, NAV per unit, NAV, fees, GAV, cost lines (S05 rows 77+).
- External assets/liabilities per account for the bottom-of-sheet recon blocks (rows 1634 to 1636 of each
  account sheet, summarised by S66).
- PB margin excess per account family (S02 `K33:K35`).
- One-off external ledger figures (S203 column C): keep as an attachment to a break record, not a table.

Reference data:
- Account master: account code, family (`~ec2f1e`, `~dbeeb5`, `~914e60`), workbook sheet name, external account
  label, column position in the Fut_CFD_PL / Cash extracts. This replaces the typed sheet names, prefixes and
  hand-pointed columns.
- Series master: series sheet name, class, currency, mapping to the external report column.
- Limit table for S02: metric, limit text/threshold, source (this sheet or external report).
- Metric map for S05: metric name to workbook column, replacing rows 9 and 10.
- FX rates by date and currency (S145).
- Settlement cycle per market, replacing the hard-wired T-1/T window in S04.

Calculations (views):
- CFD unrealised P&L in JPY by date, account, currency (S02 block), from the Fut_CFD_PL tables joined on
  account, not by column position.
- Cash and composition ratios: admin cash, PB margin excess, CFD + FX forward share of AUM (S02 `J:L`).
- Settled-basis cash per account = trade-date cash + unsettled buys - unsettled sells - unsettled CFD realised
  P&L (S04 `Q`), and the payable/receivable residual (S04 rows 244+).
- Workbook-side valuation per account and asset type on a date (S03 `S:V`).

Reports / controls (views with a tolerance and pass/fail flag, which the workbook lacks):
- Portfolio valuation check (S03 `L:O`).
- Cash, futures balance and payable/receivable reconciliation (S04 DIFF columns).
- Series-level check (S05 diff columns).
- Account-level recon summary (S66).
- Weekly report: metric lines and weekly NAV per unit (S02).
- Change log (S01) and break notes (S203): store as audit/issue records.
