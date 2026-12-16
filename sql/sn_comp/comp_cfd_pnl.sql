-- comp_cfd_pnl: in-house CFD profit and loss, realised and unrealised.
-- Grain: business_date x account_id x pb x side x currency. Reads: sn_stg.stg_enf_pnl.
-- Mirrors xc's compile_cfdPnl.py:
--   positions in the CFD hierarchy, cash equity instruments held as swap, non-zero quantity
--   unrealised = (price - average cost) x |quantity| for longs, (average cost - price) x |quantity| for shorts
--   realised   = the report's daily realised P&L
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_comp.comp_cfd_pnl` AS
WITH cfd_positions AS (
  SELECT
    business_date, account_id, pb, currency,
    IF(quantity > 0, 'L', 'S') AS side,
    daily_realized_pnl         AS realized,
    IF(quantity > 0, market_price - average_cost, average_cost - market_price) * ABS(quantity) AS unrealized
  FROM `project-acg-trade-recon-data.sn_stg.stg_enf_pnl`
  WHERE hierarchy = 'CFDEQ'
    AND instrument_type = 'CS'
    AND synth_flag = 'swp'
    AND quantity != 0
    AND position_date = business_date
)
SELECT
  business_date, account_id, pb, side, currency,
  IFNULL(SUM(realized), 0)    AS realized,
  IFNULL(SUM(unrealized), 0)  AS unrealized,
  COUNT(*)                    AS position_rows
FROM cfd_positions
WHERE (realized IS NOT NULL OR unrealized IS NOT NULL)        -- a row with neither figure is left out
  AND account_id IS NOT NULL AND pb IS NOT NULL AND currency IS NOT NULL
GROUP BY business_date, account_id, pb, side, currency;
