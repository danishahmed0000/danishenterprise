-- One row per load: cost, contract reference, and whether the main allocated
-- carrier has a valid rate for the equipment that was used.
CREATE OR REPLACE VIEW danishenterprise.danishenterprise.cad_load_cost AS
WITH loads AS (
  SELECT load_id, lane_id, carrier_id, origin_site_id, equipment_type_id,
         CAST(dispatch_date AS DATE) AS dispatch_date,
         CAST(DATE_TRUNC('WEEK', dispatch_date) AS DATE) AS week_start,
         COALESCE(is_spot, FALSE) AS is_spot
  FROM danishenterprise.danishenterprise.transportation_load
  WHERE load_status <> 'Cancelled' AND dispatch_date IS NOT NULL
),
invoices AS (
  SELECT load_id, SUM(invoice_total_eur) AS invoice_eur,
         SUM(contract_total_eur) AS contract_eur, SUM(extra_cost_eur) AS extra_cost_eur
  FROM danishenterprise.danishenterprise.freight_cost_freight_invoice
  GROUP BY load_id
),
main_carrier AS (
  SELECT l.load_id, MIN(a.carrier_id) AS main_carrier_id
  FROM loads l
  JOIN danishenterprise.danishenterprise.freight_cost_lane_allocation a
    ON a.lane_id = l.lane_id AND CAST(a.allocation_rank AS INT) = 1
   AND DATE_ADD(l.week_start, 3) BETWEEN CAST(a.effective_date AS DATE) AND CAST(a.expiration_date AS DATE)
  GROUP BY l.load_id
),
rates AS (
  SELECT l.load_id,
         MAX(CASE WHEN t.equipment_type_id = l.equipment_type_id THEN 1 ELSE 0 END) AS rate_same_equipment,
         MAX(CASE WHEN t.equipment_type_id <> l.equipment_type_id THEN 1 ELSE 0 END) AS rate_other_equipment
  FROM loads l
  JOIN main_carrier m ON m.load_id = l.load_id
  JOIN danishenterprise.danishenterprise.freight_cost_tariff t
    ON t.lane_id = l.lane_id AND t.carrier_id = m.main_carrier_id
   AND l.dispatch_date BETWEEN CAST(t.rate_effective_date AS DATE) AND CAST(t.rate_expiration_date AS DATE)
  GROUP BY l.load_id
)
SELECT l.load_id, l.lane_id, l.carrier_id, l.origin_site_id, l.equipment_type_id,
       l.week_start, l.is_spot, m.main_carrier_id,
       CASE WHEN m.main_carrier_id IS NULL THEN 'No allocation'
            WHEN r.rate_same_equipment = 1 THEN 'Rate found'
            WHEN r.rate_other_equipment = 1 THEN 'Rate for other equipment only'
            ELSE 'No rate found' END AS rate_check,
       i.load_id IS NOT NULL AS has_invoice,
       i.invoice_eur, i.contract_eur, i.extra_cost_eur
FROM loads l
LEFT JOIN invoices i ON i.load_id = l.load_id
LEFT JOIN main_carrier m ON m.load_id = l.load_id
LEFT JOIN rates r ON r.load_id = l.load_id;
