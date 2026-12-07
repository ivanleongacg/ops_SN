# Section D: P&L roll-up sheets and the per-account ledger families

Source: `out/sanitised/workbook_structure.txt` only. Masked tokens are quoted verbatim in backticks. `#` stands for any digit run, `<num>` for a hidden constant.

Sheets covered:

- P&L roll-ups: S13 `PL_~ec2f1e`, S14 `PL_~c90c26`, S15 `PL_~914e60`, S16 `PL_#`, S17 `PL_#`
- Checks: S19 `Perf check`, S20 `Perf check (old)`
- Ledger families (differences from S67 `Master` only): S68-S106 `M#`, S107-S129 `~dbeeb5#`, S130-S143 `~914e60#`

---

## 0. Key finding: the ledger sheets are one per account, not one per month

These sheets are not monthly. Each is the ledger of **one account (sub-portfolio) of one entity, with one row per business date over the whole history**. All of them share the same row-to-date alignment. S67 `Master` is one such account plus the fund-level total and expense columns (from column CO). Evidence:

1. Every sheet S67-S143 has about 1,640 rows and column B holds dates. Typed dates end at row 1552 in every sheet and `=WORKDAY($B1552,1)` continues from row 1553 to row 1629 in every sheet. A monthly sheet would have about 21 date rows.
2. The first typed date row differs per sheet (r21, r86, r352, r596, r698, r1004, r1207, r1469, r1513, r1533 ...). This reads as the inception date of each book on a shared date axis.
3. The trade-file lookup key in each sheet ends in a different number: `"_E_~296398#"` (M#), `"_E_~296398_~dbeeb5_Margin#"` (`~dbeeb5#`), `"_E_~914e60#"` (`~914e60#`). S67 uses `"_E_~296398"` with no number.
4. Each sheet reads its own pair of columns from the shared feeder sheets (for S146: S67 reads B/C, S68 reads D/E, S70 reads H/I, S107 reads CD/CE, S130 reads FF/FG).
5. The PL sheets label every three-column block `MASTER#` with Daily / MTD / YTD, and S16 rebuilds sheet names from that label: `"M"&MID($X6,7,3)`, `"~dbeeb5"&MID($X6,7,3)`, `"~914e60"&MID($X6,7,3)`. So `MASTER<n>` corresponds to sheets `M<n>`, `~dbeeb5<n>` and `~914e60<n>`.

6. S67 column CT (`Total ~370308 Value`, `JPY`) adds column C (NAV) of the other ledger sheets on the same row: `=C1553+CU1553 +'S68_M#'!$C1553 +'S69_M#'!$C1553 + ...`. The formula text is cut off in the extract; DEPENDENCIES shows S67 also reading `~dbeeb5#` and `~914e60#` sheets.

Throughout this section "book" means one `MASTER#` number, and "account" means one ledger sheet. A book can have up to three accounts, one per entity family.

---

## 1. Ledger families: how they differ from S67 `Master`

Baseline S67 is documented in another section. Only the differences are recorded here.

### 1.1 What is common to all 76 sheets (S68-S143)

**Row.** One business date per row. Rows 1-2 are headers. Typed history ends at row 1552; rows 1553-1629 are formulas. Rows 1632-1638 are a reconciliation block.

**Core formulas (identical text in every sheet checked by script across S68-S143):**

| Cell | Meaning | Formula |
|---|---|---|
| B | Next business date | `=WORKDAY($B1552,1)` |
| D `Daily PL` | Change in NAV less allocation flows in Q (`To/From Alloc`) | `=C1553-C1552-Q1553` |
| I `Cum.Receivable` | Cumulative dividend receivable | `=I1552+H1553-G1553+J1553` |
| M `Cum.Payable` | Cumulative dividend payable | `=M1552+L1553-K1553+N1553` |
| T `Cash Balance *` | Cash balance | `=ROUNDDOWN(T1552+S1553-V1553+W1553,2)` |
| AA `Cum.Lending Fee` | Accrued stock loan fee, cumulative (daily amount in Z `Lending Fee *`) | `=AA1552+Z1553` |
| AE `Cum.Lending Fee` | Accrued CFD interest expense, cumulative (daily amount in AD `Lending Fee`). The row-2 header repeats the lending-fee wording; the reconciliation block labels this column `Accrued CFD Interest Expense` | `=AE1552+AD1553` |
| AF `Interest Accrued` | `Cum.Interest Receivable` plus `Cum.Interest Payable` | `=AH1553+AJ1553` |

C (NAV) is `=+E1553+AA1553+AE1553+AF1553` in every sheet except S107, which adds `+BD1553` (see 1.4).

**Reconciliation block (rows 1632-1638).** `C1633` takes a row number from `'S67_Master'!A1633`. Typed figures in rows 1634 (`Assets`) and 1635 (`Liabilities`) are summed in row 1636 and compared with the ledger value on the chosen row:

```
C1633: ='S67_Master'!A1633
C1636: =SUM(C1634:C1635)
C1637: =C1636-INDIRECT(ADDRESS($C1633,COLUMN()))
```

The same `Diff` formula appears under I, M, T, AA, AE, AH, AJ, AO and the currency cash columns. Row 1638 is labelled `~2a6c97 to Master_Recon`.

**Inputs.** All sheets read, keyed on the date in column B:

- S160 `TradeFile_ALL`: V `Buy`, W `Sell` (key = date & `"_E_"` & account code & first letter of the header) and commission (key = date & `"_F_"` or `"_O_"` & account code)
- S146 `Cash_~a377c3_JPY`: X `Long Market Value`, Y `Short Market Value`. Despite the sheet name, these two columns are labelled as market values
- S152 `LendingFee_ALL`: Z and AD
- S154 `Fut_CFD_PL_JPY`: AB `CFD Realized PL`, AC `CFD ~d9c38eRealized PL`, and the futures realised and `~d9c38eRealized` P&L
- S153 `Fut_Pos`: `Required Margin`

Sparse typed columns are manual entries: F, J, N (`~8583f0`), G `Receive`, H `~1d7016`, K `Pay`, L `Payable`, O `Other Cost`, P `To/From VM acct`, Q `To/From Alloc`, AG `Interest Receivable`, AI `Interest Payable`, AN `Fut Others`.

**Outputs.** Column D is read by the PL sheet of the family (S13, S14 or S15). Column C is read by S67 column CT (fund total). S06 reads most of them. S106 is read by nothing.

**Fragile points seen in every family.**

- `WORKDAY` has no holiday list, so Japanese holidays are not skipped by the formula. Rows must be corrected by hand or holidays appear as dated rows.
- Consumers reference these sheets by row number, not by date (see section 2). All 77 sheets must keep identical row-to-date alignment.
- Single-cell overrides sit inside formula columns, mostly at rows 1574 and 1595 (21 rows apart, month-end rows, inferred): for example `Z1574 =(SUMIFS(...))+<num>`, `AD1574 =(SUMIFS(...))+<num>`, `O1574 =(<num>)+10`, `O1595 =<num>+(-<num>)`. The script counted up to 20 such cells per sheet (S69: 20, S96: 19, S103: 17, S104: 15, S86: 14).

### 1.2 `M#` sheets S68-S106 (entity family `~ec2f1e`)

**Differences from S67.**

| Item | S67 `Master` | `M#` |
|---|---|---|
| NAV (C) | `=+E+AA+AE+AF+AV+CP+(CR*CV)` | `=+E+AA+AE+AF` |
| GAV (E) | `=+F+I+M+T+X+Y+AC+AP+BS+CN` | `=+F+U+BP+DF+CK+EA+EV` |
| `PB Variation Margin` columns AV-AX | present | absent, so currency blocks start 3 columns earlier |
| Currency blocks | USD (AY-BS), HKD (BT-CN) | USD (AV-BP), HKD (BQ-CK), SGD (CL-DF), AUD (DG-EA), KRW (EB-EV) |
| Fund-level columns CO-DZ (`~8369ba` cash in JPY and USD, `Total ~370308 Value`, `Expenses` and fee payables) | present | absent |
| FX trade lookup in S161 | book hard-coded as `"M#"` | book taken from the sheet's own name via `CELL(...)` |
| AP `Future Acct Value - JPY` | `=AO+AL+AK+AM+AU` | `=AO+AL+AK+AM-AT(prev)+AT+AS` |

`E` has the same text in every `M#` sheet. An account without a given currency block has empty cells there, which add zero. `U` (`JPY Asset Value`) is `=I+M+T+X+Y+AC+AP`.

**JPY core, columns A-AU (every `M#` account).** Row-1 group headers and row-2 column headers:

| Group (row 1) | Columns (row 2) |
|---|---|
| `NAV`, `GAV` | C NAV, D `Daily PL`, E GAV, F `~8583f0` |
| `Dividend` | G `Receive`, H `~1d7016`, I `Cum.Receivable`, J `~8583f0`, K `Pay`, L `Payable`, M `Cum.Payable`, N `~8583f0` |
| `Cash balance` | O `Other Cost`, P `To/From VM acct`, Q `To/From Alloc`, R `To Future acct`, S `Cash ~c3d4bf`, T `Cash Balance *`, U `JPY Asset Value` |
| `Cash Equity` | V `Buy - JPY`, W `Sell - JPY`, X `Long Market Value - JPY`, Y `Short Market Value - JPY`, Z `Lending Fee *`, AA `Cum.Lending Fee` |
| `CFD` | AB `CFD Realized PL - JPY`, AC `CFD ~d9c38eRealized PL - JPY`, AD `Lending Fee`, AE `Cum.Lending Fee`, AF `Interest Accrued`, AG-AJ interest receivable and payable with cumulatives |
| `Future` | AK `Fut Realized PL - JPY`, AL `Fut ~d9c38eRealized PL - JPY`, AM `Commission - JPY`, AN `Fut Others - JPY` |
| `**T-#` | AO `Fut Cash - JPY`, AP `Future Acct Value - JPY`, AQ `Required Margin - JPY`, AR `Excess Deficit - JPY`, AS `OPTION Value - JPY`, AT `OPTION Cost - JPY`, AU `Net Option Value - JPY` |

**Foreign-currency blocks.** Each block is 21 columns with the same internal order. Using the USD block of S68 (`USD ~b109f3`):

| Columns | Header (row 2) | Source or formula |
|---|---|---|
| AV | `FX - USD` | S145 `USD-JPY` |
| AW, AX | `Buy - USD`, `Sell - USD` | S160, extra criterion column P = currency |
| AY, AZ | `Long Market Value - USD`, `Short Market Value - USD` | S148 `Cash_~a377c3_USD`, the account's column pair |
| BA, BB | `CFD Realized PL - USD`, `CFD ~d9c38eRealized PL - USD` | S155 `Fut_CFD_PL_USD` |
| BC | `CFD Others - USD` | typed |
| BD | `Cash - USD` | `=OFFSET(BD1553,-1,0)+BA1553+BC1553-AW1553+AX1553` |
| BE, BF | `Fut Realized PL - USD`, `Fut ~d9c38eRealized PL - USD` | S155 |
| BG | `Commission - USD` | S160 (`"_F_"` and `"_O_"` keys, criterion column AD = currency) |
| BH | `Fut Others - USD` | typed |
| BI | `Fut Cash - USD` | `=BI1552+BE1553+BG1553+BH1553` |
| BJ, BK | `~17e9ce Adj - JPY`, `~17e9ce Adj - USD` | S161 `~b80a09 ~515a4d`, two legs of the same trades |
| BL, BM | `~17e9ce - JPY`, `~17e9ce - USD` | running totals of BJ and BK |
| BN | `~17e9ce ~67ff20 - JPY` | `LET(...)` formula: `ROUND(BL+BM*rate,0)`, with an adjustment that runs off over the month; hard-coded upper bound `<num>` |
| BO | `USD Asset Value` | `=ROUND(AY1553+AZ1553+BB1553+BD1553+BF1553+BI1553,0)` |
| BP | `USD Value - JPY` | `=ROUND((AY1553+AZ1553+BB1553+BD1553+BF1553+BI1553)*AV1553,0)+BN1553` |

The other blocks carry the same headers with `HKD` (BQ-CK), `SGD` (CL-DF), `AUD` (DG-EA) and `KRW` (EB-EV).

**Layout variants (from used range, row-1 headers and DEPENDENCIES).**

| Variant | Accounts | Blocks present | Evidence |
|---|---|---|---|
| Narrow, 95 columns, JPY only | S70, S72, S73, S76, S77, S78, S83, S84, S85, S88, S90, S91, S94, S95, S97, S98, S99 (17 sheets) | JPY core A-AU only (JPY cash equity, CFD, futures, options). Used range is 95 columns but headers and formulas stop at AU | Read only S154, S160, S146, S152, S153, S67. SIMILARITY: S85 and S88 are 100% like S78; S84, S95 95% like S78; S83 91% like S76; S94 96% like S91 |
| Narrow, 95 columns, JPY + USD | S86 | adds AV-BP | Reads S155, S148, S145, S161 |
| Narrow, 95 columns, JPY + USD + HKD | S82, S87, S89 | adds AV-CK | Read S156, S147. S89 93% like S82, S87 80% like S82 |
| Wide, 131 columns | S92, S93, S96, S100, S101, S102, S104, S105, S106 (9 sheets) | USD, HKD, SGD, AUD | S105 100% like S93, S106 97%, S100 92%, S102 90% |
| Wide, 152 columns | S68, S69, S71, S74, S75, S79, S80, S81, S103 (9 sheets) | USD, HKD, SGD, AUD, KRW | S81 95% like S79, S80 86% like S79, S74 80% like S68 |

Total 39 sheets (17 + 1 + 3 + 9 + 9).

So "narrow" means a JPY-only account, or JPY plus USD, or JPY plus USD and HKD. "Wide" means an account enabled for four or five foreign currencies.

**The KRW block (EB-EV) is not consistent.** It is headed `KRW ~b109f3` with `- KRW` column headers in all nine sheets (checked on S68), but its formulas read:

- KRW sources (S151 `Cash_~a377c3_KRW`, S159 `Fut_CFD_PL_KRW`) in S69, S71, S79, S80, S81, S103
- AUD sources (S149, S157, and currency `"AUD"` in the trade-file criteria) in S68 and S74
- HKD sources (S147, S156) in S75

All nine use S145 column L as the rate. In S68, S74 and S75 any AUD or HKD activity would be counted a second time, at the KRW rate. The extract shows only formulas there, not results.

**FX rate formulas differ between sheets.**

| Block | Usual form | Exception |
|---|---|---|
| USD | `=INDEX('S145_USD-JPY'!B:B,MATCH(B1553,'S145_USD-JPY'!A:A,0))` | none |
| HKD | `=$AV1553/INDEX('S145_USD-JPY'!D:D,MATCH(...))` (USD rate divided by column D) | S68 uses `=INDEX('S145_USD-JPY'!$D:$D,MATCH(...))` with no division |
| SGD | `=INDEX('S145_USD-JPY'!$J:$J,MATCH(...))` (direct) | none |
| AUD | `=$AV1553/INDEX('S145_USD-JPY'!$H:$H,MATCH(...))` | none |
| Fifth | `=INDEX('S145_USD-JPY'!$L:$L,MATCH(...))` (direct) | none |

**Lookup keys that are not the date.** A script checked every filled-down `SUMIF`/`SUMIFS` in S67-S143 for a date criterion other than column B of the same row. Three sheets have them; the other 74 are clean.

| Sheet | Columns | Header | Key used instead of `$B` |
|---|---|---|---|
| S67 | BW, BX | `Long` / `Short Market Value - HKD` (S147) | `G1553` (`Receive`) |
| S67 | CC, CD | `Fut Realized` / `~d9c38eRealized PL - HKD` (S156) | `W1553` (`Sell - JPY`) |
| S68 | CU, CV | `Fut Realized` / `~d9c38eRealized PL - SGD` (S158) | `W1553` |
| S68 | DP, DQ | `Fut Realized` / `~d9c38eRealized PL - AUD` (S157) | `AR1553` (`Excess Deficit - JPY`) |
| S68 | EK, EL | futures P&L in the KRW block (S157) | `BM1553` (`~17e9ce - USD`) |
| S74 | CQ, CR | `CFD Realized` / `~d9c38eRealized PL - SGD` (S158) | `W1553` |
| S74 | DL, DM | `CFD Realized` / `~d9c38eRealized PL - AUD` (S157) | `AR1553` |
| S74 | EG, EH | CFD P&L in the KRW block (S157) | `BM1553`; the criteria range is also `BL:BL` instead of `$A:$A` |

Example: S68 `CU1553 =SUMIFS('S158_Fut_CFD_PL_SGD'!$D:$D,'S158_Fut_CFD_PL_SGD'!$A:$A,W1553)`. These read as relative references that shifted when a block was copied sideways. They return zero unless the amount in the key cell happens to equal a date serial number, so the affected items are silently left out. The S67 HKD market-value error (BW, BX) is **not** repeated in any `M#` sheet: their HKD columns BT, BU use `$B`.

### 1.3 Accounts with very few constants

| Sheet | Constants | Evidence | Reading |
|---|---|---|---|
| S93 `M#` | 173 | One typed date at r1574; formulas run r1575-r1629 (55 rows). Typed values only at r1574 (F, J, N, U, Z, AD) and in the reconciliation block. Read by S13 (block CE, from r1575) and S67 | New account with no history. It starts on the row after 1574 (inferred: first business day of the latest month) |
| S121 `~dbeeb5#` | 93 | Same pattern: one date at r1574, formulas r1575-r1629. Read by S14 block BA from r1575 | New account, same start row as S93 |
| S127 `~dbeeb5#` | 93 | Same pattern. Read by S14 block CE from r1575 | New account, same book as S93 (block 28, see 2.1) |
| S142 `~914e60#` | 562 | Dates typed from r1207 but value formulas only r1575-r1629. Read by S15 block DC from r1575 | New account. Sheet copied from S141 (99% similar), live from r1575 |
| S106 `M#` | 186 | One typed date at r1595; formulas r1595-r1629 (35 rows). First row has a different GAV formula from the rest. 20 stray typed numbers in U at r1492-r1511. Read by **no** sheet | New account prepared to start one month later and not yet wired in (inferred) |
| S134 `~914e60#` | 2,029 | Dates typed from r1513 (40 rows of history) | Recent account with short history |
| S141, S143 `~914e60#` | 664, 620 | Dates from r1207; values typed only at r1026 and r1552; formulas r1553-r1629 | New accounts, live from r1553 |
| S128 `~dbeeb5#` | 836 | Dates from r1533 (20 rows) | Recent account with short history |
| S95-S105 `M#` | 2,200-4,900 | Dates from r1469, r1513 or r1533 | Recent accounts with short history |

None of these is an empty template for a future month. They are accounts with a short or not-yet-started history.

**Closed accounts cannot be identified from row extents.** In every account that has history, the typed values in C, V and X run without a gap from the start row to row 1552, and the formulas continue to row 1629. An account that has stopped trading would show typed zeros, and the extract does not show values. The PL sheets do hold blocks with typed numbers and no ledger sheet behind them (table in 2.1); those may be accounts whose sheets were removed.

Start rows (first typed row of C), which read as account opening dates:

- `M#`: r21 (S70); r86 (S68, S69, S71-S82); r596 (S83); r676 (S84); r698 (S85-S90); r1004 (S91); r1108 (S92); r1207 (S94); r1469 (S95, S97, S98, S99); r1513 (S96, S100, S101, S102); r1533 (S103, S104, S105); r1574 (S93); r1595 (S106)
- `~dbeeb5#`: r86 (S107-S117, S119, S120); r108 (S118); r698 (S123, S124, S125); r780 (S122); r1207 (S129); r1350 (S126); r1533 (S128); r1574 (S121, S127)
- `~914e60#`: r353 (S130, S135); r414 (S131, S133); r493 (S132); r1027 (S136); r1208 (S139, S140); r1248 (S137); r1271 (S138); r1514 (S134); r1552 (S141, S143); S142 from r1575

S106 matters: all 40 blocks of S13 are used, and USED BY shows S106 is read by nothing, including the fund total in S67 column CT. Once S106 has balances they would be left out of both the P&L roll-up and the fund NAV.

### 1.4 `~dbeeb5#` sheets S107-S129 (23 sheets)

Mostly 58 columns. JPY only: no foreign-currency blocks in any of the 23 accounts. No lookup with a wrong date key was found.

**Differences from the `M#` narrow layout.**

- Trade-file key: `$B1553&"_E_~296398_~dbeeb5_Margin#"` (S121, S126-S129 write `margin` in lower case).
- Lookups use `SUMIF` rather than `SUMIFS`, with no currency criterion.
- GAV: `=+F1553+I1553+M1553+T1553+X1553+Y1553+AC1553+BC1553`. S123 adds `+AQ1553`.
- Row-2 headers are generic (no `- JPY` suffix) and U is `Cash Balance w accruals` instead of `JPY Asset Value`.
- The futures and margin area AK-BC has more columns: AK `Realized PL *`, AL `Cum.Realized PL`, AM `Unrealized PL *`, AN `Total PL`, AO `Commission *`, AP `Cum.Commission`, AQ `OPTION Value *`, AR `OPTION Cost`, AS `Net Option Value *`, AT `Other Cost`, AU `Cum.Other Cost`, AV `Required Margin`, AW `Total ~27b3b0 in acct`, AX `Margin Balance *`, AY `Excess Deficit`, AZ `Margin ~c3d4bf *`, BA `Future Balance`, BB `Position Settled T+#`, BC `Future acct Value`.

```
AL: =AL1552+AK1553                         Cum.Realized PL
AP: =AP1552+AO1553                         Cum.Commission
AW: =SUM(AV1553,AP1553,AR1553,AN1553,AU1553)
AY: =ROUND(BC1553+AV1553,0)                Excess Deficit
AZ: =-AY1552
BA: =BA1552+AK1552+AO1552+(AR1552-AR1551)+AT1552-AY1552      Future Balance
BC: =BC1552-AM1552-AR1552-AY1552+AK1553+AM1553+AO1553+AQ1553+AR1553+AT1553     Future acct Value
R : =AY1552                                To Future acct
U : =T1553+I1553+M1553+AP1553+(AU1553-AT1553)+(AL1553-AK1553)+AX1553
```

- S107 only: group `PB Variation Margin - ~40472b ~c43593-~ed1a4a_#` with BD `VM acct` `=BD1552-P1553+BE1553+BF1553` (BE `~07fb3e Interest`, BF `~baa666 Interest`, typed), and NAV becomes `=+E1553+AA1553+AE1553+AF1553+BD1553`. S107 also has a pasted block in BG-BL (rows 1066-1207) labelled `~764e1efrom ~09eacd report by ~7083d3`. Its reconciliation block has extra labels (`Accrued Collateral Interest Income`, `Accrued Collateral Interest Expense`).
- S125 has a used range of 150 columns but the same formulas as its neighbours (92% like S124). The extra width is stray cells.
- S120 is 55 columns. S118 has one error cell: `AE1630 =AE1509-#REF!`.

**Copies (SIMILARITY).** S110, S112, S114, S115, S116, S117, S122 are 100% like S109. S113 is 100% like S111. S128 is 100% like S126. S108, S119, S124 are 86-96% like S107/S108. S109 is treated as the representative.

### 1.5 `~914e60#` sheets S130-S143 (14 sheets)

SIMILARITY ties S130 to the `~dbeeb5#` layout (69% like S118). Columns A-BC follow 1.4. Differences:

- Trade-file key: `$B1553&"_E_~914e60#"`.
- Two-row lags where `~dbeeb5#` has one-row lags: `R =AY1551`, `AZ =-AY1551`, `BA =...-AY1551`, `BC =...-AY1551...`, and cash inflow `S =SUM(G1553,K1553,O1553,P1553,Q1553,R1553,AB1551,BD1553)`. This reads as a T+2 settlement convention (inferred).
- `P =-BH1553`: `To/From VM acct` is driven by BH (`total movement`).
- Extra columns from BD: BD `Interest - receive/pay`, BE `Interest - receivable/payable`, BF `Cum. Interest` `=BF1552+BE1553-BD1553`; then group `PB Variation Margin (SWAP collateral:#~eaa322#/~c4aff2 VM ...`: BG `VM acct Balance` `=BG1552+BH1553`; BH `total movement` `=SUM(BI1553,BM1553)`; BI `~c4aff2 IM` and BM `~c4aff2 VM` (typed), each followed by three interest columns ending in a cumulative (`BL =BL1552+BK1553-BJ1553`, `BP =BP1552+BO1553-BN1553`).
- GAV: `=+F+I+M+T+X+Y+AC+BC+AB1553+AB1552+BG+BF` and, in S130, S131, S136, S138, also `+BL+BP`.
- S130 `AX` formulas are not a clean fill-down (`=AX1552+AZ1555` ... last `=AX1557+AZ1630`).

**Layout variants.**

| Variant | Sheets | Notes |
|---|---|---|
| 69-72 columns, JPY only | S130, S131, S132, S135, S136, S138, S139, S140 | S131 96%, S136 94%, S135 93% like S130. S138 100% like S131 |
| 76 columns, JPY only | S133, S134, S137 | Row 1 splits the collateral into `- SWAP collateral:#~eaa322# (~ed1a4a_#)` at BK and `- ~c4aff2 VM collateral:#~07df1e#~c52b93# (~ed1a4a_#)` at BR. S134 91% like S133, S137 92% like S134 |
| 152 columns, JPY + USD, HKD, SGD, AUD | S141, S142, S143 | Adds four 21-column currency blocks. S142 99% like S141, S143 100% like S142 |

**Wide variant S141-S143.** Blocks: `USD ~b109f3` (BQ-CK), `HKD ~b109f3` (CL-DF), `SGD ~b109f3` (DG-EA), `AUD ~b109f3` (EB-EV), with the same 21 column headers as in 1.2. The block order differs from `M#`, but the sources match the headers (the AUD block reads S149 and S157). There is no KRW block. Row-2 headers of the JPY core mix the two styles (`JPY Asset Value`, `CFD Realized PL - JPY` alongside `Cum.Realized PL`, `Future Balance`). GAV is `=+F+I+M+T+X+Y+AC+BC+BG+CK+DF+EA+EV`.

Points that look like copy errors from the `M#` layout:

- HKD and AUD rates divide by `$AV`: `CL =$AV1553/INDEX('S145_USD-JPY'!D:D,...)`, `EB =$AV1553/INDEX('S145_USD-JPY'!$H:$H,...)`. In this layout AV is `Required Margin - JPY` (read from S153), not the USD rate. The USD rate is in BQ.
- The valuation formula in CI refers to `$AV`, `$BL`, `$BM`, `$BN` and uses `W1553` as the date, which are `M#` column positions.
- JPY conversion includes the prior day's CFD column: `CK =ROUND((BT+BU+BV1552+BV1553+BW+BY+CA+CD)*BQ,0)+CI`.

No lookup with a wrong date key was found in this family. These three accounts hold almost no typed data yet, so the effect of the rate errors on current figures cannot be judged from the extract.

---

## 2. P&L roll-up sheets

### 2.1 S13 `PL_~ec2f1e`, S14 `PL_~c90c26`, S15 `PL_~914e60`

**Purpose.** One sheet per entity family. Collects the daily P&L (column D) of every book ledger and accumulates month-to-date and year-to-date.

**Layout.** 1,609 rows by 121 columns. Row = business date (same row numbers as the ledgers). Column A = date. Then 40 blocks of three columns; row 1 = `MASTER#`, row 2 = `Daily`, `MTD`, `YTD`. Block k sits at columns 3k-1 to 3k+1.

**Inputs.**

- Rows 3-1430: typed values (history frozen as values).
- Rows 1431-1609: formulas. Date: `=+'S59_~cd7c04'!B1431` (same row in S59).
- Daily column: same-row link to column D of one ledger sheet. No lookup key is used; the row number is the key.

**Calculations (same in all three sheets).**

```
B1431: ='S67_Master'!$D1431
C1431: =IF(MONTH($A1431)=MONTH(OFFSET($A1431,-1,0)),C1430+B1431,B1431)     MTD
D1431: =IF(YEAR($A1431)=YEAR(OFFSET($A1431,-1,0)),D1430+B1431,B1431)       YTD
```

MTD and YTD are sums of daily JPY amounts, reset when the month or year changes. They are not compounded returns.

**Block-to-sheet mapping.**

| Block | S13 | S14 | S15 |
|---|---|---|---|
| 1 (B) | S67 | S107 | S130 |
| 2 (E) | S68 | S108 | typed |
| 3 (H) | S69 | S109 | S131 |
| 4 (K) | S70 | S110 | typed |
| 5 (N) | S71 | S111 | S132 |
| 6 (Q) | S72 | S112 | typed |
| 7 (T) | S73 | typed | S133 |
| 8 (W) | S74 | S113 | typed |
| 9 (Z) | S75 | S114 | S134 (from r1514) |
| 10 (AC) | S76 | S115 | typed |
| 11 (AF) | S77 | S116 | typed |
| 12 (AI) | S78 | typed | typed |
| 13 (AL) | S79 | S117 | typed |
| 14 (AO) | S80 | S118 | S135 |
| 15 (AR) | S81 | S119 | typed |
| 16 (AU) | S82 | S120 | S136 |
| 17 (AX) | S83 | typed | typed |
| 18 (BA) | S84 | S121 (from r1575) | typed |
| 19 (BD) | S85 | S122 | typed |
| 20 (BG) | S86 | typed | S137 |
| 21 (BJ) | S87 | S123 | typed |
| 22 (BM) | S88 | S124 | typed |
| 23 (BP) | S89 | S125 | typed |
| 24 (BS) | S90 | typed | typed |
| 25 (BV) | S91 | typed | typed |
| 26 (BY) | S92 | typed | S138 |
| 27 (CB) | typed | S126 (from r1534) | S139 |
| 28 (CE) | S93 (from r1575) | S127 (from r1575) | S140 |
| 29 (CH) | S94 | S128 (from r1534) | typed |
| 30 (CK) | S95 (from r1470) | S129 | typed |
| 31 (CN) | S96 (from r1514) | typed | S141 (from r1553) |
| 32 (CQ) | S97 (from r1470) | typed | typed |
| 33 (CT) | S98 (from r1470) | typed | typed |
| 34 (CW) | S99 (from r1470) | typed | typed |
| 35 (CZ) | S100 (from r1514) | typed | typed |
| 36 (DC) | S101 (from r1514) | typed | S142 (from r1575) |
| 37 (DF) | S102 (from r1514) | typed | typed |
| 38 (DI) | S103 (from r1514) | typed | typed |
| 39 (DL) | S104 (from r1514) | typed | S143 (from r1553) |
| 40 (DO) | S105 (from r1514) | typed | typed |

"typed" = the block holds hard-typed numbers down to row 1609 and no formula. The entity has no ledger sheet for that book. The values are not shown in the extract (presumably zeros).

Counts reconcile with DEPENDENCIES: S13 reads 39 ledgers (S67-S105), S14 reads 23 (S107-S129), S15 reads 14 (S130-S143). 39 + 23 + 14 = 76 of the 77 ledger sheets. The missing one is S106.

**Outputs.** Read only by S16 and S17.

**Fragile points.**

- Position-based: PL row r must be the same date as row r of S59 and of every ledger.
- PL formulas stop at row 1609; ledger formulas run to row 1629.
- A new book needs a free block. S13 has none left.
- S14 is named `PL_~c90c26` but reads the `~dbeeb5#` sheets, and S16 labels its column `~dbeeb5`. The two tokens appear to name the same entity.
- Two blocks use a slightly different link form (`=+'S118_~dbeeb5#'!D1431`, without `$`). No effect on results.

### 2.2 S16 `PL_#` (current P&L summary)

**Purpose.** For one report date, shows Daily / MTD / YTD P&L per book for each of the three entities, a JPY total and a USD equivalent, returns on allocated capital, a tiered payout calculation, and several cross-checks. (Payout reading is inferred from labels `Hurdle Rate`, `Ratio #`, `Cum. PL`, `Adjustment`, `Net PL`, `~f7ca44 Rate` and the token `~3d189a`.)

**Control cells.**

| Cell | Meaning | Formula |
|---|---|---|
| E1 | Report date | typed date |
| G1 | Row number of the report date | `=MATCH($E$1,'S67_Master'!B:B,0)` |
| H2 | USD/JPY rate on the report date | `=INDEX('S145_USD-JPY'!B:B,MATCH(E1,'S145_USD-JPY'!A:A,0))` |

**Layout of the main table (rows 5-109).** Three rows per book: Daily, MTD, YTD (column C). Column A = a masked two-word label (inferred: the person or team running the book). Column B = `MASTER#`, the lookup key. 35 books.

**How the three entities are pulled and combined.**

```
D5: =INDIRECT(ADDRESS($G$1,MATCH($B5,'S13_PL_~ec2f1e'!$1:$1,0),1,1,"PL_~ec2f1e"))        Daily
D6: =INDIRECT(ADDRESS($G$1,MATCH($B5,'S13_PL_~ec2f1e'!$1:$1,0)+1,1,1,"PL_~ec2f1e"))      MTD
D7: =INDIRECT(ADDRESS($G$1,MATCH($B5,'S13_PL_~ec2f1e'!$1:$1,0)+2,1,1,"PL_~ec2f1e"))      YTD
G5: =SUM(D5:F5)                 Total (JPY)
H5: =ROUND($G5/$H$2,2)          Total (USD)
```

- Column key: the `MASTER#` text in B is matched against row 1 of the PL sheet. +1 and +2 step to MTD and YTD.
- Row key: G1, the row of the report date **in S67**, is used as the row in the PL sheets.
- E and F do the same against S14 and S15.
- All ledger amounts are already in JPY, so the entity total is a plain sum. The only conversion is JPY to USD at the report-date rate. MTD and YTD are therefore converted at the spot rate of the report date, not at the rates of the days on which the P&L arose.
- `K5 =G5/100000000` restates the total in units of 100 million JPY.

**Merged books.** Some lines add further `MASTER#` blocks whose numbers are written inside the formula:

```
D17: =INDIRECT(ADDRESS($G$1,MATCH($B17,...),1,1,"PL_~ec2f1e"))+INDIRECT(ADDRESS($G$1,MATCH("MASTER#",...),1,1,"PL_~ec2f1e"))+INDIRECT(ADDRESS($G$1,MATCH("MASTER#",...),1,1,"PL_~ec2f1e"))
```

Rows 17-19 and 44-46 combine three blocks, rows 41-43 two blocks. Rows 152-154 add rows 149-151.

**Totals.** Rows 110-112 (`ALL`) sum every third row and round:

```
D110: =ROUND(+D5+D8+D11+...+D104+D107,0)
```

The list of rows is written out by hand.

**Return and payout columns.**

| Column | Meaning | Formula |
|---|---|---|
| J | Return = total P&L / capital of the book | `=$G6/INDEX($AQ$6:$AQ$45,MATCH($B5,$AP$6:$AP$45,0))` |
| L | Loss flag | `=IF(OR(J6<-<num>%,R7<-<num>%),"~d88500","")` |
| N, O | Hurdle rate, Ratio 1 | typed per book |
| P, Q | Ratio 2, Ratio 3 | `=O7+<num>%` (hard-coded step) |
| R | Cumulative return = prior months + current MTD | `=INDEX($AR$6:$AR$45,MATCH(OFFSET($B7,-2,0),$AP$6:$AP$45,0))+OFFSET($J7,-1,0)` |
| S | Adjustment: fixed annual amount pro-rated by month | `=ROUND(-10000000/12*MONTH($E$1),0)` |
| T | Net P&L | `=$G7+$S7` |
| U | Rate applied | `=IF($R7><num>%,$Q7,IF($R7>$N7,$P7,IF($R7>0,$O7,0)))` |
| V | Payout | `=IF($T7>0,ROUND($T7*$U7,0),0)` |

Hard-coded items: the annual amount in S (10,000,000 for 11 books, 1,000,000,000 at S19, hidden values elsewhere); the month offset in S for books that started mid-year (`MONTH($E$1)-1`, `-4`, `-5`, `-6`, `-8`); typed overrides at S7-S40 (4 cells) and U40; a one-off formula at V49; `T40 =$G$112`.

**Capital table (AP-BD, rows 6-46).** AP = book, AQ = capital (typed; `AQ6 =+'S18_Performance'!R3` for `ALL`). Some entries are formulas with a hard-coded multiplier: `=10000000*160` and `=<num>*160`. This reads as a USD amount converted at a fixed rate of 160 (inferred). AS-BD = twelve typed monthly returns, `AR7 =SUM(AS7:BD7)`. These must be updated by hand each month.

**Check blocks.**

- X-AE, rows 5-46, per book: Y and Z are typed figures from an outside source (header `~764e1e~56e60f ~1c4a80~c68dd7~3072e3 Data ~6a5ab8`), `AA =Y-Z`. AB is the in-house one-day change taken straight from the ledger sheets:

```
AB6: =IFERROR(INDIRECT(ADDRESS($G$1,21,1,1,"M"&MID($X6,7,3)))-INDIRECT(ADDRESS($G$1-1,21,1,1,"M"&MID($X6,7,3))),0)
     +IFERROR(INDIRECT(ADDRESS($G$1,5,1,1,"~dbeeb5"&MID($X6,7,3)))-INDIRECT(ADDRESS($G$1-1,5,1,1,"~dbeeb5"&MID($X6,7,3))),0)
     +IFERROR(INDIRECT(ADDRESS($G$1,5,1,1,"~914e60"&MID($X6,7,3)))-INDIRECT(ADDRESS($G$1-1,5,1,1,"~914e60"&MID($X6,7,3))),0)
AC5: =IF($X5="","",$AB5-$AA5)
AE5: =IF(OR($X5="",$AA5=0),"",IF(ABS(AD5)><num>%,"Check","Ok"))
```

  Column 21 (U, `JPY Asset Value`) is used for `M#` sheets and column 5 (E, GAV) for the other two families. `IFERROR(...,0)` means a missing sheet silently counts as zero. The fund-level line AB5 also deducts columns 16 and 17 (P `To/From VM acct`, Q `To/From Alloc`).
- Rows 58-120, same check per foreign currency (`USD`, `HKD`, `AUD`, `SGD`, `KRW Asset Value`): a `LET` formula finds the column whose header equals the label (for example `USD Asset Value`, column BO in the `M#` layout) in the `M<n>` and `~914e60<n>` sheets and takes today minus the previous row.
- AH-AL, rows 7-53: Daily / MTD / YTD return per book across the three entities, with `AL =IF(OR(AJ7<-<num>%,AK7<-<num>%),"~d88500",IF(ABS(AI7)><num>%,"~bb7399 Check","Ok"))`.
- BG-BM hold a typed snapshot of columns A-H (inferred: the previous run). BO-BS = current minus snapshot, BU-BY = percentage change, `BZ =IF(ABS(BX5)><num>%,"Check","Ok")`.
- X51-X55, Y51, Z51, AA51: MTD total (`=$G$111`), total payout (`=$V$112`), less the last value on or before the prior month end from S59 column Z, and the results as a fraction of `'S18_Performance'!R3`.

**Rows 116-157.** Three small tables (headers `~e36d47for ~38e10e-~c38c26`, `~e36d47for ~b89333-~c38c26`, `~e36d47for ~3ebc03-~c38c26`) that regroup selected books and `~ecfd13_#` lines by entity, with totals.

**Outputs.** Read by S02, S06, S07-S11, S18 and S59.

**Fragile points.** 557 `INDIRECT` cells with sheet names written as text, so renaming a sheet breaks them without an error at edit time. Hand-written row lists in totals. Typed capital and monthly-return tables. Hard-coded rate 160.

### 2.3 S17 `PL_#` (older version)

**Purpose.** Same design as S16 with 29 books and no USD column. Read by no other sheet. Treated as a superseded or prior-period copy (inferred).

Evidence that it is not maintained:

- `Adjustment` uses fixed month counts instead of the report date: `=-10000000/12*9`, `=ROUND(-10000000/12*7,0)`, `=-<num>*8-100000000*4`.
- Typed numbers inside the entity columns (D106-D115, E113-E115, F103-F115), and a label `Old ~58b0aa` at A113.
- Error cells: AC10, AC13, AC28, AC31, AD13, AD28, AD31 are `=INDEX('S79_M#'!#REF!,...)` and similar against S82, S69, S71. AE carries the errors on.
- Its check column AA lists each book's entity mix by hand (`M#` only, `M#` + `~dbeeb5#`, all three, and so on) rather than building sheet names.

The pull formulas in D, E, F, G and the payout logic (S, T, U here) match S16.

---

## 3. Performance checks

### 3.1 S19 `Perf check`

**Purpose.** Control sheet. Tests the returns shown on S18 `Performance` for 12 share-class series against tolerances and against NAV-per-unit values recomputed from the series sheets. A1: `Performance check vs Performance sheet (NAV per unit returns...`. Read by no other sheet.

**Layout.** Four tables, one per class group: `~4ae10d CLASS (JPY)` rows 8-10, `~c533bd CLASS (JPY)` rows 14-15, `~dba141 CLASS (JPY)` rows 19-20, `~dba141 CLASS (USD)` rows 24-28. One row per series. A cross-class table in rows 32-34. Total flag count in B36.

**Inputs.** Columns A-L are links to S18 at fixed offsets (series name, sheet name, currency, inception base date, NAV per unit today and previous week, Weekly / MTD / YTD / ITD return, last estimated MTD, estimate roll difference). Tolerances typed in N2, N3, N4. Peer series typed in column N. NAV per unit from series sheets S21-S32 (column E, keyed on the date in column B).

**What is checked against what.**

| Check | Formula | Meaning |
|---|---|---|
| Date of "prev week" | `D3 =B2-(MOD(WEEKDAY(B2)-7,7)+1)`; `E3 =IF(B3=D3,0,1)` | S18's previous-week date must be the prior Friday |
| Date of "prev month" | `D4 =WORKDAY(EOMONTH(B2,-1)+1,-1)`; `E4 =IF(B4=D4,0,1)` | S18's previous-month date must be the last weekday of the prior month |
| Estimate flag (M) | `=IF(ABS(L8)>=$N$2,1,0)` | S18's estimate roll difference against tolerance N2 |
| Peer spread (O, P, Q) | `O8 =IF(N8="","",G8-INDEX($G:$G,MATCH(N8,$B:$B,0)))`; `Q8 =IF(N8="","",IF(OR(ABS(O8)>$N$3,ABS(P8)>$N$4),1,0))` | Weekly and MTD return against a named peer series, tolerances N3 and N4 |
| Stale NAV (R) | `=IF(E8=F8,1,0)` | NAV per unit today equals last week's |
| Duplicate estimate (S) | `=IF(K8=0,0,IF(COUNTIF($K$8:$K$28,K8)>1,1,0))` | Same "last est. MTD" on two series, a sign of a paste error |
| Recomputed weekly (T, U) | `T8 =IF($K8=0,"",$F8/INDEX('S32_~3be862-~dedcb0 #'!$E:$E,MATCH($U$3,'S32_~3be862-~dedcb0 #'!$B:$B,0))-1)`; `U8 =IF($K8=0,"",'S18_Performance'!F5-T8)` | Weekly return as of the prior Friday rebuilt from the series sheet, against S18 |
| Recomputed MTD (V, W) | same with `$U$4`; `W8 =IF($K8=0,"",K8-V8)` | MTD as of the prior Friday against the last estimated MTD |
| Recomputed vs S18 base (X, Y) | `X8 =IF($K8=0,"",$F8/'S18_Performance'!I7-1)`; `Y8 =...'S18_Performance'!F7-X8` | Same test using the base NAV held on S18 |
| Roll flag (Z) | `=IF($K8=0,0,IF(MAX(ABS(U8),ABS(W8),ABS(Y8))>=$N$2,1,0))` | Any of the three differences beyond N2 |
| Cross-class (G32-I34) | `=INDEX($G:$G,MATCH(B32,$B$1:$B$29,0))-INDEX($G:$G,MATCH(C32,$B$1:$B$29,0))` | Weekly / MTD / YTD spread between two classes (fee drag, and FX carry for USD vs JPY). Shown, not flagged |
| Total | `B36 =SUM($M$8:$M$28,$Q$8:$S$28,$Z$8:$Z$28,E3:E4)` | Count of all flags; the label indicates the expected value |

Helper dates: `U2 =B3`, `U3 =U2-7`, `U4 =WORKDAY(EOMONTH(U2,-1)+1,-1)`.

**Fragile points.** Each row is tied to one series sheet by name inside the formula (T and V), so a new series needs a hand-edited row. Links to S18 are by fixed cell offset. `WORKDAY` has no holiday list. `MATCH(...,0)` on `U3` fails if that date is not a row in the series sheet.

### 3.2 S20 `Perf check (old)`

**Purpose.** Earlier, manual version of the check. Read by no other sheet. Most of it is broken: 64 of the 80 formulas in column C return an error (`='S18_Performance'!#REF!`), as do G24-G27, L128-L137 and cells that depend on them.

**What it compared (from the cells that still work).**

- Weekly / Month / Year to Date / Inception to Date returns per class and series, taken from S18 column C.
- Differences between classes: `F19 =(C19-C6)`, `H55 =+C55-G55`, `M55 =+G55-L55`, with labels `vs JPY ...` and `vs USD ...`.
- Performance fee reasonableness (labels `today`, `prev month`, `prev month gav`, `cumulative perf fee mth start`, `cumulative perf fee today`, `perf vs gav prev mth`):

```
H36: =INDEX('S29_~27ad0f-~dedcb0 #'!S:S,MATCH('S20_Perf check (old)'!H35,'S29_~27ad0f-~dedcb0 #'!B:B))
H39: =H38-H37        fee accrued in the month
H40: =H39/H36        as a fraction of prior month-end GAV
H41: =F19-H40        compared with the return gap between the two classes
```

  The same block exists for S43 (H87-H94) and S27 (L63-L70). Row 41 is labelled `mgmt fee check`.

The `MATCH` calls here have no match-type argument, so they use approximate match.

---

## 4. Open questions for the workbook owner

1. Is `MASTER<n>` in the PL sheets the same number as in sheet names `M<n>`, `~dbeeb5<n>`, `~914e60<n>`, so that one book can hold up to three accounts? Which accounts are closed? The extract cannot show this.
2. S106 is read by nothing, and S13 has no free block. How does a new book enter the P&L roll-up and the fund total in S67 column CT?
3. Are the ledger rows kept aligned by hand? `WORKDAY` has no holiday list, and S13-S16 look up by row number.
4. Why do typed history rows end at 1552 while PL sheets switch to formulas at 1431? Is history pasted as values on a schedule?
5. KRW block in S68, S74 (reads AUD sources) and S75 (reads HKD sources): is AUD or HKD activity counted twice, at the KRW rate?
6. S68 HKD rate has no division by the USD rate, unlike every other sheet. Which is right, given what S145 column D holds?
7. S141-S143: HKD and AUD rates divide by `$AV`, which is `Required Margin - JPY` in that layout, and CI refers to `M#` column positions. Are these sheets validated?
8. Lookups keyed on a non-date cell in S67 (BW, BX, CC, CD), S68 and S74 (table in 1.2): these return zero. Are HKD market values in S67 and SGD/AUD CFD and futures P&L in S68 and S74 missing from NAV, or is there no such activity?
9. What are the single-cell overrides at rows 1574 and 1595 (`+<num>` on lending fee, CFD interest, other cost)? Month-end true-ups to the administrator?
10. S14 is named `PL_~c90c26` but holds `~dbeeb5#` data. Same entity under two names?
11. S16 column S: what is the fixed annual amount (10,000,000 and others) deducted pro rata? S16 capital table: is the multiplier 160 a fixed USD/JPY rate, and who updates the typed capital and monthly returns?
12. S16 converts MTD and YTD to USD at the report-date rate. Is that the intended convention?
13. S16 columns Y and Z (rows 5-46 and the currency tables): which outside report are they pasted from?
14. PL blocks marked "typed" in 2.1 (S13 block 27, 17 blocks in S14, 26 in S15): are they all zero, or closed accounts whose sheets were removed?
15. Can S17 and S20 be retired? Both are unused and contain `#REF!` errors.
16. S19: what tolerances sit in N2, N3, N4, and is B36 expected to be zero?

---

## 5. Suggested database shape

**Raw inputs (tables).**

- `book_manual_entry` (date, entity, book, item, amount): the sparse typed columns of every ledger (dividends F-N, other cost O, transfers P and Q, interest AG and AI, margin adjustments AN, currency-block manual columns) and the single-cell true-ups at month-end rows.
- `book_recon_balance` (date, entity, book, item, assets, liabilities): rows 1634-1635 of each ledger.
- `book_capital` (book, effective date, amount, currency) and `book_monthly_return` (book, month, return): S16 AP-BD.
- `external_pl_check` (date, book, currency, total P&L, total dividends): S16 columns Y and Z.
- `pl_summary_snapshot` (run date, book, entity, measure, amount): S16 BG-BM.

**Reference data.**

- `book` (book number, label, start date, status) and `entity` (three families).
- `account` (book, entity, trade-file account code, open date, close date, currencies enabled, settlement lag, collateral columns): replaces the 76 sheet copies and the 40-block PL grid.
- `book_group` (group, book): the merged lines in S16 (rows 17, 41, 44, 152) and the tables in rows 116-157.
- `payout_terms` (book, hurdle rate, ratio 1-3, upper threshold, annual adjustment, start month): S16 N-Q, S and the thresholds inside U.
- `check_tolerance` (check, value): S19 N2-N4 and the percentage thresholds in S16.
- `series_peer` (series, peer series): S19 column N and rows 32-34.
- Business calendar with Japanese holidays, replacing `WORKDAY` and row alignment.

**Calculations (views).**

- `v_book_ledger_daily` (date, entity, book, currency, component, amount local, amount JPY): one view for all three families, replacing S68-S143. Family differences become attributes of `account`.
- `v_book_nav_daily` and `v_book_pl_daily` (NAV, GAV, daily P&L = NAV change less allocation flows).
- `v_book_pl_mtd_ytd` (date, entity, book, daily, MTD, YTD): replaces S13, S14, S15, keyed on date instead of row number.
- `v_book_pl_total` (date, book, entity amounts, total JPY, total USD, return): S16 D-K.
- `v_book_payout` (date, book, cumulative return, net P&L, rate, payout): S16 R-V.

**Reports and controls.**

- P&L summary report: S16 main table and totals.
- P&L control: in-house daily change against the outside figures (S16 X-AE and currency tables) and against the previous run (BO-BZ).
- Performance control: S19 as a set of rule results per series per date, with a total flag count.
- Retire: S17, S20.
