-- stg_pb_activity: daily activity rows from the three PBs in one common set of columns.
-- Grain: one row per PB file row (delivery_date x pb x source_file x source_row).
-- delivery_date is the day the PB delivered the file; trade_date and settle_date come from the row itself.
-- row_class, is_misc, misc_reason, review, nav_column and nav_lag come from the task 2 classifier.
-- Reads: sn_raw.raw_pb_activity_gs, raw_pb_activity_ms, raw_pb_activity_nomura.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_pb_activity` AS
SELECT
  business_date AS delivery_date, 'GS' AS pb, Account_Number AS pb_account, Fund AS pb_fund,
  COALESCE(SAFE_CAST(SUBSTR(TradeDate, 1, 10) AS DATE), SAFE.PARSE_DATE('%Y%m%d', TradeDate), SAFE.PARSE_DATE('%m/%d/%Y', SUBSTR(TradeDate, 1, 10)), SAFE.PARSE_DATE('%d-%b-%Y', TradeDate), SAFE.PARSE_DATE('%d %b %Y', TradeDate)) AS trade_date, COALESCE(SAFE_CAST(SUBSTR(SettleDate, 1, 10) AS DATE), SAFE.PARSE_DATE('%Y%m%d', SettleDate), SAFE.PARSE_DATE('%m/%d/%Y', SUBSTR(SettleDate, 1, 10)), SAFE.PARSE_DATE('%d-%b-%Y', SettleDate), SAFE.PARSE_DATE('%d %b %Y', SettleDate)) AS settle_date,
  Currency AS currency, Activity AS activity, AccountType AS account_type,
  Product_Description AS product_description, ProductID AS product_id, BrokerDescription AS broker_description,
  SAFE_CAST(REPLACE(TradeQuantity, ',', '') AS FLOAT64) AS quantity, SAFE_CAST(REPLACE(TradePrice, ',', '') AS FLOAT64) AS price, SAFE_CAST(REPLACE(Interest, ',', '') AS FLOAT64) AS interest,
  SAFE_CAST(REPLACE(Commission, ',', '') AS FLOAT64) AS commission, SAFE_CAST(REPLACE(NetAmount, ',', '') AS FLOAT64) AS net_amount, Reference_Number AS pb_reference,
  class AS row_class, UPPER(is_misc) = 'TRUE' AS is_misc, misc_reason, review, nav_column, nav_lag, nav_confidence,
  source_file, source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_pb_activity_gs`
UNION ALL
SELECT
  business_date AS delivery_date, 'NOMURA' AS pb, Account_Number AS pb_account, Fund AS pb_fund,
  COALESCE(SAFE_CAST(SUBSTR(TradeDate, 1, 10) AS DATE), SAFE.PARSE_DATE('%Y%m%d', TradeDate), SAFE.PARSE_DATE('%m/%d/%Y', SUBSTR(TradeDate, 1, 10)), SAFE.PARSE_DATE('%d-%b-%Y', TradeDate), SAFE.PARSE_DATE('%d %b %Y', TradeDate)) AS trade_date, COALESCE(SAFE_CAST(SUBSTR(SettleDate, 1, 10) AS DATE), SAFE.PARSE_DATE('%Y%m%d', SettleDate), SAFE.PARSE_DATE('%m/%d/%Y', SUBSTR(SettleDate, 1, 10)), SAFE.PARSE_DATE('%d-%b-%Y', SettleDate), SAFE.PARSE_DATE('%d %b %Y', SettleDate)) AS settle_date,
  Currency AS currency, Activity AS activity, AccountType AS account_type,
  Product_Description AS product_description, ProductID AS product_id, BrokerDescription AS broker_description,
  SAFE_CAST(REPLACE(TradeQuantity, ',', '') AS FLOAT64) AS quantity, SAFE_CAST(REPLACE(TradePrice, ',', '') AS FLOAT64) AS price, SAFE_CAST(REPLACE(Interest, ',', '') AS FLOAT64) AS interest,
  SAFE_CAST(REPLACE(Commission, ',', '') AS FLOAT64) AS commission, SAFE_CAST(REPLACE(NetAmount, ',', '') AS FLOAT64) AS net_amount, Reference_Number AS pb_reference,
  class AS row_class, UPPER(is_misc) = 'TRUE' AS is_misc, misc_reason, review, nav_column, nav_lag, nav_confidence,
  source_file, source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_pb_activity_nomura`
UNION ALL
SELECT
  business_date AS delivery_date, 'MS' AS pb, Sub_Account_Number AS pb_account, Sub_Account_Name AS pb_fund,
  COALESCE(SAFE_CAST(SUBSTR(Trade_Date, 1, 10) AS DATE), SAFE.PARSE_DATE('%Y%m%d', Trade_Date), SAFE.PARSE_DATE('%m/%d/%Y', SUBSTR(Trade_Date, 1, 10)), SAFE.PARSE_DATE('%d-%b-%Y', Trade_Date), SAFE.PARSE_DATE('%d %b %Y', Trade_Date)) AS trade_date, COALESCE(SAFE_CAST(SUBSTR(Settle_Date, 1, 10) AS DATE), SAFE.PARSE_DATE('%Y%m%d', Settle_Date), SAFE.PARSE_DATE('%m/%d/%Y', SUBSTR(Settle_Date, 1, 10)), SAFE.PARSE_DATE('%d-%b-%Y', Settle_Date), SAFE.PARSE_DATE('%d %b %Y', Settle_Date)) AS settle_date,
  Settlement_CCY AS currency, Activity_Category AS activity, Account_Type AS account_type,
  Security_Description AS product_description, ISIN AS product_id, Transaction_Desc_Long AS broker_description,
  SAFE_CAST(REPLACE(Quantity, ',', '') AS FLOAT64) AS quantity, SAFE_CAST(REPLACE(Price_Settle, ',', '') AS FLOAT64) AS price, SAFE_CAST(REPLACE(Interest_Settle, ',', '') AS FLOAT64) AS interest,
  SAFE_CAST(REPLACE(Commission_Settle, ',', '') AS FLOAT64) AS commission, SAFE_CAST(REPLACE(Net_Amt_Settle, ',', '') AS FLOAT64) AS net_amount, MS_Transaction_Number AS pb_reference,
  class AS row_class, UPPER(is_misc) = 'TRUE' AS is_misc, misc_reason, review, nav_column, nav_lag, nav_confidence,
  source_file, source_row
FROM `project-acg-trade-recon-data.sn_raw.raw_pb_activity_ms`;
