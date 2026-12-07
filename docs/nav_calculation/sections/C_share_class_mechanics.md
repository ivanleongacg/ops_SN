# Section C: Share class and investor mechanics

Scope: `S53_Threshold`, `S54`-`S57_~3d189a_#`, `S58_Weight`, `S60`-`S65` (FX forward sheets), `S162_Redemption - JPY`, `S163_Redemption - USD`, the per-investor/series sheets `S164`-`S201`, and `S202_~6b7940List`.

Source: the sanitised structural extract only. Masked tokens are kept verbatim. Statements marked "(inferred)" are deductions from formula shape, not facts shown in the extract. Several header rows are truncated in the extract ("+12 more", "+617 more"); where a column label is not visible, the column is described from its formula and marked as such.

## C.0 How the pieces fit together

The share class NAV sheets (`S21`-`S32`, documented elsewhere) each hold one class/series with one row per business day. They pull five things from the sheets in this section:

| What the class sheet needs | Where it comes from | Class sheet column (as seen in `S22`, `S26`) |
|---|---|---|
| Change in units on a dealing day | `S162`/`S163` column O (redemptions), `S164`/`S167` column J (subscriptions) | C "Unit (in/`~7241ba`)" |
| The class share of fund gross assets | `S58_Weight` (class weight, and for USD classes the series weight inside the class) | U, V |
| FX forward P&L of the hedged (USD) classes | `S62`/`S63`/`S64` column R summed by date, times the series weight | X |
| The class share of the `~3d189a` amount | `S54` (current year) and `S55` (prior year) daily block | M "`~3d189a`" |
| Performance fee threshold (hurdle on a high-water base) | `S53_Threshold` | H "Threshold month", I "Threshold day" |

Order of calculation inside a class sheet row, for context only (from `S22`): weight x (fund GAV less FX forward P&L) + own FX forward P&L -> less management fee -> plus `~3d189a` share (col M) -> divide by units -> compare with threshold (col I) -> performance fee (col G) -> NAV per unit (col E).

Year roll: `S54` is the current-year `~3d189a` sheet, `S55` the prior year, `S56` (hidden) the year before, and `S57` (hidden) an older year frozen as values. `S54!B150` and `S53!C102` both take the prior year-end date from `S55!$B$16`.

---

## C.1 `S53_Threshold`: performance fee hurdle / high-water base

### Purpose
Holds, for each class/series that pays a performance fee subject to a hurdle, the threshold NAV per unit at each month-end and year-end. The threshold is a base NAV per unit grown at a simple (non-compounding) hurdle rate, pro rata by days. The base is reset to the year-end NAV per unit only when the series finished the year at or above its threshold (high-water mark behaviour).

Title cell A1: `- ~efb300 Class A Threshold ~6e6604 -`. Used only by `S22`-`S27` (the `~6b7940` classes). `S21` and `S28`-`S32` do not read it.

### Layout
- 118 rows x 61 columns. One row per month-end valuation date, grouped in yearly blocks, each closed by a "year end" row (r17, r31, r45, r59, r73, r87, r101, r118).
- `D3`: the hurdle rate (typed constant, label `C3` = "Hurdle Rate").
- Column B "Month": a numeric period key (typed for r9-r100; for the current year `=VALUE(TEXT(C106,"~2a440a"))`). Class sheets match on this key.
- Column C "Valuation date": month-end dates (typed for r9-r100).
- Column D "days": days in the period.
- Columns E-AD: JPY series (header r5 `E=JPY`); AE-AF: further JPY columns (`AE` headed `~355208`; `AF` reads `S26_~6b7940-R #`); AG-BG: USD series (header r5 `AG=USD`).
- Row 7: series code (`S#`). Row 8: the class sheet label (e.g. `~6b7940-~dedcb0 #`). Class sheets locate their column by matching their own `A1` against row 8.
- Rows 102-105 (current-year control rows): r102 "`~d2a1d3` NAV per unit", r103 "`~d7e1b4` to `~d2a1d3` NAV? (#=yes)", r104 "# hurdle base", r105 "Base date".
- Rows 106-117: current-year month-ends; r118: current year-end.

### Inputs
- Typed: hurdle rate `D3`; dates and period keys r9-r100; the opening base NAV per unit for the earliest series (e.g. `E9`, `E18`, `F10`, `AG9`, `AF74`, `AT46`).
- From class sheets (`S22`-`S27`, plus `S33`, `S34`, `S38`, `S43`, which appear to be closed or archived series):
  - Year-end NAV per unit after performance fee, column E of the class sheet, by hard-coded row (e.g. `='S27_~6b7940-~dedcb0 #'!E394`, `!E1372`) or by date (`INDEX(...$E:$E, MATCH($C$102, ...$B:$B, 0))`).
  - For a series launched mid-year, NAV per unit on its start date via `SUMIF(class!$B:$B, date, class!$J:$J)` (column J of the class sheet, "NAV per unit (`~e204bf` `~3d189a`)"), or column E in a few cases (`T32`, `U46`).
- `C102` = `'S55_~3d189a_#'!$B$16` (prior year-end date).

### Calculations

Days in period:
```
D11..D106:  =C11-C10
D10:        =C10-C9-2          (one-off adjustment of 2 days)
```

Monthly threshold in a normal year, base at the prior year-end row (JPY rounds to 0 dp, USD to 2 dp):
```
E19..E30:   =ROUND(E$18*(1+$D$3*SUM($D$19:$D19)/SUM($D$19:$D$30)),0)
AG19..AG30: =ROUND(AG$18*(1+$D$3*SUM($D$19:$D19)/SUM($D$19:$D$30)),2)
```
Meaning: threshold = base x (1 + hurdle rate x days elapsed this year / days in this year).

Year-end threshold:
```
E31:        =ROUND(E18*(1+$D$3),0)
```

Series launched mid-year (base = NAV per unit on start date, hurdle pro rata from start date):
```
J19:        =+SUMIF('S27_~6b7940-~dedcb0 #'!$B:$B,$C19,'S27_~6b7940-~dedcb0 #'!$J:$J)
J20..J30:   =ROUND(J$19*(1+$D$3*(SUM($D$20:$D20)+1)/SUM($D$19:$D$30)),0)
J31:        =ROUND(J19*(1+$D$3*($C$30-$C$19+1)/($C$30-$C$18)),0)
```

Base not reset (series finished a year below threshold): the old base is kept and the day count keeps accumulating from the original base date, so the hurdle fraction exceeds one year:
```
E47..E58:   =ROUND(E$32*(1+$D$3*(SUM($D$33:$D47)+1)/SUM($D$47:$D$58)),0)
E61..E86:   =ROUND(E$32*(1+$D$3*(SUM($D$33:$D61))/SUM($D$61:$D$72)),0)
E87:        =ROUND(E32*(1+$D$3*($C$86-$C$32)/($C$86-$C$74)),0)
```
Base reset (series finished at or above threshold): the base cell becomes the year-end NAV per unit from the class sheet, e.g. `E88 ='S27_~6b7940-~dedcb0 #'!E1372`.

For years up to r101 the choice between "reset" and "carry" was made by hand (different formula shapes per column and year). For the current year it is formula-driven:
```
E102:  =INDEX('S27_~6b7940-~dedcb0 #'!$E:$E,MATCH($C$102,'S27_~6b7940-~dedcb0 #'!$B:$B,0))   year-end NAV per unit
E103:  =IF(E102>=E101,1,0)                 1 = year-end NAV reached the year-end threshold
E104:  =IF(E103=1,E102,E$88)               hurdle base: new NAV if reached, otherwise old base
E105:  =IF(E103=1,$C$102,$C$88)            base date: year-end date if reset, otherwise old base date
E106..E117: =ROUND(E$104*(1+$D$3*($C106-E$105)/($C$117-$C$102)),0)
E118:       =ROUND(E$104*(1+$D$3*($C$117-E$105)/($C$117-$C$102)),0)
```
The same r102-r118 block exists for columns `AF`, `AG`, `AZ`, `BA`, `BG` (the series still live). For series launched during the prior year the fallback base is their launch row (`AZ$97`/`$C$97`, `BG$95`/`$C$95`).

Fragile or hard-coded points:
- First-year formulas divide by a literal `366` and use literal day counts (`213`, `184`, `153`, `122`, `31`), e.g. `E17 =ROUND(E9*(1+($D$3*213/366)),0)`.
- "+1 day" appears in some formula families and not in others (`SUM(...)+1` in r19-r58 mid-year series; absent from r61 onward).
- Year-end formulas for some USD columns use a full year regardless of launch date (`BE87 =ROUND(BE74*(1+$D$3),2)`), others pro rata.
- Hard-coded row references into class sheets (`E394`, `E884`, `E1129`, `E1372`, `E1513`, `E1552`).
- One hurdle rate (`D3`) is applied to every series and every year; a historical change of rate could not be represented.

### Outputs
- Class sheets column H ("Threshold month"): `INDIRECT(ADDRESS(MATCH(period key, 'S53_Threshold'!B:B, 0), MATCH($A$1, 'S53_Threshold'!$8:$8, 0), 1, 1, "Threshold"))`.
- Class sheets column I ("Threshold day"): recomputes a daily threshold from this sheet's base and base date, e.g. in `S22`:
```
=ROUND('S53_Threshold'!$BG$104*(1+'S53_Threshold'!$D$3*(B1619-'S53_Threshold'!$BG$105)/('S53_Threshold'!$C$117-'S53_Threshold'!$C$102)),2)
```
  The performance fee in the class sheet is charged on NAV per unit above this daily threshold (`S22!G`: `=-IF(J>I, ROUND(ROUND(ROUND(J-I,2)*<num>,2)*D,2), 0)`, fee rate hard-coded).
- `S162`/`S163`/investor sheets read the threshold indirectly through the class sheet (column I), not from `S53`.

### Open questions
1. Is the hurdle simple (non-compounding) on the un-reset base for multi-year periods by design? The formulas let the accrued fraction exceed 100% of the rate without compounding.
2. Day-count convention: actual days over actual days in the year, with a literal 366 in the first year. Which convention is contractual, and is the "+1" day intended?
3. `D10 = C10-C9-2`: what are the 2 days?
4. Are columns for closed series (reading `S33`, `S34`, `S38`, `S43`) still needed?
5. Do `S21` and `S28`-`S32` have no hurdle, or a threshold kept elsewhere?

---

## C.2 `S54_~3d189a_#`, `S55_~3d189a_#`, `S56_~3d189a_#` (hidden), `S57_~3d189a_#` (hidden, values only)

### Purpose
Allocate the fund-level amount labelled `~3d189a` to each class/series, month by month and day by day, for one calendar year per sheet. The fund-level figure is a year-to-date cumulative amount held in `S59_~cd7c04` column Y (header `Y=~3d189a`; for recent rows `='S16_PL_#'!$V$112*-1`). Each class sheet adds its allocated amount (column M) to NAV before the performance fee test.

The allocation is asymmetric (inferred from the status codes below): a negative movement is shared by current class weights; a positive movement while the year-to-date total is still negative is shared in proportion to each class's accumulated negative balance; once the year-to-date total turns positive, each class's accumulated balance is reversed to zero.

Documented from `S54` (current year). Differences in `S55`/`S56`/`S57` are listed at the end.

### Layout (S54: 1931 rows x 23 columns)
Columns: A month name / label, B date, C fund total, D sum across classes, E..P one column per class/series (row 3 = class sheet label, row 1 = a column index number used by a VLOOKUP), U-W a weight-row check.

Row blocks (monthly blocks have 12 rows, daily blocks about 261 rows):

| Rows | Content |
|---|---|
| 2 | `A2 =TODAY()` |
| 5-16 | Monthly movement: fund (C) and per class (E..P) |
| 18-29 | Cumulative year-to-date: fund (C) and per class |
| 31-42 | Weight row offset (C) and class weights read from `S58_Weight` |
| 44-55 | Fund cumulative floored at zero (C) and status code per class |
| 57-68 | Class balance used when status = 1 |
| 70-81 | Class balance used when status = 2 |
| 83-94 | Class share of the status-1 balances |
| 96-107 | Class movement when the month's fund movement is not negative |
| 109-120 | Redemption adjustment per class and month (from `S162`/`S163` column Y) |
| 150-411 | Daily: date (B), fund cumulative (C), change since prior month-end (D), class daily balance (E..P). This is the block class sheets read |
| 455-715 | Daily status code |
| 759-1019 | Daily status-1 balances |
| 1063-1323 | Daily status-2 balances |
| 1367-1627 | Daily status-1 shares |
| 1671-1931 | Daily class movement when the fund movement is not negative |

### Inputs
- `S59_~cd7c04` column Y (24th column of `B:Y`), by date.
- `S58_Weight`: class weight columns (`D`, `EB`, `EH`, `EN`, `HN`, `IT`, `UR`) for JPY classes; for USD series, class weight x series weight (`OT` x `OW`, `OT` x `UE`, `UX` x `VA`, `UX` x `WT`, `XA` x `XD`), read with `OFFSET(...$22, row offset, 0)`.
- `S162_Redemption - JPY` / `S163_Redemption - USD` column Y, by class label (column E) and NAV date (column K); USD converted with `S145_USD-JPY`.
- `S55!$B$16` for the prior year-end date (`B150`).
- Typed: `C31` (first weight row offset; later months `=+C31+2`), `C454`/`C758` anchors, row 1 column index numbers.

### Calculations

Month-end dates and fund totals:
```
B5..B16:   =WORKDAY(EOMONTH($B$150,1)+1,-1)      last business day of each month
C18..C29:  =+IF($A$2<B18,VLOOKUP($A$2,'S59_~cd7c04'!$B:$Y,24,FALSE),VLOOKUP(B18,'S59_~cd7c04'!$B:$Y,24,FALSE))
C6..C16:   =+IF($A$2<B6,VLOOKUP($A$2,...,24,FALSE)-SUM($C$5:C5),VLOOKUP(B6,...,24,FALSE)-SUM($C$5:C5))
```
Meaning: C18.. is the year-to-date fund amount at each month-end (or today's value if the month has not ended); C5.. is the month's movement.

Weights for the month (prior month-end row of `S58_Weight`), with a check that the row picked is the right date:
```
E31..E42:  =+OFFSET('S58_Weight'!$D$22,$C31,0)
L31..L42:  =+OFFSET('S58_Weight'!$OT$22,$C31,0)*OFFSET('S58_Weight'!$OW$22,$C31,0)     USD series
U31..U42:  =OFFSET('S58_Weight'!$B$22,$C31,0)      weight row date
W31..W42:  =IF(U31=V31,0,1)                         0 = matches prior month-end
```

Status code per class and month:
```
E44..E55:  =+IF(($C18-$C17)<0,0,IF(AND(($C18-$C17)>0,($C18-$C$17)<0),1,IF(AND(($C18-$C17)>0,($C18-$C$17)>0),2,0)))
```
0 = fund movement in the month is negative; 1 = movement positive but year-to-date still negative; 2 = movement positive and year-to-date positive.

Class movement for the month:
```
E5..E16:    =+IF($C5<0,$C5*E31,E96)                         negative month: fund movement x class weight
E83..E94:   =+IF(E44=1,E57/$D57,0)                          status 1: class share of accumulated balances
E96..E107:  =+IF(E44=1,$C96*E83,IF(E44=2,E17*-1,0))         status 1: share of movement; status 2: reverse prior balance
E19..E29:   =+SUM(E$5:E6)                                   class year-to-date
```

Redemption adjustment (amount of `~3d189a` attached to redeemed units; USD converted to JPY):
```
E109..E120: =SUMIFS('S162_Redemption - JPY'!$Y:$Y,'S162_Redemption - JPY'!$E:$E,E$3,'S162_Redemption - JPY'!$K:$K,$B108)
L109..L120: =IF(SUMIFS('S163_Redemption - USD'!$Y:$Y,...)=0,0,SUMIFS('S163_Redemption - USD'!$Y:$Y,...)*VLOOKUP($B108,'S145_USD-JPY'!$A:$B,2,FALSE))
```

Daily class balance (the output):
```
B151:        =WORKDAY(EOMONTH($B$150,0),1)   then  =WORKDAY($B151,1)
C151..C411:  =IFNA(INDEX('S59_~cd7c04'!$Y:$Y,MATCH($B151,'S59_~cd7c04'!$B:$B,0)),0)
D151..D411:  =+C151-$C$150            change since prior month-end (anchor row moves each month, e.g. $C$388)
E151..E411:  =+IF($D151<0,$D151*E$31+E$150,E1671+E$150)+VLOOKUP($A151,$A$109:$P$121,E$1,FALSE)
E1671..:     =+IF(E455=1,E1367*$D1671,IF(E455=2,E$17*-1,0))
```
Meaning: daily class balance = prior month-end class balance + (month-to-date fund movement x class weight if negative, otherwise the status-1/status-2 amount) + the month's redemption adjustment.

Fragile or hard-coded points:
- `A2 =TODAY()` drives which value is picked for the current month; results change with the day the file is opened. `S54` columns E-P each report 88 cells with an error result (most likely lookups for dates not yet present in `S59`; not confirmed by the extract).
- Each month uses its own anchor rows (12 formula variants per daily block); adding a class or a month means editing every block.
- `C44..C55` contains two formula variants, `=+IF(C18<0,0,C18)` and `=+IF(C19<0,0,C18)`; the second tests one row and returns another, which may be an error.
- Status code 1 in the first month can never occur (both tests use the same cells), which is consistent with a year that starts from zero.

### Differences in `S55` (prior year), `S56`, `S57`
- `S55`: dates B5-B330 are typed; `C151..C396` point directly at `S59` rows (`=+'S59_~cd7c04'!Y1373`). Columns K-P are series that started part-way through the year (formulas begin in later months).
- `S55` series split: when one series was divided in two, the opening balance was split by series weights from a fixed `S58_Weight` row:
```
J292..J310: =+IF($D292<0,$D292*J$38+(J$291*'S58_Weight'!$VA$156),J1812+(J$291*'S58_Weight'!$VA$156))+VLOOKUP(...)
N292..N311: =+IF($D292<0,$D292*N$38+(J$291*'S58_Weight'!$WT$156),N1812+(J$291*'S58_Weight'!$WT$156))+VLOOKUP(...)
J311:       = (same formula) +-<num>          hard-coded manual adjustment
```
- `S55` USD redemption rows mix unconverted and FX-converted formulas within one column (`I109..I114` not converted, `I115..I120` converted; same for `J`), and `N116..N120` is not converted.
- `S56` (hidden): 37 columns, one per series then live (E..AK); same block structure with rows shifted (daily output rows 151-393). `E375` omits the redemption VLOOKUP term.
- `S57` (hidden): no formulas, 41,485 constants; a frozen copy of an older year. Read only by `S183`.

### Outputs
- Class sheets `S21`-`S32` column M read the daily block: e.g. `S22!M1553..M1618 ='S55_~3d189a_#'!N331` (prior year rows) and `S22!M1619.. ='S54_~3d189a_#'!N151` (current year). The switch from `S55` to `S54` is at a hard-coded row.
- `S56` (and `S57`) year-end row is read by the series close-out sheets `S176`-`S201` cell `AB3` (e.g. `='S56_~3d189a_#'!H393`) to allocate the year-end class balance to individual investors.
- `S55!$B$16` is the prior year-end date for `S53` and `S54`.

### Open questions
1. Confirm the business meaning of `~3d189a` and of the three status codes (in particular: is the class balance meant never to be positive?).
2. Which value should a rebuilt system use for the current month: today's cumulative value, as `TODAY()` does now, or the valuation date being processed?
3. What causes the 88 error cells per class column in `S54`?
4. What are the hard-coded adjustment in `S55!J311` and the mixed FX conversion in `S55` rows 109-120?
5. Is `C55 =+IF(C19<0,0,C18)`-type variant intentional?

---

## C.3 `S58_Weight`: allocation weights between classes and series

### Purpose
Month-end table that computes each class's share of fund NAV, and each USD series' share of its class, after that month-end's subscriptions, redemptions, performance fee and `~3d189a`. The weights are then held constant for the following month and used by the class sheets and by `S54`-`S56`. Header `A6`: "Total NAV = previous Month-end NAV + FX PL".

### Layout (197 rows x 634 columns)
- One month-end per pair of rows, from r9 to r165 (`S54` steps through it with `=+C31+2`). Column B = date, column C = USD-JPY rate (`VLOOKUP(B, 'S145_USD-JPY'!A:B, 2, FALSE)`), filled on every row. USD subscription amounts are converted at the rate on the row below the month-end row (`$C145`), so the second row of each pair appears to carry the dealing date after month-end (inferred).
- Rows 9-142 are typed values (history). Rows 144-164 (11 month-ends) are formulas.
- Column A = fund total in JPY for the row (sum of every class "Total NAV" plus the FX forward P&L columns of the hedged classes).
- Row 6 = class label, row 7 = series, row 8 = field name.
- r168 "row no" / r169 "diff": a typed comparison row; `X169 =+X168-INDEX(X$1:X$167,$C$168)` compares typed values in r168 with the row number in `C168`.
- r173-r197: re-totals of column A and of the weights (`D173.. =D142+EB142+EN142+HN142+IT142+OT142+UR142+UX142`, expected to sum to 1), and `A197 =A164-A195`.

Repeating block patterns (not every column is listed; closed series blocks hold typed history only):

JPY class or series, 6 columns (example `D:I`, class `~3be862-~dedcb0 #`):

| Col | Row 8 label | Content |
|---|---|---|
| D | weight | `=+E144/$A144` |
| E | Total NAV | `=+ROUND(SUM(F144:I144),0)` |
| F | NAV previous Month-end | `=INDEX('S32_...'!$O:$O,MATCH($B144,'S32_...'!$B:$B,0))` |
| G | Sub (+) | typed, or total of an investor sheet (`='S174_JPY_~274220_S#_#'!I11`) |
| H | Redemption (-) `~e204bf` perf & `~a5bce3` | `=SUMIFS('S162_Redemption - JPY'!$W:$W, ...$E:$E, E$6, ...$K:$K, $B148)` |
| I | `~3d189a` | `=-SUMIFS('S162_Redemption - JPY'!$Y:$Y, ...same keys)` |

Live JPY blocks: `D:I` (`S32`), `EB:EG` (`S31`), `EH:EM` (`S30`), `EN:ES` (`S29`), `HN:HS` (`S28`), `IT:IY` (`S27`), `UR:UW` (`S26`).

USD class (hedged), class header of 2 columns then 8 columns per series (example `OT:PC`, class `~36a399 ~6b7940-~dedcb0`):

| Col | Content |
|---|---|
| OT | class weight `=(OU144+SUMIFS($OV144:$UK144,$OV$8:$UK$8,"Total NAV*JPY*"))/$A144` |
| OU | class FX forward P&L at month-end `=-'S63_Fx Forward ~6b7940 A (~dedcb0)'!R2210` (a different hard-coded row each month) |
| OV | series Total NAV in JPY `=+ROUND(SUM(OY144,PB144,PC144,PA144)*$C144+SUM(OZ144)*$C145,0)` |
| OW | series weight inside the class `=+OX144/SUM($OX144,$SZ144,$TH144,$TP144,$TX144)` (later `=+OX160/SUM($OX160,$UF160)`) |
| OX | series Total NAV in USD `=+SUM(OY144:PC144)` |
| OY | NAV previous month-end, USD (class sheet column O by date) |
| OZ | Sub (+), USD, typed |
| PA | Redemption, USD `=SUMIFS('S163_Redemption - USD'!$W:$W, ...)-PB158` |
| PB | Performance fee on redemption `=-SUMIFS('S163_Redemption - USD'!$U:$U, ...)` |
| PC | `~3d189a` `=-SUMIFS('S163_Redemption - USD'!$Y:$Y, ...)` |

Live USD blocks: class `OT/OU` with series `OV:PC` (`S25`) and `UD:UK` (`S24`); class `UX/UY` (FX P&L from `S64_Fx Forward ~6b7940 A (R)`) with series `UZ:VG` (`S23`) and `WS:WZ` (`S22`); class `XA/XB` (FX P&L from `S62`) with series `XC:XJ` (`S21`).

### Inputs
- Class sheets `S21`-`S32` column O (NAV at month-end, in class currency) by date.
- `S162`/`S163` columns W (redemption value), U (performance fee), Y (`~3d189a`), keyed by class label (row 6) and NAV date (column B).
- Investor sheets `S165`, `S171`, `S173`, `S174` cell `I11` (total subscription amount) for some first subscriptions; otherwise subscriptions are typed.
- `S63`, `S64`, `S62`, `S60` column R (FX forward P&L) at hard-coded rows.
- `S145_USD-JPY`.
- `OG5`, `OM5` read `S38`/`S37` (archived series).

### Calculations
- Fund total: `A164 =E164+EC164+EI164+EO164+HO164+IU164+OU164+OV164+UD164+US164+UY164+UZ164+WS164+XB164+XC164`. The list of columns is extended by hand each time a series is added (five different versions between r144 and r164).
- JPY class weight = class Total NAV / fund total. USD class weight = (class FX forward P&L + sum of its series' JPY Total NAV) / fund total. USD series weight = series USD NAV / sum of the class's series USD NAV.
- Sign conventions: redemption and `~3d189a` columns are negative amounts added to the previous NAV.

Fragile or hard-coded points:
- Sign of `VF156..VF164` (`=SUMIFS(...$U:$U...)`, no leading minus) differs from the equivalent `PB`, `UJ`, `WY`, `XI` columns (`=-SUMIFS(...)`). `WY158` also has no leading minus. Possible sign error on the performance fee term for those series.
- `OV158..OV160` and `UZ156` use different groupings of which terms are converted at the month-end rate and which at the next row's rate.
- FX forward P&L cells contain manual adjustments: `OU160 =(-'S63_...'!R2441)+<num>`, `UY158 = ... +<num>`, `UY160 = ... -<num>`, `CK173 =-'S60_Fx Forward F'!R971+<num>`.
- `XB164 =-'S62_Fx Forward ~6b7940 B (~dedcb0)'!HY8` points outside the used range of `S62` (A2:V31), so it probably returns zero.
- `HU7 =-'Fx Forward'!R938` and `HY7`, `IN7` (`VLOOKUP($B4,'Series # ~36a399 (A)'!$B:$M,8,FALSE)`) refer to sheet names not present under those names in the extract ("other x3" in DEPENDENCIES).
- `A7 =+A8/A9`: purpose not visible.
- Consumers use absolute row references (below), so the month roll is manual.

### Outputs
- Class sheets: `S26!U1553 ='S58_Weight'!$UR$160`, later rows `$UR$162`, `$UR$164` (JPY class weight, new reference at each month start, carried down by `OFFSET(U,-1,0)`). USD series: `S22!V ='S58_Weight'!$WT$160` (series weight) and `S22!U =V1553*'S58_Weight'!$UX$160` (series weight x class weight).
- `S54`/`S55`/`S56` rows 31-42 (weights by `OFFSET`), and `S55` fixed cells `$VA$156`, `$WT$156`.

### Open questions
1. Confirm the meaning of the second row in each month pair and why USD subscriptions use its FX rate.
2. Confirm the performance fee sign in `VF` and `WY`.
3. What is compared in r168/r169 (administrator figures?), and what is `A7`?
4. What are the manual `<num>` adjustments on the FX forward P&L cells?
5. `XB164` reference to `S62!HY8`: intended cell?
6. Are the stale sheet references (`'Fx Forward'`, `'Series # ~36a399 (A)'`) safe to drop?

---

## C.4 FX forward sheets `S60`-`S65`

Sheets: `S60_Fx Forward F` (hidden), `S61_Fx Forward M` (hidden), `S62_Fx Forward ~6b7940 B (~dedcb0)`, `S63_Fx Forward ~6b7940 A (~dedcb0)`, `S64_Fx Forward ~6b7940 A (R)`, `S65_Fx Forward Red` (hidden). All six share one layout; `S63` is the representative. `S63`, `S64` and `S62` are the hedges of the three USD classes; `S60` and `S61` appear to be fund-level hedges (inferred from the names "F" and "M"); `S65` appears to hedge redemption proceeds (inferred).

### Purpose
Daily revaluation of open USD/JPY forward contracts (buy USD, sell JPY). Each row is one contract valued on one valuation date; the unrealised P&L in JPY is in column R. Rows for the same date are summed by the consumers.

### Layout (columns A-X; `S63` has 2,539 rows)

| Col | Label (r2/r4) | Input or formula |
|---|---|---|
| B | valuation date (no header) | typed; recent rows `=B2253` (repeat date for several contracts) or `=B503+1` |
| C | BUY USD / `~e6fac`USD Amount | typed (a few `=<num>-C528` in `S60`/`S61`) |
| D | SELL JPY | `=+INT(C*E)` (typed in history) |
| E | All in rate | typed |
| H, I | Start, End dates | typed |
| J, K | Buy USD, Sell JPY | `=+C`, `=+D` |
| L, M | implied rate; Spot | `=+K/J`, `=+L` |
| N | forward `~d34e99` (forward points to maturity, inferred) | typed; 5 cells `=S2288` |
| P | revaluation rate | `=+VLOOKUP(B,'S145_USD-JPY'!A:B,2,FALSE)+N` |
| Q | amount | `=+ROUNDDOWN(P*C,0)` |
| R | pl | `=+ROUNDDOWN(Q-K,0)` |
| S, T, U | side block "Unrealized FX Gain/(Loss)", "`~8369ba` rate as of ..." | T typed; `U =SUMIFS('S145_USD-JPY'!B:B,'S145_USD-JPY'!A:A,B,'S145_USD-JPY'!C:C,"~7083d3")` (older rows: fixed cells such as `'S145_USD-JPY'!$B$4696`); `S =T-U`; next `U =T2187-R2185` |

### Inputs
Typed contract terms (C, E, H, I), typed forward points (N), typed third-party figures in column T (rate and unrealised gain/loss "as of" each month-end; source not shown, presumably the administrator, inferred). `S145_USD-JPY` for the spot rate.

### Calculations
```
P: =+VLOOKUP(B2183,'S145_USD-JPY'!A:B,2,FALSE)+N2183      spot on valuation date + forward points
Q: =+ROUNDDOWN(P2183*C2183,0)                              JPY value of the USD bought, at today's forward rate
R: =+ROUNDDOWN(Q2183-K2183,0)                              unrealised P&L = value now less JPY sold at the contracted rate
```
Month-end rows carry manual adjustments in R, apparently to tie to the third-party figure in the side block and to move realised amounts (`T`) out of unrealised:
```
S63!R2210: =+ROUNDDOWN(Q2210-K2210,0)+50
S63!R2441: =(+ROUNDDOWN(Q2441-K2441,0))+<num>-T2445
S60!R971:  =+ROUNDDOWN(Q971-K971,0)+49-T975
```
`S61` has 26 distinct variants of the R formula; `S60` 14; `S63` and `S64` 12 each.

Error cells: `U6 =T6-#REF!` in `S60`, `S61` (and an error constant at `U6` in `S63`, `S64`); `S62` columns L and M have 4 error results (division by an empty J).

### Outputs: how the P&L reaches the hedged classes
- Fund level: `S59_~cd7c04!I` ("FX Forward PL") `=SUMIF('S63_...'!B:B,date,'S63_...'!R:R)+SUMIF('S64_...'!B:B,date,'S64_...'!R:R)`. `S59!N` ("Fx Forward PL") sums specific rows of `S63`/`S64` at month ends (`=SUM('S63_...'!R2438:R2440)+SUM('S64_...'!R2053:R2054)-4`, with a literal -4).
- Class level: in each USD class sheet, column X `=+SUMIF('S64_Fx Forward ~6b7940 A (R)'!B:B,B1553,'S64_...'!R:R)*V1553`, where V is the series weight inside the class from `S58_Weight`. The class sheet takes its weight share of (fund GAV less total FX forward P&L, `S59!G - S59!I`) and then adds only its own class's forward P&L. So the hedge P&L is charged entirely to the hedged class and split between that class's series by USD NAV weight.
  - `S63` -> `S24`, `S25`; `S64` -> `S22`, `S23`; `S62` -> `S21`.
- Month-end: `S58_Weight` columns `OU`, `UY`, `XB` take minus the month-end P&L row so that the class weight is struck including the hedge result.
- `S63`, `S64` are also read by `S18`.
- `S61_Fx Forward M` and `S65_Fx Forward Red` are not read by any sheet. `S60_Fx Forward F` is read only by `S58_Weight!CK173`.

### Open questions
1. Confirm what `S60` (F), `S61` (M) and `S65` (Red) hedge, and whether `S61`/`S65` are obsolete (nothing reads them).
2. What is the source of column T (third-party unrealised gain/loss and rate), and are the manual adjustments in R a reconciliation to it?
3. How is realised P&L on matured forwards booked (the `-T####` terms and `S59` rows 1640-1644 "Fx Realized PL")?
4. Is the forward-points column N refreshed daily or only at month-end?
5. The sign flips between sheets (class sheets add R; `S58_Weight` uses minus R). Confirm intended direction.

---

## C.5 `S162_Redemption - JPY` and `S163_Redemption - USD`

### Purpose
Register of redemption orders, one row per order (investor account, class, series, NAV date). Computes the units redeemed, the proceeds, and the split of the redemption value into performance fee and `~3d189a`. Feeds unit counts to the class sheets and month-end flows to `S58_Weight`, `S54`-`S56` and `S59`.

### Layout (27 columns; header row 6, total row 7, data from row 8; `S162` 191 rows, `S163` 80 rows)
Header cells beyond column N are truncated in the extract; labels below for O-Z are taken from r5 where visible and otherwise described from the formula.

| Col | Label | Input or formula |
|---|---|---|
| A | Currency | `=$B$2` or typed |
| B, C, D | Class; `~dedcb0`/R; Series no | typed |
| E | Sheet Name | `=IF(A8="USD","~36a399 ","")&B8&"-"&C8&" "&TEXT(D8,"#")` (a few typed overrides in `S163`) |
| F | `~d2e1ae` date | typed |
| G, H | Holder Id, A/C Id | typed |
| I, J | `~dba141` name, `~b302d4` | `=VLOOKUP(H8,'S202_~6b7940List'!$B:$D,3,FALSE)` / `...,2,FALSE)` |
| K | nav date | typed |
| L | red price | `=+IF(K8="",0,VLOOKUP(K8,INDIRECT("'"&$E8&"'!B:E"),4,FALSE))`: class sheet column E (NAV per unit after performance fee) on the NAV date |
| M | no. of units (red by unit) | typed, negative |
| N | amount (red by amount) | typed |
| O | units redeemed | `=M8+IFERROR(ROUND(N8/L8,$B$3),0)` (`B3` = decimal places) |
| P | proceeds | `=IFERROR(ROUND(L8*M8,$B$3),0)+N8` |
| Q | threshold per unit | class sheet column I on NAV date (`INDIRECT ... !B:I, 8`) |
| R | NAV per unit before performance fee | class sheet column J (`!B:J, 9`) |
| S | performance fee rate | `=IF(B8="~6b7940",<num>%,IF(B8="~27ad0f",<num>%,<num>%))` hard-coded by class |
| T | NAV per unit after performance fee, recomputed | `=+IF(L8-R8=0,0,IF((R8-Q8)>0,R8-ROUND((R8-Q8)*$S8,$B$3),R8))` |
| U | performance fee on redeemed units | `=IF(T8=0,0,-(R8-T8)*O8)` |
| V | (label not visible) | typed, mostly empty |
| W | redemption value before performance fee | `=P8-U8-V8` |
| X | NAV per unit before `~3d189a` | class sheet column N (`!B:N, 13`) |
| Y | `~3d189a` on redeemed units | `=-(X8-R8)*O8` |
| Z | redemption value before `~3d189a` | `=+W8-Y8` |
| AA | notes ("OK", "<< switch-`~7241ba`") | typed |

### Inputs
Typed order details (B-D, F-H, K, M or N). Class sheets via `INDIRECT` on the sheet name built in column E (552 INDIRECT cells in `S162`, 68 in `S163`). `S202_~6b7940List` for names.

### Calculations and fragile points
- Sheet lookup by constructed name: any change in a class sheet's name breaks L, Q, R, X for that class.
- `S163` rows 8-47: L, Q, R, X are typed values (history frozen); formulas start at r49.
- Manual overrides inside formula columns: `S162` `L18`, `Q18`, `R18`, `X18` typed; `P155..P158` and S-Z for r155-r158 typed; `S162!Y123..Y126` carry literal adjustments (`-210`, `-168`, `-84`, `-42`); `S163!Y52` and `Y61..Y74` carry `-<num>`; `S163!T50` uses `ROUNDUP` instead of `ROUND`.
- `S162` has error results in P, W, Z (one row).
- Totals in row 7 cover only rows 8-112 (`S162`) / 8-114 (`S163`) although `S162` data runs to r191.
- Section marker rows ("`~646646` redemption - Jun #") separate a special batch of redemptions.
- Rows flagged "<< switch-`~7241ba`" are the redemption leg of a switch between series or classes (inferred); the matching subscription is in an investor sheet (`S176!I12 =-'S163_Redemption - USD'!P54`).

### Outputs
- Units: class sheets column C `=+SUMIFS('S162_Redemption - JPY'!$O:$O, ...$E:$E, $A$1, ...$K:$K, B1552)`: units leave the class on the business day after the NAV date. The formula exists only on selected rows of the class sheet (3 cells in `S22`), so it is placed by hand at each dealing date.
- `S58_Weight`: W (redemption), U (performance fee, USD blocks), Y (`~3d189a`) by class label and NAV date.
- `S54`/`S55`/`S56` rows 109-120: Y.
- `S59_~cd7c04`: Z by NAV date (`Q1553`, `U1553`: cash paid out, into the JPY and USD cash columns); U and Y by column F date for the year-end fee tables (rows 1648-1743).
- Investor sheets `S165`, `S175`, `S176`, `S177`, `S181`, `S183`, `S189`, `S201` (switch-in amounts and unit removals).

### Open questions
1. What is column V, and the full header text of O-Z?
2. Confirm the performance fee rates in S per class and whether they should come from a reference table.
3. Why do some rows need literal adjustments in Y (rounding to the class-level figure)?
4. Should the row 7 totals cover all rows?
5. Confirm that redeemed units leave on NAV date + 1 business day in every class.

---

## C.6 Per-investor / series sheets `S164`-`S201` (`<CCY>_<token> S#_#`)

Two layouts. Each sheet is the investor register of one class/series: `B4` = class currency, `B5` = the class sheet name used for price lookups, `B3` = valuation date, row 10 = headers, row 11 = totals, rows 12+ = one row per investor account lot.

### C.6.1 Older 15-column layout (subscription register)

Representatives read: `S164` (`S165`, `S167`, `S171`, `S173`, `S174`, `S180` are 69-100% similar) and `S170` (consolidated-series variant; `S166`, `S168`, `S169`, `S172`, `S175` are of this kind per DEPENDENCIES).

**Purpose**: units issued to each investor in a series: new subscriptions, units transferred in, and units received when other series are rolled into this one.

| Col | Label | Input or formula |
|---|---|---|
| A | `~43dee0` Date | typed or `=$B$3` |
| B, C | Holder Id, A/C Id | typed |
| D, E | `~dba141` name, `~b302d4` | VLOOKUP on `S202_~6b7940List` by A/C Id |
| F | sub date | typed or `=$B$3` |
| G | Transfer sub | "Y" flag, typed |
| H | sub price | `=+VLOOKUP(F12,INDIRECT("'"&$B$5&"'!B:E"),4,FALSE)` (class sheet NAV per unit on the subscription date) |
| I | sub amount | typed (`S164`); `=J12*H12` where units are the input (`S170`); `=-'S163_Redemption - USD'!P54` for a switch-in (`S176`) |
| J | sub shares | `=ROUND(I12/H12,2)` USD, `ROUND(...,0)` JPY |
| K | series `~426708` amount | amount rolled in from another series (see below) |
| L | series `~426708` shares | `=ROUND(K72/H72,0)` |
| M | Transfer red | flag |
| N | red shares | typed, negative |
| O | (label not visible) balance of units | `=+J12+L12+N12` |

Totals exclude transfers: `I11 =+SUM(I12:I27)-SUMIF(G12:G27,"Y",I12:I27)`, same for J.

Series roll-up in `S170` (the continuing series): units and amounts are pulled from the close-out sheets of the series being merged, matched on Holder Id and A/C Id:
```
J12..J69:  =-SUMIFS('S194_JPY_~1d4dab S#_#'!S:S,'S194_...'!B:B,B12,'S194_...'!C:C,C12)     units carried over from the prior-year sheet of the same series
K72..K73:  =-SUMIFS('S193_JPY_~1d4dab S#_#'!T:T,'S193_...'!B:B,B72,'S193_...'!C:C,C72)     amount rolled in from another series
L72:       =ROUND(K72/H72,0)                                                               units issued in this series for that amount
```
Rows labelled "Series `~426708` from S#" introduce each source series (`S182`, `S184`-`S193`).

**Outputs**: `S21!C1596 =SUMIFS('S164_...'!J:J,'S164_...'!F:F,B1595)` and `S24!C =SUMIFS('S167_...'!J:J,'S167_...'!F:F,B1552)` (units enter the class on the day after the subscription date); `S58_Weight` Sub columns read `I11` of `S165`, `S171`, `S173`, `S174`; `S59!T1553 ='S167_...'!I11` (USD subscription cash). `S166`, `S168`, `S169`, `S170`, `S172`, `S175`, `S180` are not read by any sheet (they are end-state registers).

### C.6.2 Newer 29-column layout (series close-out at year-end)

Representatives read: `S176` (USD), `S182` (JPY, small), `S194` (JPY, 72 investor rows). `S176`-`S179`, `S181`-`S201` share this layout (76-100% similar).

**Purpose**: columns A-O are the same register as above. Columns P-AC close the series at a roll date: every remaining unit is redeemed at the roll-date NAV, the performance fee and the `~3d189a` balance are allocated to each investor, and the net amount is carried into the continuing series (C.6.1).

| Col | Label (where visible) | Formula |
|---|---|---|
| P | `~646646` Redemption | typed units (JPY sheets); included in O: `=+J12+L12+N12+P12` |
| Q | Series `~426708` (roll date) | typed |
| R | price on roll date | `=+IF(Q12="",0,VLOOKUP(Q12,INDIRECT("'"&$B$5&"'!B:E"),4,FALSE))` |
| S | Unit redemption | `=-O12` (all remaining units) |
| T | amount | `=+R12*S12` |
| U | threshold per unit | class sheet column I on roll date |
| V | NAV per unit before performance fee | class sheet column J |
| W | NAV per unit after performance fee | `=+IF(R12-V12=0,0,IF((V12-U12)>0,V12-ROUND((V12-U12)*$W$5,0),V12))`; `W5` = fee rate (typed); 2 dp on USD sheets |
| X | performance fee for the investor | `=-IF(W12=0,0,IF(S12=0,0,(V12-W12)*S12))` |
| Y | (label not visible) | typed |
| Z | amount before performance fee | `=+T12-X12-Y12` |
| AA | NAV per unit before `~3d189a` | class sheet column N on roll date |
| AB | investor share of `~3d189a` | `=-$AB$3/$S$11*$S12` (JPY); `=-$AB$3/$S$11*$S12/$AB$4` (USD) |
| AC | amount carried to the new series | `=+Z12-AB12` |

Header cells for the `~3d189a` allocation:
```
AB3: ='S56_~3d189a_#'!H393        year-end class balance of ~3d189a in JPY (column differs per sheet; S183 reads S57)
AB4: FX rate (typed on JPY sheets; =INDEX('S145_USD-JPY'!B:B,MATCH(Q12,'S145_USD-JPY'!A:A,0)) on USD sheets)
AB5: =AB3/AB4                     ~3d189a in USD
AB6: =AB5+AB11                    "diff" check, expected zero
```
So the class-level `~3d189a` balance at year-end is allocated to investors pro rata to units held.

Fragile points: typed adjustments inside unit columns (`S194!N15 =-<num>-10000`, `N39..N70 =-<num>-<num>`, `J85 =<num>+<num>`); `S194!O3`/`O4` is a typed control total and difference; a "Stock Transfer" section (r82-r85) with G = "Y" is excluded from totals; `AB3` points at a hard-coded row (393) of `S56`.

**Outputs**: columns S (units) and T (amount) are read by the continuing-series sheets (`S166`, `S168`, `S169`, `S170`, `S172`, `S175`). No class sheet reads the 29-column sheets directly.

### Open questions (C.6)
1. Confirm the meaning of `~426708` (assumed here to be the consolidation of series into the lead series after a performance fee crystallisation).
2. What are columns Y and (in the 15-column layout) the full label of O?
3. Should the continuing-series registers (not read by anything) be the system of record for investor holdings, and is there an independent check against the transfer agent or administrator register?
4. In the 15-column layout the perf fee rate is not needed; in the 29-column layout it is typed per sheet in `W5`, while `S162`/`S163` hard-code it by class. Confirm a single source.
5. Subscriptions: only `S164` and `S167` feed units to class sheets by formula. How do other subscriptions reach class sheet column C (typed)?

---

## C.7 `S202_~6b7940List`: investor account list

### Purpose
Reference list of investor accounts. 194 rows x 4 columns, no formulas.

### Layout
A = Holder ID, B = Account ID (lookup key), C = Account Name, D = `~dba141` Name (38 distinct values, so several accounts map to one name).

### Outputs
`VLOOKUP(account id, 'S202_~6b7940List'!$B:$D, 3 or 2, FALSE)` in `S162`, `S163` and every investor sheet `S164`-`S201`.

### Notes
This sheet holds personal/investor data and should be access-controlled in any rebuild; names are for display only and are not used in any calculation. A few Account ID cells hold text codes rather than numbers (r59, r60, r63, r133, r188).

### Open question
Is Account ID unique across holders, and is Holder ID needed as part of the key (the roll-up formulas match on both Holder Id and A/C Id)?

---

## C.8 Cross-cutting observations

1. **Manual month and year roll.** Weights are consumed through absolute row references (`$UR$160`, `$UR$162`, `$UR$164`), FX forward month-end P&L through absolute rows (`R2210` ... `R2517`), threshold bases through absolute rows of class sheets, and the `S55` -> `S54` switch in class sheet column M at a fixed row. Each period end requires hand edits in several sheets.
2. **Hard-coded adjustments** sit inside formula columns in `S55`, `S58`, `S60`-`S64`, `S162`, `S163`, `S194` (small integers such as +50, -47, -210 and hidden constants). They look like rounding reconciliations but the extract does not say to what.
3. **Parameters embedded in formulas**: performance fee rates (`S162`/`S163` column S, investor sheets `W5`, class sheets column G), hurdle rate (`S53!D3`), day-count literals.
4. **`INDIRECT` by sheet name** is used for every price, threshold and NAV lookup from redemption and investor sheets, so class sheet names are effectively keys.
5. **`TODAY()`** in `S54`-`S56!A2` makes the current-month allocation depend on the date the file is opened.
6. **Possible inconsistencies to confirm**: performance fee sign in `S58_Weight!VF`/`WY`; mixed FX conversion in `S55` rows 109-120; `S58_Weight!XB164` reference outside `S62`'s used range; `S54!C55`-type variant; error cells in `S54` (88 per class column), `S60`/`S61!U6` (`#REF!`), `S62!L:M`, `S162!P/W/Z`.

---

## Suggested database shape

Raw inputs (typed or pasted today; become transaction or input tables):
- `fx_forward_contract` (class or hedge book, USD amount, all-in rate, start, end) and `fx_forward_points` (contract, valuation date, points): from `S60`-`S65` columns B, C, E, H, I, N.
- `fx_forward_third_party_valuation` (book, month-end, rate, unrealised gain/loss): from column T of `S60`-`S64`.
- `redemption_order` (currency, class, series, order date, holder, account, NAV date, units or amount, switch flag): from `S162`, `S163` typed columns.
- `subscription_order` (class, series, holder, account, subscription date, amount or units, transfer flag): from typed columns of `S164`-`S201`.
- `series_roll_event` (source series, target series, roll date): from the "Series `~426708` from S#" sections and column Q of the 29-column sheets.
- `manual_adjustment` (target, date, amount, reason): to hold every literal adjustment listed in C.8 point 2 explicitly.
- Fund-level `~3d189a` cumulative amount by date (owned by `S59`/`S16`, outside this section).

Reference data:
- `investor_account` (holder id, account id, account name, investor name): `S202_~6b7940List` (restricted access).
- `share_class_series` (currency, class, `~dedcb0`/R flag, series no, class sheet key, hedged flag, hedge book, performance fee rate, hurdle applies, decimal places, start and end dates).
- `hurdle_rate` (effective date, rate): `S53!D3`.
- `usd_jpy_rate` (`S145`, outside this section) and the business-day calendar.

Calculations (views or derived tables):
- `fx_forward_valuation_daily` (contract, date, revaluation rate, JPY value, unrealised P&L) and `fx_forward_pl_by_class_daily`: replaces columns P-R of `S60`-`S65` and the SUMIFs in `S59` and class sheets.
- `class_weight_monthly` and `series_weight_monthly` (month-end, class/series, previous NAV, subscriptions, redemptions, performance fee, `~3d189a`, total NAV, weight): replaces `S58_Weight`.
- `class_3d189a_allocation_monthly` and `_daily` (class/series, date, status code, movement, balance): replaces `S54`-`S57`; history for closed years can be stored as values, as `S57` already is.
- `threshold_base` (series, year, base NAV per unit, base date, reset flag) and `threshold_daily` / `threshold_month_end`: replaces `S53_Threshold` and class sheet columns H and I.
- `redemption_valuation` (order, price, units, proceeds, performance fee, `~3d189a`, values before fee): replaces formula columns L-Z of `S162`/`S163`.
- `investor_holding` (series, holder, account, units, by date) and `series_closeout` (investor, units, amount, performance fee, `~3d189a` share, carried amount): replaces `S164`-`S201`.

Reports and checks:
- Weight check (weights sum to 1; weight row date equals prior month-end): `S58` r173-r197, `S54!U:W`.
- FX forward reconciliation to third-party valuation: side block S-U of `S60`-`S64`.
- Close-out check that investor `~3d189a` shares sum to the class balance: `AB6` of the 29-column sheets.
- Redemption totals by month, class and currency: row 7 of `S162`/`S163` and the `S59` year-end fee tables.
