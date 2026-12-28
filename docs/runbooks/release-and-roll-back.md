# Release and roll back
## Release
1. Fill every `TO_SET` value in the skill.
2. Run the evals on staging and save `evals/last-run.json`:
   `{"version": "1.0.0", "cases": [{"id": "con-01", "passed": true}]}`
3. Set the version in `environments/staging.yaml` and check it there.
4. Tag `contact-carrier/v1.0.0`. The release job checks and packages it.
5. Set the version in `environments/production.yaml` by pull request.

## Roll back
Set the earlier version in `environments/production.yaml` and merge.
In a hurry, stop the skill first.

## Not built yet
A runner that executes the evals on Databricks, and upload to each platform.
Both depend on the week 2 technical test.
