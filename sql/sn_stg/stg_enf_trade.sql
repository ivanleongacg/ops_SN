-- stg_enf_trade: Enfusion trade blotter, typed. One row per trade allocation row of the report.
-- Grain: business_date x source_row. Reads: sn_raw.raw_enf_trade.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_enf_trade` AS
SELECT
  business_date,
  SAFE_CAST(SUBSTR(tradeDate, 1, 10) AS DATE)                     AS trade_date,
  SAFE_CAST(SUBSTR(settleDate, 1, 10) AS DATE)                    AS settle_date,
  tradeId                                                         AS trade_id,
  customACGHierarchy                                              AS hierarchy,
  aCGToraInternalAccount                                          AS account_id,        -- MASTER<n>
  UPPER(aCGToraCustodian)                                         AS pb,
  aCGToraCustodian                                                AS custodian_as_reported,
  instrumentType                                                  AS enf_instrument_type,  -- Equity, Future, ...
  tradeTransactionType                                            AS transaction_type,     -- Buy, Sell, ...
  SUBSTR(tradeTransactionType, 1, 1)                              AS side,                 -- first letter
  instrumentId                                                    AS instrument_id,
  instrumentDescription                                           AS instrument_description,
  bBYellow                                                        AS bb_yellow,
  rIC                                                             AS ric,
  tradeCurrency                                                   AS trade_currency,
  settleCurrency                                                  AS settle_currency,
  SAFE_CAST(notionalQuantity AS FLOAT64)                          AS quantity,
  SAFE_CAST(tradePrice AS FLOAT64)                                AS trade_price,
  SAFE_CAST(netTradePrice AS FLOAT64)                             AS net_trade_price,
  SAFE_CAST(tradingNotionalNetProceeds AS FLOAT64)                AS net_proceeds,
  SAFE_CAST(grossTradeCommisions AS FLOAT64)                      AS commission,
  SAFE_CAST(grossFees AS FLOAT64)                                 AS fees,
  SAFE_CAST(grossTaxes AS FLOAT64)                                AS taxes,
  source_file,
  source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_enf_trade`;
