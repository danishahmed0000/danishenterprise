-- One row per lane, week and carrier. Weeks start on Monday, by dispatch date.
-- An allocation counts for a week when it is valid on that week's Thursday.
CREATE OR REPLACE VIEW danishenterprise.danishenterprise.cad_lane_week_carrier AS
WITH loads AS (
  SELECT lane_id, carrier_id, origin_site_id, CAST(dispatch_date AS DATE) AS dispatch_date,
         CAST(DATE_TRUNC('WEEK', dispatch_date) AS DATE) AS week_start,
         COALESCE(is_spot, FALSE) AS is_spot
  FROM danishenterprise.danishenterprise.transportation_load
  WHERE load_status <> 'Cancelled' AND dispatch_date IS NOT NULL
),
lane_weeks AS (
  SELECT lane_id, week_start, MAX(origin_site_id) AS origin_site_id,
         MAX(dispatch_date) AS latest_dispatch_date, COUNT(*) AS lane_loads
  FROM loads
  GROUP BY lane_id, week_start
),
allocated AS (
  SELECT w.lane_id, w.week_start, a.carrier_id,
         MIN(CAST(a.allocation_rank AS INT)) AS allocation_rank, SUM(CAST(a.award_pct AS DOUBLE)) AS award_pct
  FROM lane_weeks w
  JOIN danishenterprise.danishenterprise.freight_cost_lane_allocation a
    ON a.lane_id = w.lane_id
   AND DATE_ADD(w.week_start, 3) BETWEEN CAST(a.effective_date AS DATE) AND CAST(a.expiration_date AS DATE)
  GROUP BY w.lane_id, w.week_start, a.carrier_id
),
taken AS (
  SELECT lane_id, week_start, carrier_id,
         SUM(CASE WHEN is_spot THEN 0 ELSE 1 END) AS contract_loads,
         SUM(CASE WHEN is_spot THEN 1 ELSE 0 END) AS spot_loads
  FROM loads
  GROUP BY lane_id, week_start, carrier_id
),
pairs AS (
  SELECT lane_id, week_start, carrier_id FROM allocated
  UNION
  SELECT lane_id, week_start, carrier_id FROM taken
),
lanes_with_allocation AS (
  SELECT DISTINCT lane_id, week_start FROM allocated
)
SELECT p.lane_id, p.week_start, p.carrier_id, w.origin_site_id,
       w.latest_dispatch_date, w.lane_loads,
       l.lane_id IS NOT NULL AS lane_has_allocation,
       a.allocation_rank,
       COALESCE(a.award_pct, 0) AS award_pct,
       COALESCE(a.award_pct, 0) * w.lane_loads AS expected_loads,
       COALESCE(t.contract_loads, 0) AS contract_loads,
       COALESCE(t.spot_loads, 0) AS spot_loads,
       GREATEST(COALESCE(a.award_pct, 0) * w.lane_loads - COALESCE(t.contract_loads, 0), 0) AS gap_loads
FROM pairs p
JOIN lane_weeks w ON w.lane_id = p.lane_id AND w.week_start = p.week_start
LEFT JOIN lanes_with_allocation l ON l.lane_id = p.lane_id AND l.week_start = p.week_start
LEFT JOIN allocated a ON a.lane_id = p.lane_id AND a.week_start = p.week_start AND a.carrier_id = p.carrier_id
LEFT JOIN taken t ON t.lane_id = p.lane_id AND t.week_start = p.week_start AND t.carrier_id = p.carrier_id;
