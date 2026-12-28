---
name: loss-investigation
description: >-
  Find the possible reasons for one recurring allocation loss: tender answers, loads not offered, spot use, rate and equipment set-up, and volume. Do not use for the weekly list or to contact anyone.
license: internal
metadata:
  skill-family: workflow
  scope: use-case
  version: 0.1.0
  status: draft
  domain: transportation
  regions: [eu-domestic]
  owner: TO_SET-cad-process-owner
  maintainer: TO_SET-analytics-engineer
  related-skills: [weekly-allocation-review, cad-carrier-adherence, rejection-root-causes, loss-patterns]
  key-choices:
    - name: case
      description: One lane and carrier from the weekly list.
      default: first case on the list
---

# Loss investigation

## Trigger and user
A case is on the weekly list. The process owner or a transport planner uses it.

## Steps
1. State the gap: expected, contract and spot loads for each week.
2. Run every check in `checks.yaml`. Code runs them and numbers the evidence.
3. Compare the result with `loss-patterns` and `rejection-root-causes`.
4. List possible causes. Each one names the evidence it rests on.
5. Say what the data cannot show, and who could confirm it.
6. Propose the next step from the skills in the use case.

## Decision rules
- Use only numbers that appear in the evidence, and name it, for example [E2].
- Write "possible cause". Only a person marks a cause as confirmed.
- Say so when a check has no data. No data is not "no problem".
- Our own process can be the reason. Do not assume it is the carrier.
- Do not name another carrier in anything written for a carrier.

## Output
Follow `report-template.md`.
