# Install the views and deploy the app
Workspace: `https://dbc-649921fc-77b6.cloud.databricks.com` ·
Schema: `danishenterprise.danishenterprise`

You need `CREATE TABLE` on the schema, the right to grant access, and a SQL warehouse.

## Way A: in the Databricks website
1. **Get the code.** Workspace → Create → Git folder. Paste the repository URL,
   then switch the branch to `CAD`.
2. **Create the views.** Open each file and run it, in this order:
   `databricks/reference/05` (carrier names), then `databricks/base-views/01`, `02`, `03`, then `databricks/metric-views/11`, `12`, `13`.
3. **Check the numbers.** Run `databricks/inspect/03_check_results.sql`. In queries
   2 and 3, both columns must show the same number.
4. **Create the app.** Compute → Apps → Create app → custom app. Name it
   `cad-weekly-review`. Add a SQL warehouse resource with the key `sql-warehouse`
   and permission "Can use".
5. **Give it access.** Copy the app's service principal ID from its Authorization
   tab into `databricks/grants/31_grant_app.sql`, then run that file.
6. **Deploy.** Deploy → select the folder `apps/cad` inside your Git folder.
7. **Check.** Open the app, then its "Data check" tab.

Menu names can differ slightly by workspace.

## Way B: from a terminal
Needs the Databricks CLI, version 1.0 or later, on your computer.
```
databricks auth login --host https://dbc-649921fc-77b6.cloud.databricks.com --profile cad
databricks bundle validate --profile cad
databricks bundle deploy --profile cad
databricks bundle run install_cad_views --profile cad
```
Now do step 5 above, then:
```
databricks bundle run cad_weekly_review --profile cad
```

## Optional settings, in `apps/cad/app.yaml`
| Setting | Effect |
|---|---|
| `CAD_MODEL` | Turns on the AI buttons. The app service principal needs access to the model |
| `CAD_LEDGER_TABLE` | Records decisions. First run `databricks/ledger/21_…` and the last grant |
| `CAD_APPROVERS` | Emails of the people who may record a decision |

## If something fails
| You see | Do this |
|---|---|
| "The metric views could not be read" | The page lists which view fails. If access is missing, run the commands it prints |
| `METRIC_VIEW` syntax error | The warehouse must support metric view version 1.1 |
| Queries 2 or 3 differ | Stop and compare the tables; a load or invoice may be repeated |
| Decision buttons are grey | Read the reason under them |

## Undo
Delete the app, then drop the views named `cad_…`. No source table is changed.
