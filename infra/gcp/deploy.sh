#!/bin/bash
set -e

PROJECT_ID=${GCP_PROJECT_ID:?"Set GCP_PROJECT_ID"}
REGION=${GCP_REGION:-us-central1}
BUCKET=${GCS_BUCKET_NAME:?"Set GCS_BUCKET_NAME"}

echo "🚀 Deploying RAG Knowledge Assistant to GCP"
echo "   Project: $PROJECT_ID | Region: $REGION"

# Enable APIs
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  secretmanager.googleapis.com sqladmin.googleapis.com storage.googleapis.com \
  --project="$PROJECT_ID"

# Create GCS bucket for documents
gsutil mb -p "$PROJECT_ID" -l "$REGION" "gs://$BUCKET" 2>/dev/null || true

# Submit Cloud Build
gcloud builds submit . \
  --config=infra/gcp/cloudbuild.yaml \
  --project="$PROJECT_ID" \
  --substitutions="_REGION=$REGION"

echo "✅ Deploy complete!"
echo "   Backend:  https://rag-backend-xxx-uc.a.run.app"
echo "   Frontend: https://rag-frontend-xxx-uc.a.run.app"
