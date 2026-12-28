---
name: close-loss
description: >-
  Close a recurring allocation loss once the measure has recovered, and record the value. Do not use to dismiss a loss that is still open.
license: internal
metadata:
  skill-family: action
  scope: use-case
  version: 0.1.0
  status: draft
  domain: transportation
  regions: [eu-domestic]
  owner: TO_SET-cad-process-owner
  maintainer: TO_SET-ai-engineer
  related-skills: [weekly-allocation-review, escalate-to-purchasing, rejection-root-causes]
---

# Close loss

## Before acting
- `weekly-allocation-review` marks the loss as recovered under `rules.yaml`.
- No message or escalation for this loss is still waiting for approval.

## Prepare
1. Show the measure before, during and after.
2. State what changed: carrier action, allocation change or unknown.
3. Fill the value fields. Leave a field empty when the figure is not confirmed.

## Act
Close only after approval. If the loss returns, open a new case linked to this
one, so a repeat is visible.

## Exceptions
A loss that ends because the contract ended is closed as "no longer applies",
with no value recorded.
