-- comp_futures_pnl: in-house futures profit and loss, with futures and option trade costs.
-- Grain: business_date x position_key x account_id x pb x currency x side.
-- Reads: sn_stg.stg_enf_pnl (futures positions), sn_stg.stg_enf_trade (futures and option trades).
-- Mirrors xc's compile_futPnl.py, step by step:
--   1. fo_trades          futures and listed option trades of the day, main hierarchy
--   2. trade_costs        commission, option cost and option premium per trade key and currency
--   3. commission_rate    commission per contract for each instrument (the last trade of the day)
--   4. traded_quantity    quantity traded per account, instrument and side
--   5. futures_positions  futures positions; unrealised = price move x |quantity| x contract size
--   6. with_realized      realised = report's daily realised P&L + 2 x commission per contract x quantity closed,
--                         only where the report shows a realised P&L
--   7. position_pnl       summed per position key, currency and side
--   8. the two results joined on key, account, PB and currency; a figure missing on one side is 0
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_comp.comp_futures_pnl` AS
WITH fo_trades AS (
  SELECT
    business_date, source_row, trade_date, account_id, custodian_as_reported, pb, settle_currency, ric, bb_yellow, side,
    enf_instrument_type, quantity, commission, fees, net_proceeds,
    CONCAT(account_id, '|', custodian_as_reported, '|', bb_yellow) AS trade_key
  FROM `project-acg-trade-recon-data.sn_stg.stg_enf_trade`
  WHERE hierarchy = 'MAIN'
    AND enf_instrument_type IN ('Future', 'Listed Option')
),
trade_costs AS (
  SELECT
    business_date, trade_key AS position_key, account_id, pb, settle_currency AS currency,
    SUM(IF(enf_instrument_type = 'Future', IFNULL(commission, 0), 0))                              AS comms_fut,
    SUM(IF(enf_instrument_type = 'Listed Option', IFNULL(commission, 0), 0))                       AS comms_opt,
    SUM(IF(enf_instrument_type = 'Listed Option', IFNULL(net_proceeds, 0), 0))                     AS cost_opt,
    SUM(IF(enf_instrument_type = 'Listed Option', IFNULL(net_proceeds - commission, 0), 0))        AS opt_premium
  FROM fo_trades
  WHERE trade_key IS NOT NULL AND trade_date IS NOT NULL AND settle_currency IS NOT NULL
  GROUP BY business_date, trade_key, account_id, trade_date, pb, settle_currency
),
commission_rate AS (
  SELECT
    business_date, bb_yellow,
    ARRAY_AGG(SAFE_DIVIDE(ABS(commission), ABS(quantity)) ORDER BY source_row DESC LIMIT 1)[OFFSET(0)] AS commission_per_contract
  FROM fo_trades
  WHERE bb_yellow IS NOT NULL
  GROUP BY business_date, bb_yellow
),
traded_quantity AS (
  SELECT
    business_date, account_id, bb_yellow, side,
    ARRAY_AGG(quantity ORDER BY trade_key, trade_date, custodian_as_reported, settle_currency, ric LIMIT 1)[OFFSET(0)] AS quantity
  FROM (
    SELECT business_date, trade_key, account_id, trade_date, custodian_as_reported, settle_currency, ric, bb_yellow, side,
           SUM(quantity) AS quantity
    FROM fo_trades
    WHERE trade_key IS NOT NULL AND trade_date IS NOT NULL AND settle_currency IS NOT NULL
      AND ric IS NOT NULL AND side IS NOT NULL AND quantity IS NOT NULL
    GROUP BY business_date, trade_key, account_id, trade_date, custodian_as_reported, settle_currency, ric, bb_yellow, side
  )
  GROUP BY business_date, account_id, bb_yellow, side
),
futures_positions AS (
  SELECT
    business_date, account_id, tora_internal_account, custodian_as_reported, pb, currency, custom_identifier,
    CONCAT(tora_internal_account, '|', custodian_as_reported, '|', custom_identifier) AS position_key,
    IF(quantity > 0, 'L', 'S')                          AS side,
    IF(IFNULL(sod_quantity, 0) > 0, 'S', 'B')           AS closing_side,    -- a long at start of day is closed by a sell
    daily_realized_pnl,
    IF(quantity > 0, market_price - average_cost, average_cost - market_price) * ABS(quantity) * contract_size AS unrealized
  FROM `project-acg-trade-recon-data.sn_stg.stg_enf_pnl`
  WHERE hierarchy = 'MAIN'
    AND instrument_type = 'FUT'
    AND position_date = business_date
),
with_realized AS (
  SELECT
    p.*,
    IF(p.daily_realized_pnl = 0,
       p.daily_realized_pnl,
       p.daily_realized_pnl + r.commission_per_contract * 2 * q.quantity) AS realized
  FROM futures_positions p
  LEFT JOIN commission_rate r
    ON r.business_date = p.business_date AND r.bb_yellow = p.custom_identifier
  LEFT JOIN traded_quantity q
    ON q.business_date = p.business_date AND q.account_id = p.tora_internal_account
   AND q.bb_yellow = p.custom_identifier AND q.side = p.closing_side
),
position_pnl AS (
  SELECT
    business_date, position_key, account_id, pb, currency, side,
    IFNULL(SUM(realized), 0)   AS realized,
    IFNULL(SUM(unrealized), 0) AS unrealized
  FROM with_realized
  WHERE (realized IS NOT NULL OR unrealized IS NOT NULL)
    AND position_key IS NOT NULL AND account_id IS NOT NULL AND currency IS NOT NULL
  GROUP BY business_date, position_key, account_id, pb, currency, side
)
SELECT
  business_date, position_key, account_id, pb, currency,
  IFNULL(p.side, '0')        AS side,           -- trade costs with no position carry side 0, as in xc's file
  IFNULL(p.realized, 0)      AS realized,
  IFNULL(p.unrealized, 0)    AS unrealized,
  IFNULL(t.comms_fut, 0)     AS comms_fut,
  IFNULL(t.comms_opt, 0)     AS comms_opt,
  IFNULL(t.cost_opt, 0)      AS cost_opt,
  IFNULL(t.opt_premium, 0)   AS opt_premium
FROM position_pnl p
FULL OUTER JOIN trade_costs t
  USING (business_date, position_key, account_id, pb, currency);
