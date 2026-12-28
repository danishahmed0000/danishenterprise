CREATE OR REPLACE VIEW danishenterprise.danishenterprise.cad_tender_metrics
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
source: danishenterprise.danishenterprise.cad_tender_offer
comment: "Contract tenders and answers. A load offered twice to one carrier counts once."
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
  - name: reject_reason_code
    expr: "reject_reason_code"
    comment: "Reason given with a rejection"
  - name: offer_result
    expr: "offer_result"
    comment: "Accepted, Rejected, Expired or Open"
measures:
  - name: offered_loads
    expr: "COUNT(1)"
    comment: "Loads offered to the carrier at contract"
  - name: accepted_loads
    expr: "COUNT(1) FILTER (WHERE offer_result = 'Accepted')"
    comment: "Offers the carrier accepted"
  - name: rejected_loads
    expr: "COUNT(1) FILTER (WHERE offer_result = 'Rejected')"
    comment: "Offers the carrier rejected"
  - name: expired_loads
    expr: "COUNT(1) FILTER (WHERE offer_result = 'Expired')"
    comment: "Offers with no answer in time"
  - name: acceptance_pct
    expr: "100.0 * COUNT(1) FILTER (WHERE offer_result = 'Accepted') / NULLIF(COUNT(1), 0)"
    comment: "Accepted as a percentage of offered"
$$;
