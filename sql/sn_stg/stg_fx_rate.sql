-- stg_fx_rate: FX rate to JPY per currency per day. One row per business_date x currency.
-- rate_to_jpy = JPY for one unit of the currency (USD row = USD/JPY). JPY itself is added with rate 1.
-- Reads: sn_raw.raw_fx_rate (daily files copied from the bucket fx_rate_for_jpy).
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_fx_rate` AS
SELECT business_date, currency, SAFE_CAST(rate AS FLOAT64) AS rate_to_jpy, source_file
FROM `project-acg-trade-recon-data.sn_raw.raw_fx_rate`
UNION ALL
SELECT DISTINCT business_date, 'JPY', 1.0, source_file
FROM `project-acg-trade-recon-data.sn_raw.raw_fx_rate`;
