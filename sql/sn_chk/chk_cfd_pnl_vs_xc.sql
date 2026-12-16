-- chk_cfd_pnl_vs_xc: comp_cfd_pnl against xc's offline result for CFD P&L (October 2026 test range).
-- Grain: business_date x account_id x pb x side x currency. One row per key found on either side.
-- result: match = every figure within 1 unit of currency.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_chk.chk_cfd_pnl_vs_xc` AS
WITH xc AS (
  SELECT business_date, account AS account_id, pb, side, ccy AS currency, SAFE_CAST(realized AS FLOAT64) AS realized, SAFE_CAST(unrealized AS FLOAT64) AS unrealized
  FROM `project-acg-trade-recon-data.sn_chk.expected_xc_cfdpnl`
)
SELECT
  COALESCE(v.business_date, xc.business_date) AS business_date,
  COALESCE(v.account_id, xc.account_id) AS account_id,
  COALESCE(v.pb, xc.pb) AS pb,
  COALESCE(v.side, xc.side) AS side,
  COALESCE(v.currency, xc.currency) AS currency,
  v.realized AS view_realized, xc.realized AS xc_realized, v.realized - xc.realized AS diff_realized,
  v.unrealized AS view_unrealized, xc.unrealized AS xc_unrealized, v.unrealized - xc.unrealized AS diff_unrealized,
  CASE
    WHEN xc.business_date IS NULL THEN 'only in view'
    WHEN v.business_date IS NULL THEN 'only in xc'
    WHEN GREATEST(ABS(v.realized - xc.realized), ABS(v.unrealized - xc.unrealized)) <= 1 THEN 'match'
    ELSE 'differs'
  END AS result
FROM `project-acg-trade-recon-data.sn_comp.comp_cfd_pnl` v
FULL OUTER JOIN xc
  USING (business_date, account_id, pb, side, currency);
