---
name: cad-carrier-adherence
description: >-
  Carrier allocation and acceptance by carrier, lane and week, for EU domestic transport. Use for allocation gap, acceptance, rejection and recurring loss questions. Also covers spot extra cost and rate set-up on those lanes. Do not use for truck ETA, claims or sustainability.
license: internal
metadata:
  skill-family: dataset
  scope: use-case
  version: 0.1.0
  status: draft
  domain: transportation
  regions: [eu-domestic]
  owner: TO_SET-cad-process-owner
  maintainer: TO_SET-analytics-engineer
  related-skills: [weekly-allocation-review, loss-investigation, carrier-allocation-terms]
---

# CAD carrier adherence

## Use for
- Did a carrier take the loads it was allocated?
- Which carrier and lane pairs are below allocation, and for how long?
- Has a known loss recovered?

## Do not use for
- Where a truck is now, or its ETA → track and trace
- Detention, stop-off and other extra costs, or claims → extra-cost review
- Changing an allocation → Purchasing owns that decision

## Before the first query
Read `health.md`, `access.md`, `rls.md`, `discovery.md` and `linguistics.md`
together, then `traps.md`. Read `measures.md` when combining measures.
Reach the data through the file in `bindings/` for the platform you run on.

## Hand-offs
- The full weekly check → `weekly-allocation-review`
- Why one lane has a gap → `loss-investigation`
- What allocation terms mean → `carrier-allocation-terms`
