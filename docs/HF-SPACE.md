# Aqua Core on a Hugging Face Space

Everything needed is in this repo: `Dockerfile`, `scripts/hf_entrypoint.sh`, `core/serve_space.py`, `core/firestore_store.py`, `scripts/deploy_hf.sh`.

- Redeploy (stages tracked files, scans them for secrets, sets Space secrets from env, uploads): `bash scripts/deploy_hf.sh` (`--dry-run` to scan only). Needs HF_TOKEN, the API keys and FIREBASE_SERVICE_ACCOUNT_JSON in the environment, and the admin code in ADMIN_CODE_FILE (default /workspace/aqua-reports/hf-space/ADMIN_CODE.secret).
- Secrets live only in Space Secrets: AQUA_ADMIN_CODE, FIREBASE_SERVICE_ACCOUNT_JSON, GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, TAVILY_API_KEY, FINNHUB_API_KEY, ALPHAVANTAGE_API_KEY, ODDS_API_KEY.
- Runs are saved in Firestore (project aqua-core-mem-7x4k, collection aqua_runs) and reloaded on every start. The evidence vault and device sessions are still local (lost when the Space restarts).
- Chat history in the browser (localStorage) is not part of this store.

## Status (Dec 15, 2026)
Hugging Face answered `402 Payment Required` when creating the Docker Space: "hosting Gradio and Docker Spaces on free cpu-basic requires a PRO subscription." Nothing was created or billed. Rehearsed locally instead (real Firestore, real Gemini call, real browser, restart persistence): see /workspace/aqua-reports/hf-space/.
