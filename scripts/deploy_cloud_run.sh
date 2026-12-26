#!/usr/bin/env bash
# Deploy the SkinMe v2 demo to Cloud Run (SKINME_ENV=local profile).
#
#   PROJECT=my-project ./scripts/deploy_cloud_run.sh
#
# Needs: gcloud logged in, billing on PROJECT, src/api-service/.env with GEMINI_API_KEY,
# and src/api-service/data/{products.db,chroma/} built. Safe to re-run.
set -euo pipefail

PROJECT="${PROJECT:?set PROJECT}"
REGION="${REGION:-us-central1}"
REPO="${REPO:-skinme}"
BUCKET="${BUCKET:-${PROJECT}-skinme-userdata}"
SA_NAME="skinme-api"
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
SECRET="gemini-api-key"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API_DIR="$ROOT/src/api-service"
WEB_DIR="$ROOT/src/frontend"
TAG="$(date +%Y%m%d-%H%M%S)"
REG="${REGION}-docker.pkg.dev/${PROJECT}/${REPO}"

test -f "$API_DIR/data/products.db" || { echo "missing data/products.db"; exit 1; }
test -d "$API_DIR/data/chroma" || { echo "missing data/chroma"; exit 1; }
grep -q '^GEMINI_API_KEY=.' "$API_DIR/.env" || { echo "GEMINI_API_KEY missing in .env"; exit 1; }

gcloud config set project "$PROJECT" >/dev/null

echo "== APIs"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com \
  secretmanager.googleapis.com storage.googleapis.com iam.googleapis.com

echo "== Artifact Registry"
gcloud artifacts repositories describe "$REPO" --location "$REGION" >/dev/null 2>&1 ||
  gcloud artifacts repositories create "$REPO" --repository-format docker --location "$REGION"

echo "== user-data bucket (private)"
gcloud storage buckets describe "gs://$BUCKET" >/dev/null 2>&1 ||
  gcloud storage buckets create "gs://$BUCKET" --location "$REGION" --uniform-bucket-level-access \
    --public-access-prevention

echo "== Gemini key -> Secret Manager (value read from .env, never printed)"
KEY_VALUE="$(grep '^GEMINI_API_KEY=' "$API_DIR/.env" | head -1 | cut -d= -f2- | tr -d '"'"'"' \r')"
if gcloud secrets describe "$SECRET" >/dev/null 2>&1; then
  printf '%s' "$KEY_VALUE" | gcloud secrets versions add "$SECRET" --data-file=- >/dev/null
else
  printf '%s' "$KEY_VALUE" | gcloud secrets create "$SECRET" --replication-policy automatic --data-file=- >/dev/null
fi
unset KEY_VALUE

echo "== service account with only what it needs"
gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 ||
  gcloud iam service-accounts create "$SA_NAME" --display-name "SkinMe API"
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member "serviceAccount:$SA" \
  --role roles/storage.objectUser >/dev/null
gcloud secrets add-iam-policy-binding "$SECRET" --member "serviceAccount:$SA" \
  --role roles/secretmanager.secretAccessor >/dev/null

echo "== build API image"
gcloud builds submit "$API_DIR" --tag "$REG/api:$TAG" --ignore-file "$API_DIR/.gcloudignore"

echo "== deploy API"
gcloud run deploy skinme-api --image "$REG/api:$TAG" --region "$REGION" \
  --service-account "$SA" --allow-unauthenticated \
  --set-env-vars "SKINME_ENV=local,USER_DATA_URI=gs://$BUCKET/users,GCP_PROJECT=$PROJECT" \
  --set-secrets "GEMINI_API_KEY=$SECRET:latest" \
  --memory 1Gi --cpu 1 --min-instances 0 --max-instances 1 --concurrency 20 --timeout 120
API_URL="$(gcloud run services describe skinme-api --region "$REGION" --format 'value(status.url)')"
echo "API: $API_URL"

echo "== build + deploy frontend (API URL baked in at build time)"
gcloud builds submit "$WEB_DIR" --config /dev/stdin <<EOF
steps:
- name: gcr.io/cloud-builders/docker
  args: [build, --build-arg, NEXT_PUBLIC_API_URL=$API_URL, -t, $REG/web:$TAG, .]
images: [$REG/web:$TAG]
EOF
gcloud run deploy skinme-web --image "$REG/web:$TAG" --region "$REGION" --allow-unauthenticated \
  --memory 256Mi --cpu 1 --min-instances 0 --max-instances 2
WEB_URL="$(gcloud run services describe skinme-web --region "$REGION" --format 'value(status.url)')"
# Cloud Run serves each service at two hostnames; allow both as browser origins.
WEB_URL2="https://skinme-web-$(gcloud projects describe "$PROJECT" --format 'value(projectNumber)').$REGION.run.app"

echo "== restrict API CORS to the web app"
gcloud run services update skinme-api --region "$REGION" \
  --update-env-vars "^@^CORS_ORIGINS=$WEB_URL,$WEB_URL2,http://localhost:3001" >/dev/null

echo
echo "web: $WEB_URL"
echo "api: $API_URL"
