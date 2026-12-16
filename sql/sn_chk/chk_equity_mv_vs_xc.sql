-- chk_equity_mv_vs_xc: comp_equity_mv against xc's offline result (October 2026 test range).
-- Grain: business_date x account_id x pb x currency x side. One row per key found on either side.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_chk.chk_equity_mv_vs_xc` AS
WITH xc AS (
  SELECT business_date, account AS account_id, pb, ccy AS currency, side, SAFE_CAST(mv AS FLOAT64) AS market_value
  FROM `project-acg-trade-recon-data.sn_chk.expected_xc_cashpos`
)
SELECT
  COALESCE(v.business_date, xc.business_date) AS business_date,
  COALESCE(v.account_id, xc.account_id)       AS account_id,
  COALESCE(v.pb, xc.pb)                       AS pb,
  COALESCE(v.currency, xc.currency)           AS currency,
  COALESCE(v.side, xc.side)                   AS side,
  v.market_value                              AS view_value,
  xc.market_value                             AS xc_value,
  v.market_value - xc.market_value            AS difference,
  CASE
    WHEN xc.business_date IS NULL THEN 'only in view'
    WHEN v.business_date IS NULL THEN 'only in xc'
    WHEN ABS(v.market_value - xc.market_value) <= 1 THEN 'match'
    WHEN ABS(v.market_value - xc.market_value) <= 0.0001 * ABS(xc.market_value) THEN 'within 0.01%'
    ELSE 'differs'
  END                                         AS result
FROM `project-acg-trade-recon-data.sn_comp.comp_equity_mv` v
FULL OUTER JOIN xc
  USING (business_date, account_id, pb, currency, side);
