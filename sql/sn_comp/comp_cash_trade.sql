-- comp_cash_trade: cash moved by equity trades, with commission.
-- Grain: business_date x account_id x pb x currency x side. Reads: sn_stg.stg_enf_trade.
-- Mirrors xc's compile_tradesCash.py: main hierarchy, equity trades, trade date = business date,
-- net proceeds and commission summed by settlement currency and side (B or S).
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_comp.comp_cash_trade` AS
SELECT
  business_date, account_id, pb,
  settle_currency               AS currency,
  side,
  IFNULL(SUM(commission), 0)    AS commission,
  IFNULL(SUM(net_proceeds), 0)  AS net_proceeds,
  COUNT(*)                      AS trade_rows
FROM `project-acg-trade-recon-data.sn_stg.stg_enf_trade`
WHERE hierarchy = 'MAIN'
  AND enf_instrument_type = 'Equity'
  AND trade_date = business_date
  AND (commission IS NOT NULL OR net_proceeds IS NOT NULL)
  AND account_id IS NOT NULL AND pb IS NOT NULL AND settle_currency IS NOT NULL AND side IS NOT NULL
GROUP BY business_date, account_id, pb, currency, side;
