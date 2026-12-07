# Section A: Raw input and reference sheets

Scope: `S144_Commission`, `S145_USD-JPY`, `S146`..`S151` (`Cash_~a377c3_<CCY>`), `S152_LendingFee_ALL`,
`S153_Fut_Pos`, `S154`..`S159` (`Fut_CFD_PL_<CCY>`), `S160_TradeFile_ALL`, `S161_~b80a09 ~515a4d`,
`S12_Cash Balance`, `S06`..`S11` (`Cash_~bf6a40_<CCY>`).

Source: the sanitised structural extract only. Masked tokens are kept verbatim. Statements marked
"(inferred)" are deductions from labels and formulas, not facts shown directly by the extract.

Limits of the extract that affect this section:

- Header rows are listed for the first 14 columns only (`+214 more` and similar). For the wide sheets the
  identity of each column block beyond column O is therefore not visible. The block-to-account mapping
  below was reconstructed from which columns each consuming sheet reads.
- Digits are masked, so `MASTER#` in row 2 of every block cannot be told apart (it is presumably
  `MASTER1`, `MASTER2`, ...). `M#` sheet names are likewise only distinguishable by their `S<nn>` id.
- For `S160` and `S161` the header labels to the right of column N are not shown (`+18 more`,
  `+17 more`). Their meaning is inferred from how other sheets use them.

---

## 1. How the wide daily sheets work (common pattern)

Applies to `S146`..`S151`, `S152`, `S153`, `S154`..`S159`.

**What a row is.** One row per business date. Column A holds the date. Rows 1 to 3 are header rows; data
starts in row 4 and the sheet is 69 rows deep (dates in A4:A69). In most of these sheets A4:A60 are typed
dates and A61:A69 are filled forward by formula:

```
A61..A69:  =WORKDAY(A60,1)
```

(`S146` has all 66 dates typed.) `WORKDAY` is used without a holiday list, so the pre-filled future dates
skip weekends only. Values are populated down to row 49 in the extract; rows 50 to 69 are dates waiting
for data. The sheets therefore hold only a rolling window of roughly three months of dates, not the full
history (inferred: the monthly account sheets hold hard-typed numbers above their live formula rows
1553..1629, which suggests older periods are frozen as values there).

**What a column block is.** One block per account sheet (the "Master" sheet `S67`, the `M#` sheets
`S68`..`S106`, the `~dbeeb5#` sheets `S107`..`S129`, the `~914e60#` sheets `S130`..`S143`). Each block has
the same three header rows:

| Header row | Content |
|---|---|
| r1 | a group label (`~aaf816` in the cash, lending-fee and futures-position sheets; `~ec2f1eFut` in the first columns of the P&L sheets) |
| r2 | the account label, `MASTER#` (digit masked) |
| r3 | the measure name; this is what repeats inside a block |

| Sheet family | Measures per block (r3) | Block width |
|---|---|---|
| `S146`..`S151` `Cash_~a377c3_<CCY>` | `LONG`, `SHORT` | 2 columns |
| `S152_LendingFee_ALL` | `Cash`, `CFD` | 2 columns |
| `S153_Fut_Pos` | `~3d8c24`, `~0abd3c`, `~32a5a0#`, `Margin` | 4 columns |
| `S154`..`S159` `Fut_CFD_PL_<CCY>` | `Realized PL`, `Unrealized PL` | 2 columns, in six sections (see 4.) |

**All values are typed/pasted numbers.** None of these sheets reads any other sheet (DEPENDENCIES:
"reads from: none"). They are pure landing areas for daily figures (inferred: pasted from the PMS /
prime-broker reports).

**How the account sheets read them.** Every account sheet has one live row per date (rows 1553..1629,
date in column B) and pulls its own block by a hard-coded column letter, matching on date:

```
S67_Master!X1553 (Long Market Value - JPY):
  =SUMIFS('S146_Cash_~a377c3_JPY'!$B:$B,'S146_Cash_~a377c3_JPY'!$A:$A,$B1553)
S67_Master!Y1553 (Short Market Value - JPY):
  =SUMIFS('S146_Cash_~a377c3_JPY'!$C:$C,'S146_Cash_~a377c3_JPY'!$A:$A,$B1553)
```

So the lookup key is (date, column letter). The account is not looked up by name: it is identified only
by the position of its block, and that position is typed into each account sheet's formulas. The same
block position is used across all six currency sheets of a family.

**Block positions actually used** (column letters; the same letters apply to the other currency sheets
`S147`..`S151` and `S155`..`S159`; checked for every sheet that reads them, the only exception being
`S74_M#`, see anomaly 5):

| Consuming sheet | `S146` cash-equity MV (Long/Short) | `S152` lending fee (Cash/CFD) | `S153` Margin | `S154` futures PL (Real./Unreal.) + CFD PL (Real./Unreal.) |
|---|---|---|---|---|
| `S67_Master` | B/C | B/C | E | B/C/CD/CE |
| `S68_M#` | D/E | D/E | I | D/E/CF/CG |
| `S69_M#` | F/G | F/G | M | F/G/CH/CI |
| `S70_M#` | H/I | H/I | Q | H/I/CJ/CK |
| `S71_M#` | J/K | J/K | U | J/K/CL/CM |
| `S72_M#` | L/M | L/M | Y | L/M/CN/CO |
| `S73_M#` | N/O | N/O | AC | N/O/CP/CQ |
| `S74_M#` | P/Q | P/Q | AG | P/Q/CR/CS |
| `S75_M#` | R/S | R/S | AK | R/S/CT/CU |
| `S76_M#` | T/U | T/U | AO | T/U/CV/CW |
| `S77_M#` | V/W | V/W | AS | V/W/CX/CY |
| `S78_M#` | X/Y | X/Y | AW | X/Y/CZ/DA |
| `S79_M#` | Z/AA | Z/AA | BA | Z/AA/DB/DC |
| `S80_M#` | AB/AC | AB/AC | BE | AB/AC/DD/DE |
| `S81_M#` | AD/AE | AD/AE | BI | AD/AE/DF/DG |
| `S82_M#` | AF/AG | AF/AG | BM | AF/AG/DH/DI |
| `S83_M#` | AH/AI | AH/AI | BQ | AH/AI/DJ/DK |
| `S84_M#` | AJ/AK | AJ/AK | BU | AJ/AK/DL/DM |
| `S85_M#` | AL/AM | AL/AM | BY | AL/AM/DN/DO |
| `S86_M#` | AN/AO | AN/AO | CC | AN/AO/DP/DQ |
| `S87_M#` | AP/AQ | AP/AQ | CG | AP/AQ/DR/DS |
| `S88_M#` | AR/AS | AR/AS | CK | AR/AS/DT/DU |
| `S89_M#` | AT/AU | AT/AU | CO | AT/AU/DV/DW |
| `S90_M#` | AV/AW | AV/AW | CS | AV/AW/DX/DY |
| `S91_M#` | AX/AY | AX/AY | CW | AX/AY/DZ/EA |
| `S92_M#` | AZ/BA | AZ/BA | DA | AZ/BA/EB/EC |
| `S93_M#` | BD/BE | BD/BE | DI | BD/BE/EF/EG |
| `S94_M#` | BF/BG | BF/BG | DM | BF/BG/EH/EI |
| `S95_M#` | BH/BI | BH/BI | DQ | BH/BI/EJ/EK |
| `S96_M#` | BJ/BK | BJ/BK | DU | BJ/BK/EL/EM |
| `S97_M#` | BL/BM | BL/BM | DM | BL/BM/EN/EO |
| `S98_M#` | BN/BO | BN/BO | DM | BN/BO/EP/EQ |
| `S99_M#` | BP/BQ | BP/BQ | DM | BP/BQ/ER/ES |
| `S100_M#` | BR/BS | BR/BS | EK | BR/BS/ET/EU |
| `S101_M#` | BT/BU | BT/BU | EO | BT/BU/EV/EW |
| `S102_M#` | BV/BW | BV/BW | ES | BV/BW/EX/EY |
| `S103_M#` | BX/BY | BX/BY | EW | BX/BY/EZ/FA |
| `S104_M#` | BZ/CA | BZ/CA | FA | BZ/CA/FB/FC |
| `S105_M#` | CB/CC | CB/CC | FE | CB/CC/FD/FE |
| `S106_M#` | CB/CC | CB/CC | FE | CB/CC/FD/FE |
| `S107_~dbeeb5#` | CD/CE | CD/CE | FI | FF/FG/IH/II |
| `S108_~dbeeb5#` | CF/CG | CF/CG | FM | FH/FI/IJ/IK |
| `S109_~dbeeb5#` | CH/CI | CH/CI | FQ | FJ/FK/IL/IM |
| `S110_~dbeeb5#` | CJ/CK | CJ/CK | FU | FL/FM/IN/IO |
| `S111_~dbeeb5#` | CL/CM | CL/CM | FY | FN/FO/IP/IQ |
| `S112_~dbeeb5#` | CN/CO | CN/CO | GC | FP/FQ/IR/IS |
| `S113_~dbeeb5#` | CR/CS | CR/CS | GK | FT/FU/IV/IW |
| `S114_~dbeeb5#` | CT/CU | CT/CU | GO | FV/FW/IX/IY |
| `S115_~dbeeb5#` | CV/CW | CV/CW | GS | FX/FY/IZ/JA |
| `S116_~dbeeb5#` | CX/CY | CX/CY | GW | FZ/GA/JB/JC |
| `S117_~dbeeb5#` | DB/DC | DB/DC | HE | GA/GD/JF/JG |
| `S118_~dbeeb5#` | DD/DE | DD/DE | HI | GF/GG/JH/JI |
| `S119_~dbeeb5#` | DF/DG | DF/DG | HM | GH/GI/JJ/JK |
| `S120_~dbeeb5#` | DH/DI | DH/DI | HQ | GJ/GK/JL/JM |
| `S121_~dbeeb5#` | DL/DM | DL/DM | HY | GN/GO/JP/JQ |
| `S122_~dbeeb5#` | DN/DO | DN/DO | IC | GP/GQ/JR/JS |
| `S123_~dbeeb5#` | DR/DS | DR/DS | IK | GT/GU/JV/JW |
| `S124_~dbeeb5#` | DT/DU | DT/DU | IO | GV/GW/JX/JY |
| `S125_~dbeeb5#` | DV/DW | DV/DW | IS | GX/GY/JZ/KA |
| `S126_~dbeeb5#` | ED/EE | ED/EE | JI | HF/HG/KH/KI |
| `S127_~dbeeb5#` | EF/EG | EF/EG | HY/JM | HH/HI/KJ/KK |
| `S128_~dbeeb5#` | EH/EI | EH/EI | JQ | HJ/HK/KL/KM |
| `S129_~dbeeb5#` | EJ/EK | EJ/EK | JU | HL/HM/KN/KO |
| `S130_~914e60#` | FF/FG | FF/FG | LM | LJ/LK/OL/OM |
| `S131_~914e60#` | FJ/FK | FJ/FK | LU | LN/LO/OP/OQ |
| `S132_~914e60#` | FN/FO | FN/FO | MC | LR/LS/OT/OU |
| `S133_~914e60#` | FR/FS | FR/FS | MK | LV/LW/OX/OY |
| `S134_~914e60#` | FV/FW | FV/FW | MS | LZ/MA/PB/PC |
| `S135_~914e60#` | GF/GG | GF/GG | NM | MJ/MK/PL/PM |
| `S136_~914e60#` | GJ/GK | GJ/GK | NU | MN/MO/PP/PQ |
| `S137_~914e60#` | GP/GQ | GR/GS | OK | MV/MW/PX/PY |
| `S138_~914e60#` | GR/GS | HD/HE | PI | NH/NI/QJ/QK |
| `S139_~914e60#` | GT/GU | HF/HG | PM | NJ/NK/QL/QM |
| `S140_~914e60#` | GV/GW | HH/HI | PQ | NL/NM/QN/QO |
| `S141_~914e60#` | HB/HC | HN/HO | QC | NR/NS/QT/QU |
| `S142_~914e60#` | HL/HM | HX/HY | QW | OB/OC/RD/RE |
| `S143_~914e60#` | HR/HS | ID/IE | RI | OH/OI/RJ/RK |

Structure visible in that table:

- Three account families occupy three consecutive column ranges. In the two-column sheets
  (`S146`..`S152`): `~ec2f1e` family (`S67`..`S106`) B..CC (40 blocks), `~dbeeb5` family CD..FE (40 blocks),
  `~914e60` family from FF onward.
- `S153_Fut_Pos` uses the same order with 4-column blocks: B..FE, FF..LI, LJ onward. Only the 4th column
  of each block (`Margin`) is read by any other sheet.
- Blocks exist that no sheet reads (for example BB/BC in the first family; CP/CQ, CZ/DA, DJ/DK, DP/DQ,
  DX..EC in the second). In the third family only every second block is read (FF, FJ, FN, ...).
  (Inferred: closed accounts or sub-accounts that are kept for layout stability.)

**Anomalies found in the column mapping** (these are in the consuming sheets, but they matter for any
rebuild because they show the positional lookup has already drifted):

1. `S105_M#` and `S106_M#` read exactly the same blocks in every wide sheet (CB/CC, `Fut_Pos` FE,
   P&L CB/CC and FD/FE). `S106` has very few constants and looks like a template copy of `S105`.
2. `S97_M#`, `S98_M#` and `S99_M#` read `S153_Fut_Pos` column DM, which is the Margin column of the
   `S94_M#` block. By the block pattern they should read DY, EC and EG.
3. `S117_~dbeeb5#` reads futures P&L columns GD and GA in `S154`; GA is the Unrealized column of the
   `S116` block. By the pattern it should read GD and GE.
4. `S127_~dbeeb5#` adds `S153_Fut_Pos` column HY (the `S121` block) to its own column JM, and counts JM
   twice:
   ```
   AV1576..AV1629: =(SUMIF('S153_Fut_Pos'!A:A,B1576,'S153_Fut_Pos'!HY:HY))+((SUMIF(...JM:JM))+(SUMIF(...JM:JM)))
   ```
5. `S74_M#` reads extra, differently placed columns in `S157` (AUD: AQ, BL, EH/EI, FC/FD) and `S158`
   (SGD: V, DM/DN) in addition to its own P/Q block.
6. The third family is laid out differently between sheets: `S146`..`S151` end at column HU (34 blocks
   after FF) while `S152_LendingFee_ALL` ends at IG (40 blocks). From `S137` onward the same account sits
   at different letters in the two sheets (e.g. `S138`: GR/GS in cash, HD/HE in lending fee).
7. In `S67_Master` the HKD cash-equity lookups match the date against column G or W of the Master sheet
   instead of column B (`...'S147_Cash_~a377c3_HKD'!A:A,G1553`, `...'S156_Fut_CFD_PL_HKD'!$A:$A,W1553`).
   This looks like a relative reference that slipped when columns were copied.

**Manual adjustments inside the pasted data.** A small number of cells are formulas of the form
"pasted number plus a typed correction", almost all on row 25 (one specific date), for example:

```
S146!F25:   =(<num>)+<num>
S154!GT20:  =<num>+<num>
S155!ET22:  =-<num>
```

Counts: `S146` 5 cells; `S154` 21 cells; `S155` 40 cells; `S156` 27 cells. In `S155`/`S156` a few columns
(CH, EL, ET, EZ, FB, FC) carry corrections on many dates (rows 12 to 43). The reason for each correction
is not recorded in the sheet.

---

## 2. `S146`..`S151` `Cash_~a377c3_<CCY>` (JPY, HKD, USD, AUD, SGD, KRW)

Representative read in full: `S146` (JPY). Checked: `S150` (SGD), same layout (229 columns, A1:HU69);
only difference is that `S150` fills A61:A69 with `WORKDAY` and has no adjustment cells.

1. **Purpose.** Daily long and short market value of cash equities per account, in the local currency of
   the sheet (inferred from the consuming column labels `Long Market Value - JPY` / `Short Market Value -
   JPY` under the group heading `Cash Equity` in `S67_Master`). Despite the name, these sheets are not
   cash balances; "Cash" here means cash equity as opposed to CFD.
2. **Layout.** Row = date (A). Columns B..HU = 114 blocks of `LONG`, `SHORT`.
3. **Inputs.** Everything is typed/pasted. No sheet references.
4. **Calculations.** None, apart from the five row-25 adjustment cells in `S146` (F25, BJ25, BT25, BV25,
   BX25).
5. **Outputs.** Read by date and block position by `S67`..`S143` (JPY: all 77 account sheets; HKD and USD:
   27 sheets each; AUD and SGD: 20 each; KRW: 6) and by `S03_#_~8369ba_~8b42ac~f6f3b5` (column B, the
   Master block).
6. **Open questions.**
   - What is `~a377c3` (the system or broker the figures come from) and which report is pasted here?
   - Is SHORT stored as a negative number or as a positive magnitude?
   - Are the foreign-currency sheets in local currency (converted later in the account sheet) as assumed?

## 3. `S152_LendingFee_ALL`

1. **Purpose.** Daily stock-lending (borrow) fee per account, split into the fee on cash-equity shorts
   (`Cash`) and the fee on CFD positions (`CFD`). This is NAV component (2), "estimated stock lending
   fees".
2. **Layout.** Row = date. Columns B..IG = 120 blocks of `Cash`, `CFD` (241 columns).
3. **Inputs.** All typed/pasted. No sheet references. Currency is not stated on the sheet; the consuming
   columns sit in the JPY part of the account sheets (inferred JPY).
4. **Calculations.** None.
5. **Outputs.** All 77 account sheets:
   ```
   S67_Master!Z1553  (Lending Fee *):  =SUMIFS('S152_LendingFee_ALL'!$B:$B,'S152_LendingFee_ALL'!$A:$A,$B1553)
   S67_Master!AD1553 (Lending Fee, CFD group): =SUMIFS('S152_LendingFee_ALL'!$C:$C,'S152_LendingFee_ALL'!$A:$A,$B1553)
   ```
   One manual override sits in the consumer: `S67_Master!Z1574` and `AD1574` add a hard-coded constant to
   the looked-up fee.
6. **Open questions.** Is the value a daily accrual or a month-to-date figure (the Master sheet has a
   separate `Cum.Lending Fee` column)? Who produces the estimate and from which report?

## 4. `S153_Fut_Pos`

1. **Purpose.** Daily futures position data per account, ending in the required margin. NAV component (3).
2. **Layout.** Row = date. 4-column blocks: `~3d8c24`, `~0abd3c`, `~32a5a0#`, `Margin`. Sheet is 563
   columns wide (to UQ). Cell A1 holds the text `Cash_~bf6a40_JPY!A#` (a note, not a formula).
3. **Inputs.** All typed/pasted.
4. **Calculations.** None.
5. **Outputs.** Only the `Margin` column of each block is consumed:
   ```
   S67_Master!AQ1553 (Required Margin - JPY): =SUMIFS('S153_Fut_Pos'!$E:$E,'S153_Fut_Pos'!$A:$A,$B1553)
   ```
6. **Open questions.**
   - What are `~3d8c24`, `~0abd3c` and `~32a5a0#`, and are they needed anywhere (nothing reads them)?
   - The last block read is at RI, but the sheet continues to UQ. What is in RJ..UQ?
   - Is `Margin` in JPY for every account?
   - See anomalies 2 and 4 in section 1.

## 5. `S154`..`S159` `Fut_CFD_PL_<CCY>` (JPY, USD, HKD, AUD, SGD, KRW)

Representative read in full: `S154` (JPY). Checked `S155` (USD) and `S156` (HKD): identical layout (481
columns; `S154` has one extra trailing column), A1 note names the matching currency
(`Cash_~bf6a40_USD!A#`, `Cash_~bf6a40_HKD!A#`); they differ only in which cells carry manual corrections.

1. **Purpose.** Daily realized and unrealized P&L per account for futures and for CFDs, by currency. NAV
   component (4), the in-house futures/CFD P&L (inferred: produced from the PMS trade file outside this
   workbook and pasted in).
2. **Layout.** Row = date. Each block is `Realized PL`, `Unrealized PL`. Six sections of 40 blocks
   (80 columns) each, reconstructed from the consumers:

   | Columns | Section |
   |---|---|
   | B..CC | futures P&L, `~ec2f1e` family (`S67`..`S106`); r1 label `~ec2f1eFut` |
   | CD..FE | CFD P&L, `~ec2f1e` family |
   | FF..IG | futures P&L, `~dbeeb5` family (`S107`..`S129`) |
   | IH..LI | CFD P&L, `~dbeeb5` family |
   | LJ..OK | futures P&L, `~914e60` family (`S130`..`S143`) |
   | OL..RM | CFD P&L, `~914e60` family |

   Within a family the CFD block is always 80 columns to the right of the futures block.
3. **Inputs.** All typed/pasted, plus the manual correction cells listed in section 1.
4. **Calculations.** None on the sheet.
5. **Outputs.**
   ```
   S67_Master!AK1553 (Fut Realized PL - JPY):   =SUMIFS('S154_Fut_CFD_PL_JPY'!$B:$B, 'S154_Fut_CFD_PL_JPY'!$A:$A,$B1553)
   S67_Master!AL1553 (Fut Unrealized PL - JPY): =SUMIFS('S154_Fut_CFD_PL_JPY'!$C:$C, ...)
   S67_Master!AB1553 (CFD Realized PL - JPY):   =SUMIFS('S154_Fut_CFD_PL_JPY'!$CD:$CD, ...)
   S67_Master!AC1553 (CFD Unrealized PL - JPY): =SUMIFS('S154_Fut_CFD_PL_JPY'!$CE:$CE, ...)
   ```
   Also read by `S02_~b0573b_Reporting`, which takes the CFD Unrealized column of every account for one
   date and converts to JPY with the `S145` rate:
   ```
   S02!O20..O57: =SUMIF('S154_Fut_CFD_PL_JPY'!A:A,$F$2,'S154_Fut_CFD_PL_JPY'!CE:CE)   (last: FE)
   S02!V20..V57: =$O$2*SUMIF('S155_Fut_CFD_PL_USD'!A:A,$F$2,'S155_Fut_CFD_PL_USD'!CE:CE)
   ```
   and by `S03_#_~8369ba_~8b42ac~f6f3b5` (date column only). Number of account sheets reading each
   currency: JPY 77, USD 27, HKD 26, AUD 20, SGD 20, KRW 6.
6. **Open questions.**
   - Is Realized PL a daily amount and Unrealized PL a closing balance (stock), or are both daily changes?
   - What do the manual corrections on row 25 and in columns CH, EL, ET, EZ, FB, FC of `S155`/`S156`
     represent (broker differences, late trades)? They should become explicit adjustment records.
   - What is the single extra column RN in `S154`?

## 6. `S160_TradeFile_ALL`

1. **Purpose.** The PMS trade file: one row per trade/allocation (68,456 rows), with three helper key
   columns added on the left. Source for cash-equity buy/sell amounts and for commissions. NAV component
   (5), cash trades.
2. **Layout.** Row = one trade. Row 1 = headers.

   | Col | Header (masked) | Type | Notes |
   |---|---|---|---|
   | A | `key for fut` | formula | date serial + `_` + security class + `_` + portfolio code |
   | B | `key for cash ~a377c3` | formula | key A + buy/sell flag |
   | C | `Month` | formula | yyyymm + broker code |
   | D | `~65e893 Type` | text, 2 values | e.g. `~302178` |
   | E | `~36edc1 ~5b2b10 Reference` | text | trade reference |
   | F | `~a00045 Portfolio Code` | text, 45 values | e.g. `~296398#`, `~914e60#`, `~296398_~dbeeb5_Margin#` |
   | G | `~65e893 Status` | text, 4 values | e.g. `NEW` |
   | H | `Security Code ID` | text, 4 values | e.g. `I` |
   | I | `Security Code` | text (47 stored as numbers) | |
   | J | `Name of ~22fd4a` | text | security name |
   | K | `Security Class` | text, 5 values | `E` seen; `F` and `O`/`o` used in keys (inferred equity / future / option) |
   | L | `Buy/Sell ~b1834d` | text, 3 values | `B` seen (`S` implied by consumer keys) |
   | M | `Long/Short ~b1834d` | text, 3 values | `L`, `S` |
   | N | `Trade Date` | number | yyyymmdd as a number, not a date |
   | O | header not shown | number | |
   | P | header not shown | text, 10 values | currency (`JPY`, ...); used as trade currency for equities |
   | Q, R, S | not shown | number | (inferred quantity / price / gross amount; not used by any formula) |
   | T | not shown | number | commission (inferred: summed by `S144` "Sum Commissions" and by the account sheets' `Commission - JPY`) |
   | U, V | not shown | number | not used |
   | W | not shown | number, 58,482 filled | amount summed into `Buy - <CCY>` / `Sell - <CCY>` (inferred net settlement amount) |
   | X, Y | header only | empty | |
   | Z | not shown | number | not used |
   | AA | not shown | text, 22 values | broker code (matches `S144` column B, e.g. `~b306ad#`) |
   | AB, AC | header only | empty | |
   | AD | not shown | text, 10 values | a second currency column; used as the currency filter for futures/options commission |
   | AE | header only | empty | |
   | AF | not shown | number, 58,651 filled | not used by other sheets |
   | AG..AI | no header | ad hoc | manual workings, see below |

3. **Inputs.** D..AF are pasted from the trade file. No other sheet is read.
4. **Calculations.**
   - A, "key for fut": trade date converted to an Excel date serial, joined to class and portfolio.
     ```
     A2: =+DATE(MID(N2,1,4),MID(N2,5,2),MID(N2,7,2))&"_"&K2&"_"&F2
     ```
   - B, "key for cash": adds the buy/sell letter.
     ```
     B2: =A2&L2
     ```
   - C, "Month": yyyymm as a number joined to the broker code.
     ```
     C2: =+MID(N2,1,6)*1&AA2
     ```
   - Ad hoc cells on the right, not part of the file: `AH3447:AH3450` typed numbers with
     `AI3447..AI3450 =W3447+AH3447`; `AH56324 =-AF56324+AF56325`; `AH65995 =AF65995-AG65995` with a typed
     value in `AG65995`. Nothing reads AG..AI, so these are checks or notes, but they sit in the data area.
   - Fragile: the keys are text built from a date serial; the consumers rebuild the same text from their
     own date cell. The defined name `TradeFile_ALL!_~c738ebDatabase` covers A1:AI67478, which is shorter
     than the current data (68,457 rows), so any filter/database function using that name would miss the
     last rows. The key-matching is case-insensitive in Excel (`_o_` and `_O_` are both used by consumers);
     a database rebuild must keep that behaviour.
5. **Outputs.**
   - Account sheets, cash-equity buys and sells per date and currency (the `B`/`S` letter is taken from
     the first letter of the column header in row 2):
     ```
     S67_Master!V1553 (Buy - JPY):
       =SUMIFS('S160_TradeFile_ALL'!$W:$W,'S160_TradeFile_ALL'!$B:$B,$B1553&"_E_~296398"&MID($V$2,1,1),'S160_TradeFile_ALL'!$P:$P,"JPY")
     ```
   - Account sheets, futures and options commission (sign flipped):
     ```
     S67_Master!AM1553 (Commission - JPY):
       =-SUMIFS('S160_TradeFile_ALL'!$T:$T,'S160_TradeFile_ALL'!$A:$A,$B1553&"_F_~296398")
        -SUMIFS('S160_TradeFile_ALL'!$T:$T,'S160_TradeFile_ALL'!$A:$A,$B1553&"_o_~296398")
     ```
     Foreign-currency versions add `'S160_TradeFile_ALL'!$AD:$AD,"USD"` (or `"HKD"`).
   - The portfolio code typed into each account sheet is the join to the trade file:
     `~296398` (Master), `~296398#` (`M#` sheets), `~296398_~dbeeb5_Margin#` (`~dbeeb5#` sheets),
     `~914e60#` (`~914e60#` sheets). This is the only place where an account sheet is tied to an
     identifier rather than to a column position.
   - `S144_Commission` (columns T, AA, N, P, F).
6. **Open questions.**
   - Please confirm the headers of O..AF, in particular T (commission), W (amount) and the difference
     between the two currency columns P and AD.
   - Does the file contain cancel/amend rows (`Status` has 4 values) and, if so, are they netted before
     pasting? No formula filters on Status.
   - Is the sheet cleared each year, or appended indefinitely?
   - Only security class `E` uses column W; where do CFD trades (if in the file) get used?

## 7. `S144_Commission`

1. **Purpose.** Commission analysis by broker for a chosen date range: total commission per broker in
   local currency, less a part attributed to `~318ff3` (m# and m#), converted to JPY at the period-average
   FX rate, then each broker group's share of the total compared with a target share. Nothing in the
   workbook reads this sheet (USED BY: none), so it is a side report and not part of the NAV chain.
2. **Layout.** Five stacked steps; columns E..J are the currencies JPY, USD, HKD, SGD, AUD, KRW.

   | Rows | Step (title as shown) | Row is |
   |---|---|---|
   | 4..24 | `Step # - Sum Commissions` (Local) | broker code (A name, B code, C from, D to) |
   | 30..50 | `Step # - sum ~318ff3 (m# and m#)` | same brokers (A..D copied from rows 4..24 by `=A4`) |
   | 56 | `Step # - Average FX Rate` | one row, C/D = from/to as yyyymmdd numbers |
   | 62..82 | `Step # -Sum Local and ~888267 ~318ff3, then ~26afdf FX` (Base) | same brokers, K = total |
   | 88..104 | `Step # - ~0d93ae Commissions` | 17 broker groups: Total, Actual %, `~56b841 %`, Diff % |

3. **Inputs.** Typed: broker name and code (A4:B24), from/to dates (C4:D24, C56:D56, yyyymmdd numbers),
   the target percentages D88:D104, and `E56` (JPY rate, a typed number, presumably 1). Read:
   `S160_TradeFile_ALL` (commission T, broker AA, trade date N, currency P, portfolio F) and
   `S145_USD-JPY`.
4. **Calculations.**
   - Step 1, commission per broker and currency in the date range:
     ```
     E4: =SUMIFS('S160_TradeFile_ALL'!$T:$T,'S160_TradeFile_ALL'!$AA:$AA,$B4,
                 'S160_TradeFile_ALL'!$N:$N,">="&$C4,'S160_TradeFile_ALL'!$N:$N,"<="&$D4,
                 'S160_TradeFile_ALL'!$P:$P,E$3)
     ```
   - Step 2, the same sum restricted to a hard-coded list of portfolio codes, one `SUMIFS` per code added
     together (`'S160_TradeFile_ALL'!$F:$F,"~296398#"`, `"~914e60#"`, ...). The formula is truncated in
     the extract, so the full list of portfolio codes is not visible.
   - Step 3, period-average rates to JPY:
     ```
     F56 (USD): =AVERAGEIFS('S145_USD-JPY'!$B:$B,'S145_USD-JPY'!$A:$A,">="&DATE(INT($C56/10000),MOD(INT($C56/100),100),MOD($C56,100)),'S145_USD-JPY'!$A:$A,"<="&DATE(...$D56...))
     G56 (HKD): =$F56/AVERAGEIFS('S145_USD-JPY'!$D:$D, ...)
     H56 (SGD): =AVERAGEIFS('S145_USD-JPY'!$J:$J, ...)
     I56 (AUD): =$F56/AVERAGEIFS('S145_USD-JPY'!$H:$H, ...)
     J56 (KRW): =AVERAGEIFS('S145_USD-JPY'!$L:$L, ...)
     ```
   - Step 4, JPY equivalent net of the step-2 amount: `E62: =(E4-E30)*E$56`; `K62: =SUM(E62:J62)`.
   - Step 5, by broker group: `B88: =SUMIFS($K$62:$K$82,$A$62:$A$82,$A88)`;
     `C88: =$B88/SUM($B$88:$B$104)`; `E88: =$C88-$D88`.
5. **Outputs.** None consumed by other sheets.
6. **Open questions.** What is `~318ff3` (the excluded portion) and which portfolios does step 2 list?
   What is the target percentage `~56b841 %` (a broker-vote / budget allocation)? Is this sheet needed in
   the rebuilt system or is it a separate broker review report?

## 8. `S145_USD-JPY` (FX rate table)

1. **Purpose.** Daily FX reference rates used across the workbook. Despite the name it holds six rate
   series, not only USD/JPY.
2. **Layout.** One row per date (rows 2..6196). Pairs of columns: rate, then source note.

   | Col | Header | Quotation (inferred from how consumers use it) | How filled |
   |---|---|---|---|
   | A | `Date` | | typed to row 6001, except A5698..A5858 `=+'S59_~cd7c04'!B1249` (dates taken from `S59`); A6002..A6196 `=WORKDAY($A6001,1)` |
   | B | `SPOT - USD` | JPY per USD | typed; B5726..B5728 are `=<num>`; B5745..B6196 (151 cells) `=B5744` style carry-forward of the previous row |
   | C | `Source - USD` | text note | typed (8 distinct texts) |
   | D | `SPOT - HKD` | HKD per USD (consumers compute JPY per HKD as B/D) | typed from row 5719; D5745..D6196 carry-forward `=D5744` |
   | E | `Source - HKD` | text | |
   | F | `SPOT - ~ec2f1e_Fut` | a separate USD rate for the futures account | typed r5711..r5997; from F5998 `=B5998` (same as spot) |
   | G | `Source - ~ec2f1e_Fut` | text | `=C5759` style copies; a few old cells `=+F1986-B1986` (difference check) |
   | H | `SPOT - AUD` | AUD per USD (consumers compute B/H) | typed r5821..r6047; H6023..H6024 `=1/<num>`; H6048.. carry-forward |
   | I | `Source - AUD` | text | |
   | J | `SPOT - SGD` | JPY per SGD | formula with a hard-coded constant per row: `=B5941/<num>` (78 distinct constants) |
   | K | `Source - SGD` | text | |
   | L | `SPOT - KRW` | JPY per KRW | `=B5941/<num>` (89 distinct constants) |
   | M | `Source - KRW` | text | |

3. **Inputs.** Rates are typed by hand (source noted in the next column). `S59_~cd7c04` supplies some
   dates in column A.
4. **Calculations / fragile points.**
   - SGD and KRW rates embed the cross rate as a hidden constant inside each row's formula
     (`=B5941/<num>`); the USD/SGD and USD/KRW inputs are not stored anywhere as data.
   - Carry-forward formulas (`=B5744`) mean a date with no typed rate silently shows the previous rate.
     Future dates created by `WORKDAY` therefore already show a rate.
   - `S59` reads `S145` and `S145` column A reads `S59` (dates only), a two-way dependency.
   - Quotation direction differs by column (B, J, L are JPY per unit; D, H are units per USD).
   - Coverage differs by currency: HKD only from row 5719, AUD from 5821, SGD/KRW from 5941.
5. **Outputs.** The most widely used sheet in this group (52 consumers): account sheets
   (`AY: =INDEX('S145_USD-JPY'!B:B,MATCH(B1553,'S145_USD-JPY'!A:A,0))`,
   `BT: =$AY1553/INDEX('S145_USD-JPY'!D:D,MATCH(...))`), `S02`, `S03`, `S16`, `S18`, `S21`..`S25`,
   `S54`..`S56`, `S58`, `S59`, `S60`..`S65`, `S144`, share-class sheets `S176`..`S179`, `S183`. Lookup key
   is always the date in column A.
6. **Open questions.** What is the official rate source and fixing time, and is the `~ec2f1e_Fut` rate
   still different from spot (since row 5998 it simply copies spot)? Should SGD/KRW/AUD/HKD be stored as
   direct rates against USD rather than derived?

## 9. `S161_~b80a09 ~515a4d`

1. **Purpose.** Listing of FX transactions (rows show `F/X FORWARD, ...` descriptions) per fund account
   from an external statement (inferred: custodian / prime-broker cash transaction report; column Y holds
   a source file name of the form `..._Custody_Trade_..._`). Used to pick up FX conversion amounts per
   account and date.
2. **Layout.** One row per transaction leg (720 data rows; formulas in A pre-filled to row 2293).

   | Col | Header | Type |
   |---|---|---|
   | A | `Sheet` | formula: target account sheet name |
   | B | `Date` | date |
   | C | `~11e93c` | text (2 values; management entity name) |
   | D | `Fund` | text, 13 values (e.g. `... MASTER FUND NO#`, `ABS RETURN M FUND NO #`) |
   | E | `Base Currency` | text |
   | F | `Currency` | text, 7 values (currency long name) |
   | G | `Opening Balance` | number |
   | H | `Trade/~ac92b4Trade/FX ~b80a09` | text (transaction type) |
   | I | `Product Description` | text, 7 values (the other currency's long name) |
   | J | `ProductID` | text (ISO code: JPY, USD, SGD, HKD, ...) |
   | K | `TradeDate` | mixed: 250 dates, 471 texts |
   | L | `SettleDate` | mostly text (`#/#/#`) |
   | M | `~81c466` | text `BUY` / `SELL` (only 26 rows filled) |
   | N | `AccountType` | number |
   | O, P, R, S, U, X | not shown | numbers |
   | T | not shown | text, e.g. `~bcb17a FX -~9b4dd3 JPY` |
   | W | not shown | text, account label `Master#` |
   | Y | not shown | text, source file name |

3. **Inputs.** B..Y pasted. No sheet references.
4. **Calculations.** Column A derives the account sheet name from the fund name:
   ```
   A2: ="M" & TRIM(MID(D2,SEARCH(" NO",D2)+3,10))
   ```
   1,572 of the 2,292 formula cells return an error: the pre-filled empty rows below row 721, and
   (inferred) any fund name without " NO" such as the plain Master fund. Dates in K/L are stored
   inconsistently (text and date mixed), so only column B is a reliable date.
5. **Outputs.** 23 account sheets (`S67`, and the `M#` sheets that hold foreign currency) sum column S by
   sheet name, currency pair and date:
   ```
   S67_Master!BM1553 (~17e9ce Adj - JPY):
     =SUMIFS('S161_~b80a09 ~515a4d'!$S:$S,'S161_~b80a09 ~515a4d'!$A:$A,"M#",
             'S161_~b80a09 ~515a4d'!$F:$F,"~40472b ~c43593",'S161_~b80a09 ~515a4d'!$I:$I,"U S ~5dcd42",
             'S161_~b80a09 ~515a4d'!$B:$B,$B1553)
   ```
   The `M#` sheets also read column J. The match is on the currency long name as text.
6. **Open questions.** What is column S (inferred: the cash amount of the leg)? `S67_Master` filters on a
   sheet name `"M#"` although the Master fund name has no " NO" suffix; which rows does it intend to
   pick up? What is the source report and is it the same one as `S12`?

## 10. `S12_Cash Balance`

1. **Purpose.** Pasted cash balance statement per account and currency for one date (start-of-day and
   end-of-day balances with movements), used only for the cash reconciliation in `S06`..`S11`.
2. **Layout.** One row per account x currency (about 123 data rows in the extract, used range to row 405).
   The paste consists of several stacked report sections, each with its own header row (rows 1, 43, 77,
   112, 150).

   | Col | Header (section 1) |
   |---|---|
   | A | `acct` (label such as `Master#`) |
   | B | `~11e93c` (entity name) |
   | C | `Fund` (fund/account long name; reconciliation key) |
   | D | `Base Currency` |
   | E | `Currency` (long name; reconciliation key) |
   | F | `Beginning Balance` |
   | G | `Total ~588b7e` |
   | H | `Total ~14496d` |
   | I | `Total ~ac92b4 Trade ~501d94` |
   | J | `Total ~ac92b4 Trade ~3d8682` |
   | K | `Ending Balance` |
   | L | `Net Change` |

   The section starting at row 43 has two extra columns, so its layout is shifted: K = `Swap Realized
   Profit`, L = `Swap Realized Loss`, M = `Ending Balance`, N = `Net Change`, O = `acct_no`.
3. **Inputs.** Everything is pasted. One formula: `O1 ='S06_Cash_~bf6a40_JPY'!D2` (shows the EOD date
   being reconciled; it does not drive the data).
4. **Calculations.** None.
5. **Outputs.** `S06`..`S11` read F (beginning) and K (ending) by fund name + currency name; `S06` also
   reads M for the accounts that sit in the shifted section.
6. **Open questions.** The sheet stores only one date, so reconciliation history is not kept; is that
   acceptable? Which report is this, and why do some rows (7, 8) have only the `acct` label?

## 11. `S06`..`S11` `Cash_~bf6a40_<CCY>` (cash reconciliation, one sheet per currency)

Representatives: `S06` (JPY) and `S07` (USD). `S08`..`S11` (HKD, SGD, KRW, AUD) follow the `S07` layout
(not read in full; per DEPENDENCIES they read the same sheets as `S07`, and `S09`..`S11` additionally read
`S82`).

1. **Purpose.** Daily reconciliation of the cash balance held in the workbook for each account against
   the external cash statement in `S12`, at start of day (SOD) and end of day (EOD), with totals by
   account family. NAV component (1), cash positions per currency. These sheets are checks: USED BY shows
   only `S06` being read (by `S07`..`S12`, for the date).
2. **Layout.** Repeating 5-row block per account, in columns A..D:

   | Row in block | A | B | C (SOD) | D (EOD) |
   |---|---|---|---|---|
   | 1 | account sheet label (`No#` in `S06`; sheet name such as `Master`, `M#`, `~914e60#` in `S07`) | | `SOD` | `EOD` |
   | 2 | (`S07`: column number, formula) | `~ecfd13` | workbook balance | workbook balance |
   | 3 | fund name as in `S12` column C | family label (`~ec2f1e`, `~dbeeb5` or `~914e60`) | statement beginning balance | statement ending balance |
   | 4 | currency long name as in `S12` column E | `Difference` | row 3 - row 2 | row 3 - row 2 |

   `S06` has about 73 blocks (Master, the `M#` sheets, the `~dbeeb5#` sheets); `S07` has 19.
   Header cells: `C2` = SOD date (typed in `S06`; `S07!C2 ='S06_Cash_~bf6a40_JPY'!C2`), `D2` = next
   business date. Columns H..M hold summary boxes and free-form notes; `S06` column V is a named table of
   89 dates (`~b1351b_~2c38e9_~f5ea14`, V3:V92; inferred holiday or dealing-date list).
3. **Inputs.** Typed: `S06!C2` (the date), fund/currency names in column A, notes and a few numbers in
   G..M. Read: `S12_Cash Balance` (F, K, M by fund + currency), `S67_Master` and each account sheet (by
   date), `S59_~cd7c04` (next date), `S16_PL_#!G1`, `S18_Performance!R3`.
4. **Calculations.**
   - EOD date = the date after the SOD date in the `S59` calendar:
     ```
     D2: =INDEX('S59_~cd7c04'!$B:$B,MATCH($C$2,'S59_~cd7c04'!$B:$B,0)+1)
     ```
   - Workbook balance, `S06` (JPY): hard-wired per account sheet, column T of the account sheet
     (`Cash Balance *`), one formula per block:
     ```
     C5:  =INDEX('S67_Master'!$T:$T, MATCH(C$2, 'S67_Master'!$B:$B, 0))
     C10: =+VLOOKUP(C$2,'S68_M#'!$B:$T,19,FALSE)        (C15 -> S69, C20 -> S70, ... one per sheet)
     ```
   - Workbook balance, `S07` (USD) and the other currencies: generic, the sheet name is taken from
     column A and the column is found by header text:
     ```
     A5: =MATCH("Cash - USD",INDIRECT("'"&A4&"'!#:#"),0)
     C5: =INDEX(INDIRECT("'"&A4&"'!$A:$~a6e50f"), MATCH(C$2, INDIRECT("'"&A4&"'!$B:$B"), 0), A5)
     ```
   - Statement balance (array-style match on two text keys; returns 0 if not found):
     ```
     C6: =IFERROR(INDEX('S12_Cash Balance'!$F:$F, MATCH(1, ('S12_Cash Balance'!$C:$C=$A6)*('S12_Cash Balance'!$E:$E=$A7), 0)),0)
     D6: same with 'S12_Cash Balance'!$K:$K   (D195..D307 in S06 use $M:$M, the shifted section)
     ```
   - Difference: `C7: =+C6-C5`. `E5: =D5/100000000` (EOD balance in units of 100 million).
   - Totals: `I15: =SUMIFS($C:$C,$B:$B,"Difference")` (SOD), `J15` same for EOD; by family
     `I19..I21: =SUM(FILTER(C$2:C$421, ($B$2:$B$421="Difference") * ($B$1:$B$420=$H19)))` (the family label
     is read from the row above each Difference row); `K19: =J19-I19` (change in difference over the day).
   - Summary box (`S06!J5..J10`), values picked from the Master sheet and `S59` by row and column number:
     ```
     K2: =+MATCH(D2,'S67_Master'!B:B,0)
     J5: =+INDIRECT(ADDRESS(K$2,60,1,1,"Master"))      (Master Fund (JPY))
     J6: =+INDIRECT(ADDRESS(K$2,18,1,1,"~cd7c04"))     (~cd7c04 Fund (JPY))
     J7: =+INDIRECT(ADDRESS(K$2,9,1,1,"~cd7c04"))      (FX Forward PL (JPY))
     J8: ... column 24 (~cd7c04 Fund (USD));  J9: ... column 11 (Margin Account (JPY))
     J10: =SUM(J5:J9);   K10: =+J10/'S18_Performance'!R3    (cash as % of AUM)
     ```
   - Fragile points: the statement lookup returns 0 (not an error) when a fund or currency name does not
     match exactly, which then shows as a large difference rather than a missing statement line; the
     summary box depends on fixed column numbers (60, 18, 9, 24, 11) in other sheets and assumes `S59`
     and `S67` have the same date on the same row number; in the formulas the extract lists for `S06`, some account sheets have no block
     (`S93`, `S105`, `S106`, `S121`, `S127` and the `~914e60#` sheets do not appear; the extract omits 14 formula groups, so this needs confirming);
     `S07` shows error results in I/J/K; `S09`..`S11` contain `=+VLOOKUP(D$2,'S82_M#'!$B:$BD,61,FALSE)`
     which returns an error (column 61 is outside the B:BD range); one hard-typed adjustment
     `S06!G308 =-(<num>-<num>)` and typed numbers in G, J, K, L, M alongside free-text notes about
     specific trades.
5. **Outputs.** No NAV sheet consumes these. `S06!C2` (via `S07`..`S11`) and `S06!D2` (via `S12!O1`)
   set the reconciliation date for the group.
6. **Open questions.**
   - Confirm that the `~ecfd13` row is the workbook's own balance and the family-labelled row is the
     external statement (the formulas say so; the labels alone are ambiguous).
   - Which of the notes and typed numbers in H..M are permanent reconciling items that need a home in
     the rebuilt system?
   - Should the reconciliation be stored per day (today it is overwritten daily)?

---

## Suggested database shape

Raw inputs (load as long/tidy tables keyed by date and an explicit account id instead of column position):

- `S146`..`S151` -> `equity_market_value(date, account_id, currency, long_mv, short_mv)`
- `S152` -> `lending_fee(date, account_id, fee_cash, fee_cfd)`
- `S153` -> `futures_position(date, account_id, <three unidentified measures>, margin)`
- `S154`..`S159` -> `fut_cfd_pnl(date, account_id, currency, instrument_type [FUT|CFD], realized, unrealized)`
- `S160` -> `trade(...)` with the pasted columns D..AF; the key columns A..C become indexed/computed
  columns or are dropped in favour of joins on (trade_date, security_class, portfolio_code, buy_sell)
- `S161` -> `fx_transaction(date, fund, currency, counter_currency, amount, ...)`
- `S12` -> `cash_statement(date, account, currency, beginning, movements..., ending)`; unify the two
  section layouts and keep every date
- Manual corrections found inside the pasted data (row-25 cells etc.) -> a separate
  `input_adjustment(date, account_id, measure, amount, reason, user)` table

Reference data:

- `S145` -> `fx_rate(date, currency, rate_to_jpy, source)`; store the direct market quotes and derive
  crosses in a view; no carry-forward without a flag
- New `account` table: account id, family (`~ec2f1e` / `~dbeeb5` / `~914e60`), portfolio code used in
  the trade file, fund name and account label used in the statements. It replaces the column-letter
  mapping in section 1 and the name parsing in `S161` column A
- Broker list and target percentages from `S144` (rows 4..24 and D88:D104)
- Date list in `S06` column V (if confirmed as a holiday/dealing calendar)

Calculations (views):

- Per-account daily lookups now done by `SUMIFS` on date + column letter (in `S67`..`S143`, documented in
  their own section)
- `S06`..`S11` cash reconciliation -> view joining workbook cash balance to `cash_statement`
- `S144` steps 1 to 4 (commission by broker, period-average FX conversion)

Reports:

- `S144` step 5 (commission share by broker group versus target)
- `S06`..`S11` summary boxes (difference totals by family, cash as % of AUM)
