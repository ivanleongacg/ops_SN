-- stg_enf_pnl: Enfusion end-of-day P&L report, typed. One row per position row of the report.
-- Grain: business_date x source_row. Reads: sn_raw.raw_enf_pnl.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_enf_pnl` AS
SELECT
  business_date,
  SAFE_CAST(SUBSTR(positionScenarioDateAdjusted, 1, 10) AS DATE)  AS position_date,
  customACGHierarchy                                              AS hierarchy,         -- MAIN, CFDEQ, ...
  aCGToraInternalAccount                                          AS account_id,        -- MASTER<n>
  toraInternalAccount                                             AS tora_internal_account,
  UPPER(aCGToraCustodian)                                         AS pb,
  aCGToraCustodian                                                AS custodian_as_reported,
  toraInstrumentType                                              AS instrument_type,   -- CS = cash equity
  toraSynthFlag                                                   AS synth_flag,        -- swp = held as CFD
  aCGCustomIdentifer                                              AS custom_identifier,
  positionInstrumentId                                            AS instrument_id,
  positionInstrumentDescription                                   AS instrument_description,
  bBYellow                                                        AS bb_yellow,
  rIC                                                             AS ric,
  SAFE_CAST(SUBSTR(positionMaturityDate, 1, 10) AS DATE)          AS maturity_date,
  nativeAverageCost__currency                                     AS currency,
  SAFE_CAST(notionalQuantity AS FLOAT64)                          AS quantity,
  SAFE_CAST(sODNotionalQuantity AS FLOAT64)                       AS sod_quantity,
  SAFE_CAST(marketPrice AS FLOAT64)                               AS market_price,
  SAFE_CAST(nativeAverageCost AS FLOAT64)                         AS average_cost,
  SAFE_CAST(positionInstrumentContractSize AS FLOAT64)            AS contract_size,
  SAFE_CAST(dailyRealizedPNL AS FLOAT64)                          AS daily_realized_pnl,
  SAFE_CAST(bookCommissions AS FLOAT64)                           AS book_commissions,
  SAFE_CAST(bookDailyCommissions AS FLOAT64)                      AS book_daily_commissions,
  source_file,
  source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_enf_pnl`;
