# Measures

| Business name | Logical name | Worked out as |
|---|---|---|
| Expected loads | `expected_loads` | Allocation share × the lane's loads that week |
| Contract loads | `contract_loads` | Loads taken, without spot |
| Allocation gap | `gap_loads` | Expected minus contract loads, not below zero |
| Offered loads | `offered_loads` | Contract loads offered to the carrier, each once |
| Rejected loads | `rejected_loads` | Offers the carrier rejected |
| Extra cost | `extra_cost_eur` | Invoice above contract, all reasons |
| Spot extra cost | `spot_extra_cost_eur` | The part of extra cost from spot loads |

**Never add together**
- Allocation gap and rejected loads. They count the same loads twice.
- Extra cost and spot extra cost. The second is inside the first.
- A lane's spot extra cost across several cases on that lane.
