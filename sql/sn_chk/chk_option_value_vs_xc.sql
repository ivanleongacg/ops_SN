-- chk_option_value_vs_xc: comp_option_value against xc's offline result for option P&L (October 2026 test range).
-- Grain: business_date x account_id x pb x currency x side. One row per key found on either side.
-- result: match = every figure within 1 unit of currency. ok_<figure> shows which figure is off.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_chk.chk_option_value_vs_xc` AS
WITH xc AS (
  SELECT business_date, account AS account_id, pb, currency, side,
         SAFE_CAST(comms_opt_expired AS FLOAT64) AS comms_opt_expired, SAFE_CAST(cost AS FLOAT64) AS cost, SAFE_CAST(mv AS FLOAT64) AS market_value, SAFE_CAST(option_realized AS FLOAT64) AS option_realized, SAFE_CAST(option_pnl AS FLOAT64) AS option_pnl
  FROM `project-acg-trade-recon-data.sn_chk.expected_xc_optpnl`
)
SELECT
  COALESCE(v.business_date, xc.business_date) AS business_date,
  COALESCE(v.account_id, xc.account_id) AS account_id,
  COALESCE(v.pb, xc.pb) AS pb,
  COALESCE(v.currency, xc.currency) AS currency,
  COALESCE(v.side, xc.side) AS side,
  v.comms_opt_expired AS view_comms_opt_expired, xc.comms_opt_expired AS xc_comms_opt_expired, v.comms_opt_expired - xc.comms_opt_expired AS diff_comms_opt_expired,
  v.cost AS view_cost, xc.cost AS xc_cost, v.cost - xc.cost AS diff_cost,
  v.market_value AS view_market_value, xc.market_value AS xc_market_value, v.market_value - xc.market_value AS diff_market_value,
  v.option_realized AS view_option_realized, xc.option_realized AS xc_option_realized, v.option_realized - xc.option_realized AS diff_option_realized,
  v.option_pnl AS view_option_pnl, xc.option_pnl AS xc_option_pnl, v.option_pnl - xc.option_pnl AS diff_option_pnl,
  ABS(v.comms_opt_expired - xc.comms_opt_expired) <= 1 AS ok_comms_opt_expired,
  ABS(v.cost - xc.cost) <= 1 AS ok_cost,
  ABS(v.market_value - xc.market_value) <= 1 AS ok_market_value,
  ABS(v.option_realized - xc.option_realized) <= 1 AS ok_option_realized,
  ABS(v.option_pnl - xc.option_pnl) <= 1 AS ok_option_pnl,
  CASE
    WHEN xc.business_date IS NULL THEN 'only in view'
    WHEN v.business_date IS NULL THEN 'only in xc'
    WHEN GREATEST(ABS(v.comms_opt_expired - xc.comms_opt_expired), ABS(v.cost - xc.cost), ABS(v.market_value - xc.market_value), ABS(v.option_realized - xc.option_realized), ABS(v.option_pnl - xc.option_pnl)) <= 1 THEN 'match'
    ELSE 'differs'
  END AS result
FROM `project-acg-trade-recon-data.sn_comp.comp_option_value` v
FULL OUTER JOIN xc
  USING (business_date, account_id, pb, currency, side);
