#!/usr/bin/env bash
# Starts Aqua on 127.0.0.1 (default port 3741). Maps standard key names to Aqua's names inside this
# process only and adds a --provider flag for each key that is set. Never prints key values.
# Usage: bash scripts/run.sh [--port N]
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ]; then set -a; . ./.env; set +a; fi
export AQUA_GEMINI_KEY="${AQUA_GEMINI_KEY:-${GEMINI_API_KEY:-}}"
export AQUA_GROQ_KEY="${AQUA_GROQ_KEY:-${GROQ_API_KEY:-}}"
export AQUA_OPENROUTER_KEY="${AQUA_OPENROUTER_KEY:-${OPENROUTER_API_KEY:-}}"
export AQUA_BRAVE_KEY="${AQUA_BRAVE_KEY:-${BRAVE_API_KEY:-}}"
ARGS=()
if [ -n "$AQUA_BRAVE_KEY" ]; then ARGS+=(--web); fi
if [ -n "$AQUA_GEMINI_KEY" ]; then ARGS+=(--provider "gemini,${AQUA_GEMINI_MODEL:-gemini-3.5-flash-lite},text+reasoning+code"); fi
if [ -n "$AQUA_GROQ_KEY" ]; then ARGS+=(--provider "groq,${AQUA_GROQ_MODEL:-qwen/qwen3.8-27b},text+reasoning+code"); fi
if [ -n "$AQUA_OPENROUTER_KEY" ] && [ -n "${AQUA_OPENROUTER_MODEL:-}" ]; then ARGS+=(--provider "openrouter,$AQUA_OPENROUTER_MODEL,text+reasoning+code"); fi
if [ ${#ARGS[@]} -eq 0 ]; then echo "No model keys set: local tools only."; fi
PYBIN=.venv/bin/python; [ -x "$PYBIN" ] || PYBIN=python3
exec "$PYBIN" core/serve.py ${ARGS[@]+"${ARGS[@]}"} "$@"
