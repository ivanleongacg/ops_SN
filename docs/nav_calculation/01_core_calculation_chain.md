# Core NAV calculation chain

Source: desensitised extract of the NAV workbook dated 03 Dec 2026 (203 sheets). Sheet ids `S01`–`S203`
are the sheet order in the workbook. Words shown as `~xxxxxx` are masked names; see the glossary in
[README.md](README.md). Statements marked *(inferred)* are deductions from labels and formulas, not
something the workbook states.

## 1. The chain in one view

```
Raw inputs (pasted)                 Account ledgers (1 row per business date)        Fund level
───────────────────                 ─────────────────────────────────────────        ──────────
TradeFile_ALL        (S160) ──┐
Cash_~a377c3_<CCY>   (S146-151)│     Master   (S67)  ─┐
LendingFee_ALL       (S152)   ├──▶  M#       (S68-S106) ├─▶ Master fund total NAV ─▶ Feeder `~cd7c04` (S59)
Fut_Pos              (S153)   │     ~dbeeb5# (S107-S129)│    (S67 col CT, then A)         │
Fut_CFD_PL_<CCY>     (S154-159)│     ~914e60# (S130-S143)┘                                 ▼
FX trades            (S161)   │                                             Share class / series sheets (S21-S32)
USD-JPY rates        (S145) ──┘                                             units, NAV per unit, fees, threshold
                                                                                          │
Manual entries: dividends, other costs, transfers,                                        ▼
interest, fees, subscriptions/redemptions, month-end                        Performance (S18), Reporting (S02),
true-ups                                                                    PL roll-ups (S13-S17), checks
```

All ledger, feeder and share-class sheets share the same row layout: **row = business date**, column B.
Rows up to 1552 hold frozen (typed) history; rows 1553–1629 are live formulas for the current period
(77 business days); each new date is `=WORKDAY(previous date, 1)`. A value on one sheet is combined with
another sheet's value **on the same row number**, so the row-to-date alignment across sheets is part of
the logic.

## 2. Step 1: account ledger (`S67 Master`, and one sheet per account)

There are 77 account ledger sheets: `Master` (S67), 39 `M#` sheets (S68–S106), 23 `~dbeeb5#` sheets
(S107–S129) and 14 `~914e60#` sheets (S130–S143). Each is one account or sub-portfolio *(inferred from
the sheet header "Master Fund (all acct)" and from the total formula in step 2)*. The layout below is
S67; the others carry the same blocks for fewer currencies (see
[sections/D_pl_rollup_and_monthly_variants.md](sections/D_pl_rollup_and_monthly_variants.md)).

### 2.1 Account NAV (column C)

```
NAV (C) = GAV (E)
        + Cum. lending fee (AA)             accrued stock loan fee
        + Cum. lending fee (AE)             accrued CFD interest expense
        + Interest accrued (AF)             = cum. interest receivable (AH) + cum. interest payable (AJ)
        + VM acct (AV)                      prime broker variation margin account
        + `~8369ba` cash balance JPY (CP)
        + `~8369ba` cash balance USD (CR) x FX rate (CV)

Daily PL (D) = NAV today - NAV previous day - To/From Alloc (Q)
```

### 2.2 GAV (column E)

```
GAV (E) = `~8583f0` adjustment (F)          manual
        + Cum. dividend receivable (I)
        + Cum. dividend payable (M)
        + Cash balance JPY (T)
        + Long market value JPY (X) + Short market value JPY (Y)
        + CFD unrealized PL JPY (AC)
        + Future account value JPY (AP)
        + USD value in JPY (BS)
        + HKD value in JPY (CN)
```

### 2.3 Components and where each number comes from

| Component (business note) | Columns in S67 | Rule | Source |
|---|---|---|---|
| **Cash balance, JPY** (note 1, 5) | S, T | Movement S = dividends received (G) + dividends paid (K) + other cost (O) + to/from VM acct (P) + to/from alloc (Q) + to future acct (R) + CFD realized PL (AB). Balance T = `ROUNDDOWN(T prev + S − Buy (V) + Sell (W), 2)` | G, K, O, P, Q typed; V, W from trade file |
| **Cash trades** (note 5) | V, W (JPY), AZ, BA (USD), BU, BV (HKD) | Sum of trade file settlement amount (col W) for the date, equities, buy or sell, by currency. Key: `date & "_E_~296398" & "B"/"S"` matched on trade file col B; currency on col P | `TradeFile_ALL` (S160) |
| **Cash equity market value** | X, Y (JPY), BB, BC (USD), BW, BX (HKD) | Long and short market value for the date | `Cash_~a377c3_<CCY>` (S146–S151) cols B, C, keyed by date |
| **Dividends** | G–N | Cum. receivable I = prev + accrued (H) − received (G) + adj (J). Cum. payable M = prev + accrued (L) − paid (K) + adj (N) | Typed |
| **Estimated lending** (note 2) | Z, AA | Daily stock loan fee, accumulated | `LendingFee_ALL` (S152) col B by date. One live row adds a typed amount (`+<num>`) on top |
| **CFD financing** | AD, AE | Daily CFD interest, accumulated | `LendingFee_ALL` (S152) col C by date. Same typed add-on on one row |
| **CFD PL** (note 4) | AB (realized), AC (unrealized); BD, BE (USD); BY, BZ (HKD) | Realized PL goes into cash; unrealized PL goes into GAV | `Fut_CFD_PL_<CCY>` (S154–S159) cols CD, CE by date |
| **Futures PL** (note 3) | AK (realized), AL (unrealized) | Per date | `Fut_CFD_PL_<CCY>` cols B, C by date |
| **Futures commission** | AM, BJ, CE | `−(sum of trade file col T for futures "_F_") − (same for options "_O_")` | `TradeFile_ALL` cols A, T (and AD for currency) |
| **Futures cash** | AO | `prev AO + prev commission + prev realized PL + others (AN) − prev excess/deficit (AR)`. Header marks this block as lagged (`**T-#`) | Formula; AN typed |
| **Future account value** | AP | `Fut cash (AO) + unrealized (AL) + realized (AK) + commission (AM) + net option value (AU)` | Formula; option value and cost (AS, AT) typed |
| **Estimated margin** (note 3) | AQ, AR | Required margin AQ from futures positions; Excess/Deficit AR = `ROUND(AP + AQ, 0)`; next day's "To future acct" (R) = previous AR | `Fut_Pos` (S153) col E by date. **AR is a typed number on 41 of the 77 live rows (the earliest dates) and a formula on the rest**, so the estimate appears to be replaced by an actual figure once known *(inferred)* |
| **PB variation margin** | AV | `prev − to/from VM (P) + interest (AW) + interest (AX)` | P, AW, AX typed |
| **Interest** | AG–AJ | Receivable and payable entries, accumulated | Typed |
| **USD block** | AY–BS | Cash USD (BG) = prev + CFD realized + CFD others − buy + sell. Fut cash USD (BL) = prev + realized + commission + others. USD asset value (BR) = long + short + CFD unrealized + cash + fut unrealized + fut cash. Value in JPY (BS) = `ROUND(USD assets x USDJPY, 0)` + FX position value (BQ) | As JPY block; FX rate from `USD-JPY` (S145) col B |
| **HKD block** | BT–CN | Same as USD. HKDJPY = USDJPY / (S145 col D) | As above |
| **FX trades** `~17e9ce` | BM–BQ (USD), CH–CL (HKD) | Daily JPY and foreign legs of FX trades for this account, accumulated; valued as `JPY leg + foreign leg x spot`, with a time-proportional forward adjustment derived from the previous month-end (see 2.4) | `S161` cols A (account), B (date), F, I (currency pair), S (amount) |
| **`~8369ba` cash** | CO–CR | Typed movements, accumulated, JPY and USD | Typed |

### 2.4 FX position valuation (column BQ, CL)

```
simple   = ROUND(cum JPY leg + cum USD leg x spot, 0)
m        = row of the previous month-end
d        = (bF − (bO − bM) / bN) / (bF x tB)          rate implied from four month-end cells
           tB = days in the following month / 365
t        = days from today to this month-end / 365
value    = simple                                      if bN = 0, d < 0 or d > a hard-coded cap
         = ROUND(cum JPY leg + cum USD leg x spot x (1 − d x t), 0)   otherwise
```

The four month-end cells are read from columns `AV, BG, BM, BN` in the USD version and `BN, BZ, CA, CB`
in the HKD version. These do not look like the same four quantities (for example `AV` is the VM
account), so this formula needs the owner's confirmation before it is rebuilt. See findings.

### 2.5 Expenses and fund total (S67 only, columns CS–DZ)

Each expense is a typed daily amount in USD, accumulated in USD, and converted to JPY at the day's rate:
`Cum.Fee/JPY = ROUND(Cum.Fee/USD x FX rate, 0)`.

| Expense block | Columns |
|---|---|
| `~057a31` Fee | CY, CZ, DA |
| Security `~532475` `~5d1e2b` (accrued fee + accrued tax) | DB, DC, DD |
| Audit fee payable | DE, DF, DG |
| `~0e9e1f` fee payable | DH, DI, DJ |
| Director fee payable | DK, DL, DM |
| Shareholder fee payable | DN, DO, DP |
| Admin fee | DQ, DR, DS |
| `~cafd70` fee | DT, DV, DW (DU = fund amount excluding admin fee, in USD) |
| `~0521d9` class fee payable | DX, DY, DZ |

## 3. Step 2: master fund total (S67 columns CT, CX, A)

```
Total value JPY (CT) = this account's NAV (C) + adjustment (CU, typed)
                     + NAV (col C, same row) of each account sheet S68–S105 and S107–S143
Total value USD (CS) = CT / FX rate (CV)
Total expenses JPY (CX) = sum of the cumulative JPY fee columns (DA, DD, DG, DJ, DM, DP, DS)
Master fund NAV (A) = CT + CX
```

75 account sheets are added. `S106` (an `M#` sheet with almost no typed data) is **not** in the total.

## 4. Step 3: feeder `~cd7c04` (S59)

```
GAV (G) = FX forward PL (I)                   from the two FX forward sheets S63, S64, by date
        + Margin (K)                          cumulative typed entries (J)
        + Master fund value (L)               = S67 column A, same row
        + JPY cash (R)                        prev + typed movements (M, N, P) + redemption payments (Q)
        + USD cash in JPY (X)                 USD cash (V) x rate (W)
        + expense accruals in JPY             cumulative AF, AI, AL, AO; and cumulative AW, AS
                                              excluding the current day's amounts (AV, AR)
        + `~8fd514` cost (AB) + adjustment (H)

NAV before performance fee (E) = Management fee (F) + GAV (G) + current day's expense amounts (AR, AV)
NAV (C) = E + cumulative `~3d189a` (Z) + performance fee (D)
```

- **Management fee (F)** and **performance fee (D)** are the sums, by date, of column R and column G of
  the share class sheets.
- **`~3d189a` (Z)** is the same-row sum of column M of the share class sheets.
- Feeder expenses (columns AD–AW) follow the same pattern as the master: typed USD amount, cumulative
  USD, converted to JPY.
- Rows 1633–1635 compare the feeder columns with an external statement (row number typed in B1633).
- Rows 1638–1743 hold redemption, performance fee crystallisation and year-end tables by investor
  series sheet.

## 5. Step 4: share class / series sheets (S21–S32)

Twelve live sheets, one per class and series; JPY classes (S26–S32) and USD classes (S21–S25, prefix
`~36a399`). S33–S52 are hidden sheets with the same names and typed values only, which look like
closed series kept for history *(inferred)*.

```
Weight (U)                      from the Weight sheet (S58); changes on dealing dates
GAV (S)                         = ROUND(Weight x (Feeder GAV − Feeder FX forward PL) + class FX forward PL (X), 0)
                                  + adjustment (T, typed)
Management fee (R)              = −ROUND(GAV x <rate>% / 12, 0)
`~9fe70e` fee (Q)               = feeder expense amount x Weight, on set dates
NAV before fees adjustment (P)  = R + S + Q
`~3d189a` (M)                   from the series tracking sheets (S54, S55)
NAV before performance fee (L)  = P + M               (in JPY)
  in class currency (K)         = L / exchange rate (W)         W is a typed column on JPY class sheets,
                                                                a USD-JPY lookup on USD class sheets
  per unit (J)                  = ROUND(K / units, 2 dp for USD, 0 dp for JPY)
Threshold (I)                   = start NAV per unit x (1 + hurdle rate x days elapsed / days in year)
Performance fee (G)             = −(J − I) x <rate> x units, when J > I; rounded per unit first
NAV (F)                         = K + G
Units (D)                       = prev + units issued/redeemed (C), from the Redemption sheets by class name
NAV per unit (E)                = ROUND(F / D, 2 dp for USD, 0 dp for JPY)
MTD return (A)                  = NAV per unit / NAV per unit at previous month-end − 1
```

- The management fee rate and performance fee rate are hard-coded inside the formulas.
- The threshold formula changes within the live rows (three versions in column I), switching from a
  start value on the sheet to values on the `Threshold` sheet (S53).
- USD classes get the FX forward PL of their hedging sheet times the class base weight (V).

Details of thresholds, series tracking, weights, FX forwards and subscriptions/redemptions:
[sections/C_share_class_mechanics.md](sections/C_share_class_mechanics.md).

## 6. Step 5: performance and reporting

- **Performance (S18)** looks up NAV per unit (column E) and NAV (column F) of each class sheet for the
  report date, previous week and previous month, computes weekly, monthly, year-to-date and
  inception-to-date returns, and totals AUM in JPY, USD and SGD. It has a built-in check that the class
  totals equal the AUM total.
- **Reporting (S02)**, cash reconciliations (S03–S05, S66) and P&L roll-ups (S13–S17) are described in
  [sections/B_reporting_and_cash_recon.md](sections/B_reporting_and_cash_recon.md) and
  [sections/D_pl_rollup_and_monthly_variants.md](sections/D_pl_rollup_and_monthly_variants.md).
