# Aqua Core — complete project handoff
15 December 2026 · checkpoint 51 · local pilot

This is the complete current **Aqua Core development branch** from this workspace, not an update to independently maintained copies. It includes the application, backend, catalog, tests, fixtures, configuration/dependency specifications, historical documentation and synthetic result records. It does not merge separate agent branches or contain model weights, API credentials, TLS private keys, installed environments, or personal workspace databases. Existing checkpoints are retained through 50; checkpoint 51 is the final research robustness and release handoff.

## 1. Run the desktop app
Extract the ZIP. Open a terminal inside its `aqua` folder (the directory containing index.html). Use Python 3.12 recommended, with SQLite FTS5.

    python core/serve.py

On Windows use `py -3 core/serve.py`. Open http://127.0.0.1:3741/ on that same computer. Unlock with the temporary code in the host terminal. Use the launcher rather than opening index.html directly; legacy static mode has a different credential and retention model.

Try these messages with Search off:
- calculate: (3+2)*4
- Which tools are available?
- release-check: run
- merger-analysis: help

For a supported finance command, attach the matching synthetic JSON from tests/fixtures; for documents, try a small text PDF and open the cited original page. Desktop Headquarters shows the planned network and actual recorded execution activity separately. Catalog entries are not automatically installed or active agents.

## 2. Operational architecture
- Surge / Deep / Aqua: fast / more involved / complex routing preferences. The local deterministic tools do not require an LLM. General language and broader generative coding require a configured local model or a permitted provider.
- Aqua Core: a bounded coordinator, local knowledge, specialist operation registry, dependent steps, verification, cooperative stop, recovery, and real activity records. 208 callable operation contracts, across the original 12 departments. Not 208 independent trained models.
- 635 catalog entries (352 research catalog entries and 283 profiles); candidates are not deployed workers.
- Engineering: bounded static Python analysis, supported repair candidates, contract/example checks, regression and caller analysis. No arbitrary untrusted-code execution.
- Documents: text extraction, bounded lexical evidence retrieval, exact source spans, physical-page links, structured numeric claim review, CSV checks and coverage diagnostics. No general OCR or claim entailment guarantee.
- Research: opt-in Crossref title/DOI metadata discovery; opt-in Brave public search snippets with lexical ranking. Neither verifies full article findings or general factual truth.
- Finance: statements, valuation, forecasts, M&A, bonds, Black-Scholes, seeded Monte Carlo, VaR/ES, correlated portfolio simulation, frontier, GBM and portfolio validation/strategy backtesting. Historical fixture results are synthetic, not investment performance.
- Persistence: local desktop runs and separate optional encrypted HTTPS sync for authorized paired clients. Shared runs are not full chat/attachment synchronization. See physical checklist.

## 3. Optional providers (not needed for local tools)
No external inference is enabled by default. See README.md and INTELLIGENCE-CHECKPOINT-42.md. Gemini and Groq adapter protocol tests use controlled fixtures. The real credentials were not configured at final handoff, so neither provider has a live pass. Use a securely supplied host environment variable AQUA_GEMINI_KEY or AQUA_GROQ_KEY and independently verify an exact enabled model ID/account charges. A probe is explicit and can incur charges:

    python core/provider_probe.py --provider gemini --model YOUR_MODEL_ID --allow-network
    python core/provider_probe.py --provider groq --model YOUR_MODEL_ID --allow-network

Replace the placeholder. Without --allow-network the probe refuses outbound inference. Do not paste credentials into Chat, source, shell arguments or screenshots. Model configuration for the launcher uses --provider (see README). OpenRouter activation remains the other developer's responsibility. Optional local GGUF inference needs separately installed software and weights; no language model is bundled. No reliable general coding or frontier-model performance claim.

## 4. iPad / iPhone
The private HTTPS launcher and encrypted sync have automated loopback tests, not physical device certification. Install requirements-sync.txt if enabling encrypted sync. Follow PHYSICAL-DEVICE-CHECKLIST.md for the trusted TLS certificate, private network bind, preflight, pairing, sync and revoke. Do not bypass certificate warnings, publish the backend, or port-forward it. Physical Safari remains a release gate. The paired-device route is local-only and Headquarters remains desktop-focused.

## 5. Reproduce and validate
From inside aqua (macOS/Linux):

    PYTHONPATH=core:tests python tests/operation_suite.py
    node tests/connection_test.js

Windows PowerShell:

    $env:PYTHONPATH="core;tests"
    py -3 tests/operation_suite.py
    node tests/connection_test.js

Encrypted store tests require cryptography (requirements-sync.txt); HTTPS fixture setup requires OpenSSL. Node is only needed for JavaScript test checks. Browser acceptance additionally requires Playwright and Chromium, not bundled. Historical browser logs describe older test runs; physical iOS and current browser visual acceptance remain unverified. See results/final/ for the final regression record. The suite observes successful dispatch of every registered operation with controlled model/research fixtures; this is not equivalent to general intelligence or production security validation.

Verify SHA256SUMS.txt from the aqua folder with `sha256sum -c SHA256SUMS.txt` on a host with GNU Coreutils. The manifest covers all packaged files except itself. The ZIP does not contain generated Python caches or historical scratch copies.

## 6. Remaining release gates
- Live Gemini/Groq one-shot tests with approved credentials, then realistic held-out quality evaluations.
- Physical iPad Safari: pair, test document pages, reconnect, verify saved runs, rotate, revoke.
- Broader semantic document QA and live public-web validation. General web discovery does not automatically fetch or verify articles.
- Stronger coding model and tests on real, permitted projects; current static analysis is intentionally limited.
- Production authentication, storage isolation, retention, hosting and broader security review. This is not a public deployment.
- Separate team's iPhone, OpenRouter, autonomous workforce and model-training work is outside this branch and must be integrated and tested separately if desired.
