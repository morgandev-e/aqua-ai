#!/usr/bin/env bash
# Redeploy Aqua Core to the private Hugging Face Space morganaiwork/aqua-core (free cpu-basic).
# Needs HF_TOKEN (and the API keys / FIREBASE_SERVICE_ACCOUNT_JSON to refresh the Space secrets) in the environment,
# and python with huggingface_hub installed. Usage: bash scripts/deploy_hf.sh [--dry-run]
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${AQUA_HF_PY:-python3}"
exec "$PY" scripts/deploy_hf.py "$@"
