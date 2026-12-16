-- stg_enf_position: Enfusion end-of-day positions, typed. One row per position row of the report.
-- Grain: business_date x source_row. Reads: sn_raw.raw_enf_position.
-- The raw table keeps every column as text; this view names and types the ones the NAV logic uses.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_enf_position` AS
SELECT
  business_date,
  SAFE_CAST(SUBSTR(positionScenarioDateAdjusted, 1, 10) AS DATE)  AS position_date,
  customACGHierarchy                                              AS hierarchy,
  aCGToraInternalAccount                                          AS account_id,        -- MASTER<n>
  toraInternalAccount                                             AS tora_internal_account,
  UPPER(aCGToraCustodian)                                         AS pb,
  custodianAccountDisplayName                                     AS custodian_account_name,
  toraInstrumentType                                              AS instrument_type,   -- CS = cash equity
  positionInstrumentType                                          AS enf_instrument_type,
  toraSynthFlag                                                   AS synth_flag,
  positionInstrumentId                                            AS instrument_id,
  positionInstrumentDescription                                   AS instrument_description,
  bBYellow                                                        AS bb_yellow,
  rIC                                                             AS ric,
  nativeAverageCost__currency                                     AS currency,
  SAFE_CAST(notionalQuantity AS FLOAT64)                          AS quantity,
  SAFE_CAST(sODNotionalQuantity AS FLOAT64)                       AS sod_quantity,
  SAFE_CAST(quantityChange AS FLOAT64)                            AS quantity_change,
  SAFE_CAST(marketPrice AS FLOAT64)                               AS market_price,
  SAFE_CAST(nativeAverageCost AS FLOAT64)                         AS average_cost,
  SAFE_CAST(positionInstrumentContractSize AS FLOAT64)            AS contract_size,
  source_file,
  source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_enf_position`;
