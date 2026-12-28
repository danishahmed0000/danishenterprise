# Traps and defaults
Each line is a plain default. New mistakes are added here with an eval case.

- "Last week" means the latest closed week, Monday to Sunday, by dispatch date.
- An allocation applies to a week if it is valid on that week's Thursday.
- Expected loads can be a fraction. A small lane shows a gap by rounding alone,
  so always show the lane's load count.
- A spot load does not count towards the carrier's allocation, even if the same
  carrier took it.
- A lower share does not always mean fewer loads. Compare absolute loads too.
- A lane with no allocation on file has no result. It is not a loss.
- A load offered twice to one carrier counts once.
- "No rate found" can mean the rate is missing in this table, not in the transport
  system. The sample holds only part of the rates and allocations.

> Draft defaults. The process owner confirms each one before release.
