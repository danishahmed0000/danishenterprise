-- Optional. One row for each decision made in the app. Rows are added, never changed.
-- The columns follow schemas/ledger-record.schema.json.
CREATE TABLE IF NOT EXISTS danishenterprise.danishenterprise.cad_decision_ledger (
  case_id STRING NOT NULL,
  use_case STRING NOT NULL,
  skill STRING NOT NULL,
  skill_version STRING NOT NULL,
  autonomy STRING NOT NULL,
  evidence STRING NOT NULL COMMENT 'JSON shown to the approver',
  draft STRING,
  edited_by_approver BOOLEAN,
  decision STRING NOT NULL COMMENT 'approved, edited or rejected',
  decided_by STRING NOT NULL,
  decided_at TIMESTAMP NOT NULL,
  result STRING NOT NULL
) COMMENT 'CAD decisions made in the app';
