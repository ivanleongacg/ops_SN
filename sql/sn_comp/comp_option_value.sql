-- comp_option_value: listed option market value, cost and realised P&L.
-- Grain: business_date x account_id x pb x currency x side. Reads: sn_stg.stg_enf_pnl.
-- Mirrors xc's compile_optPnl.py:
--   option positions in the main hierarchy
--   market value = price x |quantity| x contract size;  cost = -(average cost x quantity x contract size)
--   an option whose maturity date has passed carries no market value and no cost, on every account
--   realised = report's daily realised P&L less 2 x the day's commission, only where a realised P&L is shown
--   comms_opt_expired = book commissions, counted only on days when at least one option has matured
--   option_pnl = market value + cost
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_comp.comp_option_value` AS
WITH option_positions AS (
  SELECT
    business_date, account_id, pb, currency, custom_identifier,
    IF(quantity > 0, 'L', 'S')                       AS side,
    maturity_date <= business_date                   AS has_matured,
    market_price * ABS(quantity) * contract_size     AS market_value,
    -(average_cost * quantity * contract_size)       AS cost,
    IF(daily_realized_pnl = 0, daily_realized_pnl, daily_realized_pnl - book_daily_commissions * 2) AS realized,
    book_commissions
  FROM `project-acg-trade-recon-data.sn_stg.stg_enf_pnl`
  WHERE hierarchy = 'MAIN'
    AND instrument_type = 'OPT'
    AND position_date = business_date
),
matured_options AS (
  SELECT DISTINCT business_date, custom_identifier
  FROM option_positions
  WHERE has_matured
),
valued AS (
  SELECT
    p.business_date, p.account_id, p.pb, p.currency, p.side,
    IF(m.custom_identifier IS NULL, p.market_value, 0)  AS market_value,
    IF(m.custom_identifier IS NULL, p.cost, 0)          AS cost,
    p.realized,
    IF(d.business_date IS NULL, 0, p.book_commissions)  AS comms_opt_expired
  FROM option_positions p
  LEFT JOIN matured_options m USING (business_date, custom_identifier)
  LEFT JOIN (SELECT DISTINCT business_date FROM matured_options) d USING (business_date)
)
SELECT
  business_date, account_id, pb, currency, side,
  IFNULL(SUM(comms_opt_expired), 0)                     AS comms_opt_expired,
  IFNULL(SUM(cost), 0)                                  AS cost,
  IFNULL(SUM(market_value), 0)                          AS market_value,
  IFNULL(SUM(realized), 0)                              AS option_realized,
  IFNULL(SUM(market_value), 0) + IFNULL(SUM(cost), 0)   AS option_pnl,
  COUNT(*)                                              AS position_rows
FROM valued
WHERE account_id IS NOT NULL AND pb IS NOT NULL AND currency IS NOT NULL
GROUP BY business_date, account_id, pb, currency, side;
