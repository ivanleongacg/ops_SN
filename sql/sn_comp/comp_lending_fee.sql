-- comp_lending_fee: stock lending fee for the day, split into cash equity lending and CFD financing.
-- Grain: business_date x account_id x custodian. Reads: sn_stg.stg_lending_fee.
-- Amounts are as given in the lending fee file; no sign change or currency conversion is applied here.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_comp.comp_lending_fee` AS
SELECT
  business_date, account_id, custodian,
  SUM(IF(lending_type = 'cash', lending_fee, 0)) AS lending_cash,
  SUM(IF(lending_type = 'cfd',  lending_fee, 0)) AS lending_cfd
FROM `project-acg-trade-recon-data.sn_stg.stg_lending_fee`
GROUP BY business_date, account_id, custodian;
