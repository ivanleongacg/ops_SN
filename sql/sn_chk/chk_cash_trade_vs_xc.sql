-- chk_cash_trade_vs_xc: comp_cash_trade against xc's offline result for cash trades (October 2026 test range).
-- Grain: business_date x account_id x pb x currency x side. One row per key found on either side.
-- result: match = every figure within 1 unit of currency.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_chk.chk_cash_trade_vs_xc` AS
WITH xc AS (
  SELECT business_date, account AS account_id, pb, ccy AS currency, side, SAFE_CAST(comms AS FLOAT64) AS commission, SAFE_CAST(notional AS FLOAT64) AS net_proceeds
  FROM `project-acg-trade-recon-data.sn_chk.expected_xc_cashtrades`
)
SELECT
  COALESCE(v.business_date, xc.business_date) AS business_date,
  COALESCE(v.account_id, xc.account_id) AS account_id,
  COALESCE(v.pb, xc.pb) AS pb,
  COALESCE(v.currency, xc.currency) AS currency,
  COALESCE(v.side, xc.side) AS side,
  v.commission AS view_commission, xc.commission AS xc_commission, v.commission - xc.commission AS diff_commission,
  v.net_proceeds AS view_net_proceeds, xc.net_proceeds AS xc_net_proceeds, v.net_proceeds - xc.net_proceeds AS diff_net_proceeds,
  CASE
    WHEN xc.business_date IS NULL THEN 'only in view'
    WHEN v.business_date IS NULL THEN 'only in xc'
    WHEN GREATEST(ABS(v.commission - xc.commission), ABS(v.net_proceeds - xc.net_proceeds)) <= 1 THEN 'match'
    ELSE 'differs'
  END AS result
FROM `project-acg-trade-recon-data.sn_comp.comp_cash_trade` v
FULL OUTER JOIN xc
  USING (business_date, account_id, pb, currency, side);
