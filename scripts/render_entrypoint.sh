#!/usr/bin/env bash
# Render start command. Maps Render env vars (<NAME>_API_KEY) to Aqua's AQUA_<NAME>_KEY names inside
# this process only, then starts the public API on 0.0.0.0:$PORT with --retry and --fallback (free models only).
# Prints variable NAMES only, never values.
set -euo pipefail
cd "$(dirname "$0")/.."
for n in GEMINI GROQ OPENROUTER TAVILY FINNHUB ALPHAVANTAGE ODDS BRAVE; do
  src="${n}_API_KEY"; dst="AQUA_${n}_KEY"
  if [ -z "${!dst:-}" ] && [ -n "${!src:-}" ]; then export "$dst=${!src}"; fi
done
ARGS=(--retry --fallback)
if [ -n "${AQUA_BRAVE_KEY:-}" ]; then ARGS+=(--web); fi
if [ -n "${AQUA_GEMINI_KEY:-}" ]; then ARGS+=(--provider "gemini,${AQUA_GEMINI_MODEL:-gemini-3.5-flash-lite},text+reasoning+code"); fi
if [ -n "${AQUA_GROQ_KEY:-}" ]; then
  ARGS+=(--provider "groq,${AQUA_GROQ_MODEL:-openai/gpt-oss-120b},text+reasoning+code")
  ARGS+=(--provider "groq,${AQUA_GROQ_MODEL_2:-qwen/qwen3.8-27b},text+reasoning+code")
fi
if [ -n "${AQUA_OPENROUTER_KEY:-}" ]; then ARGS+=(--provider "openrouter,${AQUA_OPENROUTER_MODEL:-nvidia/nemotron-3.5-super-vl:free},text+reasoning+code"); fi
present=""
for v in AQUA_ADMIN_CODE FIREBASE_SERVICE_ACCOUNT_JSON AQUA_GEMINI_KEY AQUA_GROQ_KEY AQUA_OPENROUTER_KEY AQUA_TAVILY_KEY AQUA_FINNHUB_KEY AQUA_ALPHAVANTAGE_KEY AQUA_ODDS_KEY; do
  if [ -n "${!v:-}" ]; then present="$present $v"; fi
done
echo "Secrets present:$present"
PY="$(command -v python || command -v python3)"
exec "$PY" core/serve_public.py --bind "${AQUA_BIND:-0.0.0.0}" --port "${PORT:-10000}" "${ARGS[@]}"
