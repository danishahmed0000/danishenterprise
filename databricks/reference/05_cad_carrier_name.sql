-- Carrier names for the CAD app. Safe to run again: it updates names and adds new carriers.
-- The rows come from dim_carrier in insert_300_rows_databricks.sql.
CREATE TABLE IF NOT EXISTS danishenterprise.danishenterprise.cad_carrier_name (
  carrier_id STRING NOT NULL,
  carrier_name STRING NOT NULL
) COMMENT 'Carrier ID and name, one row for each carrier';

MERGE INTO danishenterprise.danishenterprise.cad_carrier_name AS t
USING (
  SELECT * FROM VALUES
    ('15300200', 'Wistelo Trans'),
    ('15300211', 'Mazorvik Logistyka'),
    ('15300222', 'Rheinfurt Cargo'),
    ('15300233', 'Bergental Spedition'),
    ('15300244', 'Velostra Freight'),
    ('15300255', 'Picardelle Transport'),
    ('15300266', 'Loiranne Logistique'),
    ('15300277', 'Costaluz Cargas'),
    ('15300288', 'Iberuta Logística'),
    ('15300299', 'Pennmoor Haulage'),
    ('15300310', 'Valpadra Trasporti'),
    ('15300321', 'Skanvika Åkeri'),
    ('15300332', 'Danurex Cargo'),
    ('15300343', 'Kombirail Europa')
  AS names(carrier_id, carrier_name)
) AS s
ON t.carrier_id = s.carrier_id
WHEN MATCHED THEN UPDATE SET carrier_name = s.carrier_name
WHEN NOT MATCHED THEN INSERT (carrier_id, carrier_name) VALUES (s.carrier_id, s.carrier_name);
