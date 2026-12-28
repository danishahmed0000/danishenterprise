-- Run after installing the views. Read only.
-- 1. Weeks loaded
SELECT week_start, MEASURE(all_loads) AS all_loads, MEASURE(gap_loads) AS gap_loads
FROM danishenterprise.danishenterprise.cad_adherence_metrics
GROUP BY week_start ORDER BY week_start;
-- 2. Loads must match the source table: both numbers equal
SELECT (SELECT MEASURE(all_loads) FROM danishenterprise.danishenterprise.cad_adherence_metrics) AS metric_view_loads,
       (SELECT COUNT(*) FROM danishenterprise.danishenterprise.transportation_load
        WHERE load_status <> 'Cancelled' AND dispatch_date IS NOT NULL) AS source_loads;
-- 3. Extra cost must match the source table: both numbers equal
SELECT (SELECT MEASURE(extra_cost_eur) FROM danishenterprise.danishenterprise.cad_load_cost_metrics) AS metric_view_eur,
       (SELECT SUM(i.extra_cost_eur) FROM danishenterprise.danishenterprise.freight_cost_freight_invoice i
        JOIN danishenterprise.danishenterprise.transportation_load l ON l.load_id = i.load_id
        WHERE l.load_status <> 'Cancelled' AND l.dispatch_date IS NOT NULL) AS source_eur;
