-- chk_futures_pnl_vs_xc: comp_futures_pnl against xc's offline result for futures P&L (October 2026 test range).
-- Grain: business_date x position_key x account_id x pb x currency x side. One row per key found on either side.
-- result: match = every figure within 1 unit of currency. ok_<figure> shows which figure is off.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_chk.chk_futures_pnl_vs_xc` AS
WITH xc AS (
  SELECT business_date, key AS position_key, account AS account_id, pb, currency, side,
         SAFE_CAST(realized AS FLOAT64) AS realized, SAFE_CAST(unrealized AS FLOAT64) AS unrealized, SAFE_CAST(comms_fut AS FLOAT64) AS comms_fut, SAFE_CAST(comms_opt AS FLOAT64) AS comms_opt, SAFE_CAST(cost_opt AS FLOAT64) AS cost_opt, SAFE_CAST(opt_premium AS FLOAT64) AS opt_premium
  FROM `project-acg-trade-recon-data.sn_chk.expected_xc_futpnl`
)
SELECT
  COALESCE(v.business_date, xc.business_date) AS business_date,
  COALESCE(v.position_key, xc.position_key) AS position_key,
  COALESCE(v.account_id, xc.account_id) AS account_id,
  COALESCE(v.pb, xc.pb) AS pb,
  COALESCE(v.currency, xc.currency) AS currency,
  COALESCE(v.side, xc.side) AS side,
  v.realized AS view_realized, xc.realized AS xc_realized, v.realized - xc.realized AS diff_realized,
  v.unrealized AS view_unrealized, xc.unrealized AS xc_unrealized, v.unrealized - xc.unrealized AS diff_unrealized,
  v.comms_fut AS view_comms_fut, xc.comms_fut AS xc_comms_fut, v.comms_fut - xc.comms_fut AS diff_comms_fut,
  v.comms_opt AS view_comms_opt, xc.comms_opt AS xc_comms_opt, v.comms_opt - xc.comms_opt AS diff_comms_opt,
  v.cost_opt AS view_cost_opt, xc.cost_opt AS xc_cost_opt, v.cost_opt - xc.cost_opt AS diff_cost_opt,
  v.opt_premium AS view_opt_premium, xc.opt_premium AS xc_opt_premium, v.opt_premium - xc.opt_premium AS diff_opt_premium,
  ABS(v.realized - xc.realized) <= 1 AS ok_realized,
  ABS(v.unrealized - xc.unrealized) <= 1 AS ok_unrealized,
  ABS(v.comms_fut - xc.comms_fut) <= 1 AS ok_comms_fut,
  ABS(v.comms_opt - xc.comms_opt) <= 1 AS ok_comms_opt,
  ABS(v.cost_opt - xc.cost_opt) <= 1 AS ok_cost_opt,
  ABS(v.opt_premium - xc.opt_premium) <= 1 AS ok_opt_premium,
  CASE
    WHEN xc.business_date IS NULL THEN 'only in view'
    WHEN v.business_date IS NULL THEN 'only in xc'
    WHEN GREATEST(ABS(v.realized - xc.realized), ABS(v.unrealized - xc.unrealized), ABS(v.comms_fut - xc.comms_fut), ABS(v.comms_opt - xc.comms_opt), ABS(v.cost_opt - xc.cost_opt), ABS(v.opt_premium - xc.opt_premium)) <= 1 THEN 'match'
    ELSE 'differs'
  END AS result
FROM `project-acg-trade-recon-data.sn_comp.comp_futures_pnl` v
FULL OUTER JOIN xc
  USING (business_date, position_key, account_id, pb, currency, side);
