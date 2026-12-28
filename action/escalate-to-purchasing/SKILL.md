---
name: escalate-to-purchasing
description: >-
  Send Purchasing an evidence pack proposing an allocation review for a recurring loss. Do not use before the carrier was contacted, or to change an allocation.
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
  related-skills: [contact-carrier, remind-carrier, close-loss, carrier-allocation-terms]
---

# Escalate to Purchasing

## Before acting
- The carrier was contacted, and either replied or did not answer a reminder.
- The loss is still open in the latest closed week.
- No escalation is open for this loss.

## Prepare
Fill `messages/evidence-pack.md`:
1. The loss: carrier, lane, weeks, loads allocated and accepted.
2. The cause: the carrier's words and our cause group, kept apart.
3. What was tried, with dates.
4. The question for Purchasing. Propose a review, not a new allocation.

## Act
Send only after approval, then set the case to "with Purchasing".
Purchasing decides and changes the allocation in its own process.
