# Aqua Core

Aqua is Morgan's private AI assistant: a local, single-user web app with **Aqua Core**, a boss AI that plans, delegates, judges and reviews work across departments of agents. It runs as a small Python server (standard library only, plus cryptography) with a plain JavaScript UI. 208 built-in operations (math, finance, document review, code analysis and more) work with no AI model; general answers use Gemini, Groq or OpenRouter when their keys are set.

- **AQUA_HANDOFF.md**: the full project handoff (vision, what's built, work order, preferences, Firebase). Aqua reads it at startup (core/handoff.py).
- **handoff/**: a ChatGPT-ready memory pack (custom GPT instructions, knowledge file, About-me text).
- **docs/**: the original checkpoint-51 project README, reports and the open-source research catalog.
- **firebase/**: Firestore config (deny-all client rules). No credentials.

## Quick start (new machine)

Works on an Oracle Cloud Always Free ARM VM (Ubuntu 22.04/24.04), or a desktop on Linux, macOS or Windows.

**Prerequisites:** Python 3.12 or newer (tested on 3.12 and 3.13) and git.
- Ubuntu/Oracle VM: `sudo apt update && sudo apt install -y python3 python3-venv git`
- macOS: `brew install python git`
- Windows: install Python from python.org (tick "Add to PATH") and Git for Windows, or use WSL (Ubuntu) and follow the Linux steps.

```bash
git clone https://github.com/morgandev-e/aqua-ai.git
cd aqua-ai
bash scripts/setup.sh          # one command: makes .venv, installs deps, runs the tests
bash scripts/run.sh            # starts Aqua on http://127.0.0.1:3741
```

Manual steps (same thing, any OS):

```bash
python3 -m venv .venv
source .venv/bin/activate             # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-sync.txt  # only dependency: cryptography
export AQUA_GEMINI_KEY="$GEMINI_API_KEY"   # PowerShell: $env:AQUA_GEMINI_KEY = $env:GEMINI_API_KEY
python core/serve.py --provider gemini,gemini-3.5-flash-lite,text+reasoning+code
```

**Unlock code:** each start prints a fresh random code in the terminal (or in the log file if you redirect output): "Open http://127.0.0.1:3741/ and unlock with this temporary code: ...". Open the page, send a message, and paste the code when asked. It changes on every restart. Never share or commit it.

**Saved runs** live in `~/.aqua-core/runs.db` on that machine (never in the repo). Normal chat keeps up to 100 saved runs; delete old ones in Control Center → Execution, or turn chat history off in Settings for temporary, memory-only chats.

**Tests:**

```bash
PYTHONPATH=core:tests .venv/bin/python tests/operation_suite.py     # main suite (~600 tests, ~35 s)
PYTHONPATH=core:tests .venv/bin/python -m unittest handoff_test     # handoff loader
```

On Python 3.13 one known test fails (device_test.test_tls_and_allowlist: a TLS reporting quirk, not a functional break). Browser tests (tests/*browser*.py) also need `bash scripts/setup.sh --with-browser`.

## Environment variables (names only; values come from your vault)

| Name | Needed for | Aqua reads it as |
|---|---|---|
| GEMINI_API_KEY | Recommended. Gemini answers (gemini-3.5-flash-lite) | AQUA_GEMINI_KEY |
| GROQ_API_KEY | Optional. Groq answers (qwen/qwen3.8-27b) | AQUA_GROQ_KEY |
| OPENROUTER_API_KEY | Optional. OpenRouter (free models are unreliable; set AQUA_OPENROUTER_MODEL to use) | AQUA_OPENROUTER_KEY |
| TAVILY_API_KEY | Optional. Web search, primary (planned) | TAVILY_API_KEY |
| BRAVE_API_KEY | Optional. Brave web search (public-web op; needs the --web flag, which run.sh adds) | AQUA_BRAVE_KEY |
| FINNHUB_API_KEY | Optional. Market data, primary (planned) | FINNHUB_API_KEY |
| ALPHAVANTAGE_API_KEY | Optional. Market data, backup (planned) | ALPHAVANTAGE_API_KEY |
| ODDS_API_KEY | Optional. Sports odds, display only (planned) | ODDS_API_KEY |
| FIREBASE_SERVICE_ACCOUNT_JSON | Optional. Firestore memory, server-only (planned) | FIREBASE_SERVICE_ACCOUNT_JSON |

The server reads model keys only as `AQUA_<PROVIDER>_KEY`. `scripts/run.sh` maps the standard names onto those inside its own process and adds a `--provider` flag for each key it finds. Set them in your shell profile or in a local `.env` file, which `.gitignore` keeps out of git. Never paste keys into chat, code or docs.

## Security

- Aqua binds to **127.0.0.1 only**. Keep it that way, and never expose it to the internet without auth.
- For remote use (for example the Oracle VM), use an SSH tunnel: `ssh -L 3741:127.0.0.1:3741 ubuntu@<vm-ip>`, then open http://127.0.0.1:3741 on your own computer. Or put both machines on a private Tailscale network and tunnel the same way. Keep the VM firewall closed on 3741.
- Access is Morgan plus maybe one friend (the unlock code; a revocable second code is planned). No sign-up system.
- Firestore client rules deny everything; only the server touches it, with a dedicated least-privilege service account.
- Paid model calls, publishing and deleting data need Morgan's OK.

## Oracle Cloud Always Free (ARM)

Create an Ampere A1 VM (Ubuntu; the free tier allows up to 4 OCPU / 24 GB), SSH in, then follow Quick start. To keep it running after you log out: `nohup bash scripts/run.sh > ~/aqua.log 2>&1 &` then `chmod 600 ~/aqua.log` (the unlock code is in that log). Reach it through the SSH tunnel above; nothing is publicly exposed.
