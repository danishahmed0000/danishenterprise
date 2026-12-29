-- Replace APP_CLIENT_ID with the app's service principal client ID (a UUID),
-- shown on the app's Authorization tab. The app needs no access to the source tables.
GRANT USE CATALOG ON CATALOG danishenterprise TO `APP_CLIENT_ID`;
GRANT USE SCHEMA ON SCHEMA danishenterprise.danishenterprise TO `APP_CLIENT_ID`;
GRANT SELECT ON VIEW danishenterprise.danishenterprise.transportation_load_metric_view TO `APP_CLIENT_ID`;
GRANT SELECT ON TABLE danishenterprise.danishenterprise.cad_carrier_name TO `APP_CLIENT_ID`;
GRANT SELECT ON VIEW danishenterprise.danishenterprise.cad_adherence_metrics TO `APP_CLIENT_ID`;
GRANT SELECT ON VIEW danishenterprise.danishenterprise.cad_tender_metrics TO `APP_CLIENT_ID`;
GRANT SELECT ON VIEW danishenterprise.danishenterprise.cad_load_cost_metrics TO `APP_CLIENT_ID`;
-- Only when the decision record is switched on:
-- GRANT SELECT, MODIFY ON TABLE danishenterprise.danishenterprise.cad_decision_ledger TO `APP_CLIENT_ID`;
