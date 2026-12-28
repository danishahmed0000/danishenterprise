# GitHub set-up
CODEOWNERS alone is not enough: approval from any one listed owner satisfies it.
Use it for ownership, and a ruleset where two teams must both approve.

1. Create the teams named in `.github/CODEOWNERS` and give them write access.
2. Ruleset on `main`: pull request required, no force push, no deletion,
   code owner review on, threads resolved, and the `check` job must pass.
   Require approval from someone other than the last person who pushed.
3. In the same ruleset, add "Require review from specific teams":

| File pattern | Teams that must each approve |
|---|---|
| `action/**/policy.yaml` | CAD process owners, and platform owners |
| `environments/production.yaml` | Platform owners |
| `schemas/**`, `.github/**` | Platform owners |

4. Ruleset on tags `*/v*`: only platform owners may create them.
5. Environment `production`: platform owners as required reviewers.

Path rules cannot see that a wording change is small, so `SKILL.md` edits also
go to the process expert. The pull request form covers the review step.
