# CAD reads Unity Catalog metric views
Status: proposed · Date: 2026-12-28 · Decided by: TO_SET

**Why:** The app runs on Databricks and the tables are already in one schema.

**Decision:** Three CAD metric views hold allocation, tenders and cost. The load
metric view that was already there supplies load details. The app reads these
four and no source table.

**Exception:** Carrier names come from the small table `cad_carrier_name`. They are
for display only. When a carrier master table arrives, change the binding.

**What follows:** If CAD later reads another model, add a binding and check that
totals match before switching.
