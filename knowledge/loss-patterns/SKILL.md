---
name: loss-patterns
description: >-
  Known patterns behind allocation losses, such as rates not set up for the equipment used or volume above the contract, with the checks that tell them apart. Use when explaining a loss.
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
  related-skills: [loss-investigation, rejection-root-causes]
---

# Loss patterns

## Rate not set up for the equipment used
- **Looks like:** the lane has a contract carrier, yet loads go to spot.
- **How it happens:** the rate for that truck type is missing or wrong in the
  transport system, so the load cannot be priced at contract.
- **Check:** compare equipment used with the main carrier's valid rates.
- **Who confirms:** the transport system key user.

## Volume above the contract
- **Looks like:** the main carrier's share falls, but its number of loads does not.
- **How it happens:** the lane moved more than agreed, and a backup carrier at a
  higher price took the rest.
- **Check:** compare absolute loads with earlier weeks before calling it a loss.
- **Who confirms:** the transport planner. Keep this apart from the rate pattern.

## Past cases
A similar case is a hint, not proof. Count separate incidents, not weekly
repeats, and say when there are none.
