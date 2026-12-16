-- comp_equity_mv: market value of cash equity positions, long and short.
-- Grain: business_date x account_id x pb x currency x side. Reads: sn_stg.stg_enf_position.
-- Mirrors xc's compile_cashPos.py: main hierarchy, cash equity only, non-zero quantity,
-- market value = price x quantity x contract size, summed. Rows with no price are left out,
-- as the script's pivot leaves them out.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_comp.comp_equity_mv` AS
SELECT
  business_date,
  account_id,
  pb,
  currency,
  IF(quantity > 0, 'L', 'S')                         AS side,
  SUM(market_price * quantity * contract_size)       AS market_value,
  COUNT(*)                                           AS position_rows
FROM `project-acg-trade-recon-data.sn_stg.stg_enf_position`
WHERE hierarchy = 'MAIN'
  AND instrument_type = 'CS'
  AND quantity != 0
  AND position_date = business_date
  AND market_price * quantity * contract_size IS NOT NULL
  AND account_id IS NOT NULL AND pb IS NOT NULL AND currency IS NOT NULL
GROUP BY business_date, account_id, pb, currency, side;
