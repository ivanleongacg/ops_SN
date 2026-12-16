-- stg_margin: daily margin result file, typed. One row per business_date x margin account.
-- Where a day has more than one file, the table already holds the last file only.
-- Reads: sn_raw.raw_margin_result.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_margin` AS
SELECT
  business_date,
  AccountID                              AS margin_account_id,
  AccountName                            AS margin_account_name,
  ParentPortfolioID                      AS parent_portfolio_id,
  ClearingFirmID                         AS clearing_firm_id,
  Currency                               AS currency,
  CustomerAccountType                    AS customer_account_type,
  SAFE_CAST(REPLACE(VaRMargin, ',', '') AS FLOAT64)                       AS var_margin,
  SAFE_CAST(REPLACE(Add_onCharge, ',', '') AS FLOAT64)                    AS add_on_charge,
  SAFE_CAST(REPLACE(MarginRequirement, ',', '') AS FLOAT64)               AS margin_requirement,
  SAFE_CAST(REPLACE(Ref_NetOptionValue, ',', '') AS FLOAT64)              AS net_option_value,
  source_file, source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_margin_result`;
