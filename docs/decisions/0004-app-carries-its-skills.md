# The app carries a copy of its skills
Status: proposed · Date: 2026-12-28 · Decided by: TO_SET

**Why:** Databricks Apps deploys one folder, and that folder must hold what it runs.

**Decision:** `tools/build_app.py` copies the CAD skills to `apps/cad/skills`. The
copy is committed, and the `check` job fails when it differs from the source.

**What follows:** Edit skills in their own folder, then run the tool. Never edit the copy.
