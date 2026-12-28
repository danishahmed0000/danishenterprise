CREATE OR REPLACE VIEW danishenterprise.danishenterprise.cad_load_cost_metrics
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: danishenterprise.danishenterprise.cad_load_cost
comment: "Load cost against contract, spot use and rate set-up."
dimensions:
  - name: week_start
    expr: "week_start"
    comment: "Monday of the dispatch week"
  - name: lane_id
    expr: "lane_id"
    comment: "Lane"
  - name: carrier_id
    expr: "carrier_id"
    comment: "Carrier"
  - name: load_id
    expr: "load_id"
    comment: "Load, for evidence only"
  - name: origin_site_id
    expr: "origin_site_id"
    comment: "Shipping site"
  - name: equipment_type_id
    expr: "equipment_type_id"
    comment: "Equipment used"
  - name: is_spot
    expr: "is_spot"
    comment: "True when bought outside the contract"
  - name: main_carrier_id
    expr: "main_carrier_id"
    comment: "Carrier with allocation rank 1"
  - name: rate_check
    expr: "rate_check"
    comment: "Whether the main carrier has a valid rate for the equipment used"
measures:
  - name: loads
    expr: "COUNT(1)"
    comment: "Loads moved"
  - name: spot_loads
    expr: "COUNT(1) FILTER (WHERE is_spot)"
    comment: "Loads bought on the spot market"
  - name: loads_without_invoice
    expr: "COUNT(1) FILTER (WHERE NOT has_invoice)"
    comment: "Loads whose cost is not known yet"
  - name: invoice_eur
    expr: "SUM(invoice_eur)"
    comment: "Invoiced cost in EUR"
  - name: contract_eur
    expr: "SUM(contract_eur)"
    comment: "Contract reference cost in EUR"
  - name: extra_cost_eur
    expr: "SUM(extra_cost_eur)"
    comment: "Cost above contract, all reasons"
  - name: spot_cost_eur
    expr: "SUM(invoice_eur) FILTER (WHERE is_spot)"
    comment: "Invoiced cost of spot loads"
  - name: spot_extra_cost_eur
    expr: "SUM(extra_cost_eur) FILTER (WHERE is_spot)"
    comment: "Part of extra cost that comes from spot loads. Never add the two."
$$;
