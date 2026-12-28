# Changing a skill
1. Search `catalogue.json`. Extend a skill before writing a new one.
2. Create a short-lived branch.
3. Add or change an eval case first, then the skill.
4. Raise the version.
5. Run the checks in the README and open a pull request.

| Change | Version | Approved by | Review board |
|---|---|---|---|
| Wording, typo | 1.0.**1** | A peer | No |
| Steps or business rule | 1.**1**.0 | Process expert | No |
| Limits, tools, approver | 1.**1**.0 | Process expert and platform owner | Informed |
| Higher autonomy | **2**.0.0 | Process expert | Must approve |
| New read-only skill | 0.1.0 | Process expert | 5-day fast track |
| New skill that acts | 0.1.0 | Process expert and platform owner | Full board |

An author never approves their own Action Skill.
