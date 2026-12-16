# Enfusion Report API: how S_N uses it

Working reference for pulling saved Enfusion reports over the API. It combines two pages of the
Enfusion developer portal (Report API, and Guides > Report Parameters Reference, both behind the
portal login, read on 16 Dec 2026) with what was tested against the S_N reports on 15 and 16 Dec 2026.
The portal marks the parameters guide as a draft pending confirmation by Enfusion engineering, so
treat anything under "Not tested" as unverified.

The pull script is `tools\enfusion\pull_reports.py`.

## Calls

| Step | Call | Notes |
|---|---|---|
| Token | `GET /auth/authentication/generateSecureAPIToken` with Basic auth | Returns the token as plain text |
| Run a report | `GET /api/reports?report=<path>` with `Authorization: Bearer <token>` | Snapshot at the time of the call |
| Run with row filter | `POST /api/reports/prefilter?report=<path>` with a JSON body of column filter expressions | Not tested |
| Search reports | `GET /api/reports/search` | Not tested |

Host: `webservices.enfusionsystems.com`.

- **Report path**: `shared/...` for All Reports, `user/...` for My Reports. The rest is the part after
  `name=` in the report's "Copy Web Service URL" link in the Enfusion application.
- **Response**: JSON `{"rows": [ {field: {"value": ...}, ...} ]}`.
- **`includeMetaData=true`**: adds `tableMetadata`, which describes the columns only (name, data type,
  date format). It does not show the report's saved parameters. Tested.
- **`includeTotals=true`**: adds a totals row. Not tested.
- **The mobile `exportReport` URL** copied from the application returns HTTP 401 with an API token.
  Use `/api/reports` with the same report path. Tested.

## Date and other filters

Filters are ordinary query parameters. The names depend on the report type, which is given by the
file extension of the report path.

**Dates must be written MM/dd/yyyy.** A date in another format, or an unknown parameter name, is
ignored without an error and the report runs on its saved settings. Tested: `valueDate=2026-10-01`
returned the saved date; `valueDate=10/01/2026` returned 01 Oct 2026.

| Report type | Extension | Date parameters | Other parameters |
|---|---|---|---|
| Position Report | `.ppr` | `valueDate` | `instrumentId`, `financialSubType`, `legalEntityId`, `accountId`, `bookId`, `nodeId`, `dealId`, `positionBlock`, `trsId`, `marketEnvironmentId`, `portfolioGroupId` |
| Trade Blotter | `.trb` | `tradeDateFrom`, `tradeDateTo`, `tradeModifiedDateFrom`, `tradeModifiedDateTo` | `tradeId`, `legalEntityId`, `marketEnvironmentId`, `portfolioGroupId`, `recalculateCommissions`, `accountId`, `bookId`, `nodeId`, `instrumentId` |
| Market Rates | not stated in the guide | `fromDate`, `toDate` | none |
| Trade Valuation Report | not stated | `valueDate` | as Position Report, plus benchmark, NAV source and expand options |
| Position Cash Flow | not stated | `valueDate` | `accountId`, `portfolioGroupId` |
| Corporate Action Report | not stated | `fromDate`, `toDate` (effective date) | `instrumentId`, `trsId`, `accountId`, `legalEntityId`, `portfolioGroupId`, `bookId`, `nodeId`, `corporateActionType`, `resolveData` |
| Order Blotter | `.orb` | `fromDate`, `toDate` | `instrumentId`, `orderId`, `marketEnvironmentId`, `clOrdId` |
| GL Cash Balances, GL Balance Sheet | not stated | `valueDate` | `generalLedgerId`, `portfolioGroupId` |
| GL Position, GL Income Statement, GL Trial Balances | not stated | `period`, `fromDate`, `toDate` | `generalLedgerId`, `portfolioGroupId` |
| General Ledger Cash Activity, Distribution Line | not stated | `period`, `fromDate`, `toDate` | `glId`, `glParentAccountId`, `glAccountId`, `portfolioGroupId` |
| Cash Ladder Report | not stated | `fromDate`, `numberOfWeekdays`, `excludeWeekends` | `legalEntityId`, cash source and mode options, `portfolioGroupId` |
| Instrument | not stated | none | `instrumentId` (required), `marketEnvironmentId` |

Rules from the guide:
- **Multiple values**: repeat the key (`accountId=1&accountId=2`) for the ID filters.
- **Mutually exclusive**: on Position Report, `legalEntityId` and `accountId` cannot be sent together.
- **`nodeId`**: IDs joined by a comma in one value intersect; separate values union.
- **Relative dates**: the guide lists values such as `PreviousBusinessDate`, `Today`, `Latest`,
  `TMinusTwo`, `StartOfMonth`, and says "some" date parameters accept them. Which ones is not stated.
  Not tested.

## The five S_N reports

All sit under `shared/GCP-Data/Dev/`. "Without a date" is what the report returned on 15 Dec 2026.

| Report | Type | Without a date | With a date | Result of the test on 16 Dec 2026 |
|---|---|---|---|---|
| `EOD_Daily_Pos_Dev.ppr` | Position Report | Saved date (20 Nov 2026) | `valueDate` | 01 Oct 2026 returned, 24,759 rows, one position date |
| `EOD_Daily_PnL_Dev.ppr` | Position Report | Saved date (13 Oct 2026) | `valueDate` | 01 Oct 2026 returned, 24,759 rows, one position date |
| `EOD_Trades_Ops_Dev.trb` | Trade Blotter | Today's trades | `tradeDateFrom`, `tradeDateTo` | 01 Oct 2026 returned, 1,704 rows, one trade date |
| `EOD_FX_PBD_Dev.mdq` | Market data query | History from 01 Oct 2026 | `fromDate`, `toDate` | 30 Sep 2026 returned, 161 rows, one date |
| `EOD_Pricing_Ops_Dev.ptr` | Pricing report | Today's snapshot | none known | The guide has no section for this type |

- The `.mdq` extension is not named in the guide. `fromDate` and `toDate` (the Market Rates
  parameters) worked on it.
- The row counts for a past date come from a report run today. Whether they equal the files exported
  from the Enfusion application on the day has not been compared.

## Using the pull script

```
python tools\enfusion\pull_reports.py --list
python tools\enfusion\pull_reports.py --date 2026-10-01
python tools\enfusion\pull_reports.py --date 2026-10-01 --only EOD_Daily_Pos_Dev --structure
```

- `--date` takes YYYY-MM-DD and converts it to the format Enfusion needs. The pricing report is
  skipped when a date is given.
- Files are saved as delivered to `private_data\enfusion_reports\pulled`, with the business date in
  the name. The positions and P&L reports are about 40 MB and 70 MB per date.
- Credentials are read from GCP Secret Manager into memory for each run and are not written anywhere.

## Open points

- Whether relative date values work on `valueDate`, which would let a scheduled daily pull run
  without a computed date. Computing the date in the script avoids the question.
- A date parameter for the pricing report.
- Whether a report run today for a past date matches what was exported on that date (late trade
  amendments, price corrections).
