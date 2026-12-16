-- stg_lending_fee: daily lending fee file, typed. One row per business_date x custodian x account x lending type.
-- lending_type: 'cfd' for the CFD (swap) column of the file, 'cash' for the other column.
-- Reads: sn_raw.raw_lending_fee.
CREATE OR REPLACE VIEW `project-acg-trade-recon-data.sn_stg.stg_lending_fee` AS
SELECT
  business_date,
  fund                                   AS account_id,     -- MASTER<n>
  UPPER(custodian)                       AS custodian,
  asset_type                             AS asset_type_as_reported,
  IF(REGEXP_CONTAINS(LOWER(asset_type), r'cfd|swap'), 'cfd', 'cash') AS lending_type,
  SAFE_CAST(lending_fee AS FLOAT64)      AS lending_fee,
  source_file
FROM `project-acg-trade-recon-data.sn_raw.raw_lending_fee`;
