# Action Skill standard

| Part | States | Where |
|---|---|---|
| A1 Trigger and scope | When it applies and when it must not | `SKILL.md` |
| A2 Evidence | Facts needed before acting | `SKILL.md` |
| A3 Tools | Named tools, read or write | `policy.yaml` |
| A4 Autonomy | suggest, ask, act and tell, act | `policy.yaml` |
| A5 Approver | Role, stand-in, time limit | `policy.yaml` |
| A6 Limits | Volume, recipients, value | `policy.yaml` |
| A7 Message and data rules | Wording; data never shared | `messages/`, `policy.yaml` |
| A8 Repeat and undo | Duplicate key and how to reverse | `policy.yaml` |
| A9 Record | What the ledger keeps | `policy.yaml` |
| A10 Evals | Must act, must ask, must refuse | `evals/` |

Text in a skill cannot stop an agent. The gateway, or each MCP tool until the
gateway can, must enforce `policy.yaml`.
