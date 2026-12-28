-- One row per load and carrier, for contract tenders only.
-- A load offered twice to the same carrier counts once; the best answer wins.
CREATE OR REPLACE VIEW danishenterprise.danishenterprise.cad_tender_offer AS
SELECT t.load_id, t.carrier_id, l.lane_id,
       CAST(DATE_TRUNC('WEEK', l.dispatch_date) AS DATE) AS week_start,
       CASE WHEN MAX(CASE WHEN t.tender_status = 'Accepted' THEN 1 ELSE 0 END) = 1 THEN 'Accepted'
            WHEN MAX(CASE WHEN t.tender_status = 'Rejected' THEN 1 ELSE 0 END) = 1 THEN 'Rejected'
            WHEN MAX(CASE WHEN t.tender_status = 'Expired' THEN 1 ELSE 0 END) = 1 THEN 'Expired'
            ELSE 'Open' END AS offer_result,
       MAX(CASE WHEN t.tender_status = 'Rejected' THEN t.reject_reason_code END) AS reject_reason_code
FROM danishenterprise.danishenterprise.transportation_tender t
JOIN danishenterprise.danishenterprise.transportation_load l ON l.load_id = t.load_id
WHERE t.tender_type = 'Contract' AND l.load_status <> 'Cancelled' AND l.dispatch_date IS NOT NULL
GROUP BY t.load_id, t.carrier_id, l.lane_id, CAST(DATE_TRUNC('WEEK', l.dispatch_date) AS DATE);
