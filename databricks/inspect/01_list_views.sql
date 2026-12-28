-- Lists every view and metric view in the schema with its columns. Read only.
SELECT t.table_name, t.table_type, c.column_name, c.full_data_type
FROM danishenterprise.information_schema.tables t
JOIN danishenterprise.information_schema.columns c
  ON c.table_schema = t.table_schema AND c.table_name = t.table_name
WHERE t.table_schema = 'danishenterprise'
  AND t.table_type NOT IN ('MANAGED', 'EXTERNAL')
ORDER BY t.table_name, c.ordinal_position;
