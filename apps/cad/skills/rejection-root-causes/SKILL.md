---
name: rejection-root-causes
description: >-
  Cause groups for rejected loads, with example wording and the usual next step. Use to sort a carrier reply or suggest a likely cause.
license: internal
metadata:
  skill-family: knowledge
  scope: use-case
  version: 0.1.0
  status: draft
  domain: transportation
  regions: [eu-domestic]
  owner: TO_SET-cad-process-owner
  maintainer: TO_SET-analytics-engineer
  related-skills: [weekly-allocation-review, contact-carrier]
---

# Rejection root causes

| Group | Typical wording | Usual next step |
|---|---|---|
| Capacity | "No truck or driver that day" | Ask if it is temporary |
| Lead time | "Tender came too late" | Check our tender timing |
| Loading or delivery slot | "Slot did not work" | Check with the DC |
| Volume change | "More loads than planned" | Compare with the allocation |
| Commercial | "Lane no longer works for us" | Pass to a person |
| Data issue | "We did accept it" | Check the records first |
| No reply | None | Escalate after one reminder |

Several groups point to our own process, so never assume the carrier is at fault.
Codes in the data are mapped in `reason-codes.yaml`. Draft list. The process expert confirms it before release.
