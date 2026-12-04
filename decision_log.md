# Decision log

## Google Cloud setup (`infra/setup_gcp.sh`, `infra/make_datasets.py`)

**Project:** `bd-food-price-monitor`, a new Google Cloud project with no billing account, so it uses the
BigQuery sandbox and cannot be charged. `gcloud` shows billing as disabled.

**What the sandbox allows, tested on 4 December 2026 in `asia-south1` (Mumbai):**

| Test | Result |
|---|---|
| Create a dataset in `asia-south1` and in `US` | works in both |
| `CREATE OR REPLACE TABLE ... AS SELECT` and `CREATE OR REPLACE VIEW` | works |
| Load job from a file or rows | works |
| `INSERT` and `MERGE` | blocked: "DML queries are not allowed in the free tier" |
| Table lifetime | 60 days (datasets default to 5,184,000,000 ms) |

**What I decided because of that:**
- Datasets are in `asia-south1`, the closest region, since the sandbox allows it.
- Every monthly run rebuilds all tables from the source file with load jobs and `CREATE OR REPLACE`, so a
  table expiring after 60 days does not matter and no DML is needed. dbt models use the `table` and `view`
  materialisations only, never `incremental` or snapshots.
- The history of past forecasts cannot live in a table that expires, so it is kept as a CSV in the repo
  (`forecasts/history.csv`) and loaded each run.
- If a limit ever blocks the work, the fallback is to link billing with a budget alert of $1; the usage would
  stay inside the free tier (10 GB storage, 1 TB of queries a month). Not needed so far.

**Datasets:** `raw` (the source file as loaded), `staging`, `marts`, `forecasts`.

**Accounts, with the least access that works:**
- `pipeline`: BigQuery Data Editor and Job User on the project. It has **no key**. The GitHub Actions run
  signs in through Workload Identity Federation: a pool `github` with an OIDC provider `github-actions`
  (issuer `https://token.actions.githubusercontent.com`) that accepts only tokens where
  `assertion.repository == 'jahidstm/bd-food-price-monitor'`, and only that repository may act as the account.
- `dashboard`: Job User on the project, and read access only on `marts` and `forecasts`. Its key is made in
  Phase 6, written outside the repo, pasted into Streamlit's secrets and deleted locally.

**Not secrets:** the project ID, the project number and the provider name appear in the workflow files. They
identify the project but give no access without a token from this repository.
