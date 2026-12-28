---
name: weekly-allocation-review
description: >-
  Requires the cad-carrier-adherence resource; if it is not connected, do not run this job. Weekly check of actual loads against carrier allocation, listing recurring losses with evidence. Do not use for one-off questions or for changing an allocation.
license: internal
metadata:
  skill-family: workflow
  scope: use-case
  version: 0.2.0
  status: draft
  domain: transportation
  regions: [eu-domestic]
  owner: TO_SET-cad-process-owner
  maintainer: TO_SET-analytics-engineer
  related-skills: [cad-carrier-adherence, loss-investigation, carrier-allocation-terms]
  key-choices:
    - name: region
      description: Region analysed; options from discovery.
      default: eu-domestic
    - name: period
      description: Closed week to check, plus the look-back in rules.yaml.
      default: latest closed week
    - name: carrier-scope
      description: Carriers in scope; options from discovery. Must ask when run by a person.
---

# Weekly allocation review

## Trigger and user
Every week after the latest week closes. The CAD process owner uses the result.

## Intake
- Data health is good and the latest closed week is loaded.
- Key choices are set by schedule or confirmed by the user.

## Steps
1. Check health and freshness: `cad-carrier-adherence`
2. Get allocation and acceptance by carrier and lane: `cad-carrier-adherence`
3. Apply the loss rule from `rules.yaml`. Code applies it, never the model.
4. Match each loss to open cases, so a known loss is not raised twice.
5. Investigate the first lanes on the list: `loss-investigation`
6. For open losses, recheck the measure and mark recovered or still open.

## Decision rules
- Rank by the lane's spot extra cost, then loads lost, then weeks open.
- Work on the top few lanes first; `focus` in `rules.yaml` sets how many.
- A week with too few loads on the lane neither starts nor ends a loss.
- Below the minimum load count or weeks, list the pair as "watch", not as a loss.
- A cause stays "possible" until a person confirms it.
- A loss keeps its case ID every week. If it returns after recovery, it gets a new one.

## Output
One list with three groups: new losses, still open, recovered. Each line shows
carrier, lane, weeks, loads allocated and accepted, and the proposed next action.

## Exceptions
- Allocation changed mid-week: show both versions and ask the process owner.
- Data incident open: report it and flag nothing.
