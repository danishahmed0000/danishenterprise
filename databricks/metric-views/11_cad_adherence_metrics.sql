CREATE OR REPLACE VIEW danishenterprise.danishenterprise.cad_adherence_metrics
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: danishenterprise.danishenterprise.cad_lane_week_carrier
comment: "Contract allocation against loads taken, by lane, carrier and week."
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
  - name: origin_site_id
    expr: "origin_site_id"
    comment: "Shipping site"
  - name: allocation_rank
    expr: "allocation_rank"
    comment: "1 is the main carrier; empty means no allocation"
  - name: lane_has_allocation
    expr: "lane_has_allocation"
    comment: "False when no allocation is on file for the lane"
measures:
  - name: expected_loads
    expr: "SUM(expected_loads)"
    comment: "Allocation share times the lane's loads. Can be a fraction."
  - name: contract_loads
    expr: "SUM(contract_loads)"
    comment: "Loads taken at contract. Spot loads are left out."
  - name: spot_loads
    expr: "SUM(spot_loads)"
    comment: "Spot loads taken by the carrier"
  - name: gap_loads
    expr: "SUM(gap_loads)"
    comment: "Expected minus contract loads, never below zero for a week. Do not add to rejected loads."
  - name: all_loads
    expr: "SUM(contract_loads + spot_loads)"
    comment: "All loads moved"
  - name: adherence_pct
    expr: "100.0 * SUM(contract_loads) / NULLIF(SUM(expected_loads), 0)"
    comment: "Contract loads as a percentage of expected loads"
  - name: gap_pct
    expr: "100.0 * SUM(gap_loads) / NULLIF(SUM(expected_loads), 0)"
    comment: "Gap as a percentage of expected loads"
  - name: latest_day
    expr: "MAX(latest_dispatch_date)"
    comment: "Latest dispatch date loaded; tells which weeks are closed"
$$;
