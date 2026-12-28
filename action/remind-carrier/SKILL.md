---
name: remind-carrier
description: >-
  Send one follow-up when a carrier has not answered an approved allocation message. Do not use for a first contact or a new loss.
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
  related-skills: [contact-carrier, escalate-to-purchasing, carrier-contact-rules]
---

# Remind carrier

## Before acting
- A `contact-carrier` message was sent for this loss.
- No reply has arrived, including in the shared mailbox.
- The waiting time in the policy has passed.
- The loss is still open.

## Prepare
Use the reminder template in the same language and thread as the first message.
Repeat the question. Add no new facts or deadlines.

## Act
Send only after approval. One reminder per loss. If there is still no reply,
propose `escalate-to-purchasing` and note "no reply" as the finding.
