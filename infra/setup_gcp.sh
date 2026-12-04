#!/usr/bin/env bash
# One-time Google Cloud setup for the project. Safe to run again: every step checks first.
# Needs: gcloud signed in, project bd-food-price-monitor without billing (BigQuery sandbox).
# On Windows, give GCLOUD the short path (cygpath -d) because "Cloud SDK" has a space that breaks gcloud.cmd.
set -euo pipefail
GCLOUD="${GCLOUD:-gcloud}"
G() { "$GCLOUD" "$@"; }  # a function, so a path with spaces works
P=bd-food-price-monitor
REPO=jahidstm/bd-food-price-monitor
LOC=asia-south1

G config set project $P >/dev/null
G services enable bigquery.googleapis.com iam.googleapis.com iamcredentials.googleapis.com \
  sts.googleapis.com cloudresourcemanager.googleapis.com serviceusage.googleapis.com

# datasets (the sandbox expires tables after 60 days, so every run rebuilds them)
python infra/make_datasets.py $P $LOC

# service account for the monthly pipeline: no key, GitHub signs in with Workload Identity Federation
G iam service-accounts describe pipeline@$P.iam.gserviceaccount.com >/dev/null 2>&1 || \
  G iam service-accounts create pipeline --display-name "Monthly pipeline (GitHub Actions)"
for role in roles/bigquery.dataEditor roles/bigquery.jobUser; do
  G projects add-iam-policy-binding $P --member "serviceAccount:pipeline@$P.iam.gserviceaccount.com" \
    --role $role --condition=None >/dev/null
done

G iam workload-identity-pools describe github --location=global >/dev/null 2>&1 || \
  G iam workload-identity-pools create github --location=global --display-name "GitHub"
G iam workload-identity-pools providers describe github-actions --location=global \
  --workload-identity-pool=github >/dev/null 2>&1 || \
  G iam workload-identity-pools providers create-oidc github-actions --location=global \
    --workload-identity-pool=github --issuer-uri="https://token.actions.githubusercontent.com" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
    --attribute-condition="assertion.repository == '$REPO'"

NUM=$(G projects describe $P --format="value(projectNumber)")
G iam service-accounts add-iam-policy-binding pipeline@$P.iam.gserviceaccount.com \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/projects/$NUM/locations/global/workloadIdentityPools/github/attribute.repository/$REPO" \
  >/dev/null

# service account for the dashboard: read-only on marts and forecasts, its key is made in Phase 6
G iam service-accounts describe dashboard@$P.iam.gserviceaccount.com >/dev/null 2>&1 || \
  G iam service-accounts create dashboard --display-name "Dashboard (read only)"
G projects add-iam-policy-binding $P --member "serviceAccount:dashboard@$P.iam.gserviceaccount.com" \
  --role roles/bigquery.jobUser --condition=None >/dev/null
python infra/make_datasets.py $P $LOC --reader dashboard@$P.iam.gserviceaccount.com

echo "workload identity provider: projects/$NUM/locations/global/workloadIdentityPools/github/providers/github-actions"
