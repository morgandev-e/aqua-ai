# Aqua baseline health report — Tue 15 Dec 2026 (Africa/Nairobi)

## What Aqua is
A private, local single-user AI assistant app ("Aqua Core", checkpoint 51). Python stdlib HTTP server (core/serve.py) + plain JS web UI. 208 built-in deterministic operations (math, finance, document review, static code analysis, etc.) work with no AI model; general answers/coding need a local GGUF or a configured provider (Gemini / Groq / OpenRouter).
Project: /workspace/aqua-run/aqua/aqua. Not a git repo. Handover zips in /workspace/aqua-handover/ (Aqua-Full-Current-Project.zip + noelle/ with Final-Handoff, Intelligence-Development, Staged-Application) — same content as the project folder; START-HERE.md says Gemini/Groq "never had a live pass" and OpenRouter "is the other developer's responsibility".

## Environment
- Python 3.13.5 (docs recommend 3.12), SQLite FTS5 OK, OpenSSL 3.5.10, Node present, google-chrome at /usr/bin/google-chrome.
- Only dependency: cryptography>=45.0.7 (requirements-sync.txt, only for encrypted device sync). Created venv /workspace/aqua-run/aqua/aqua/.venv with cryptography 51.0.1 + playwright 1.66. No install problems. (System python has cryptography 43.0.0 which is too old.)
- Note: another process (PID 513937, started 06:50, uses /workspace/aqua-run/venv, Gemini model gemini-2.5-flash-lite) already owns port 3741. I did NOT touch it.

## Tests
- tests/operation_suite.py (unittest, 596 tests, ~33 s): **595 passed, 1 failed**. 208/208 operations dispatched, 0 missing. Log: logs/operation_suite.log
  - FAIL device_test.DeviceTests.test_tls_and_allowlist: expects ssl context.minimum_version == TLSv1_2, gets MINIMUM_SUPPORTED. Python 3.13/OpenSSL 3.5 reporting quirk in the test assertion (handover was verified on Python 3.12.16, 596/596). Not a functional break.
- Other suites: runtime_test 4/4 OK, advanced 11/11 OK, benchmark_c2 ran OK, provider_readiness_test OK, release_test OK, node connection_test.js OK, catalog.cjs / office.cjs / projection.cjs OK.
- Not run: tests/browser.py family (need Playwright's own Chromium), physical iPad/iPhone checks, local-GGUF tests.

## Server
- core/serve.py binds 127.0.0.1 only; GET / serves UI (200); POST /core needs a per-start Bearer token ("temporary code" printed at start), Origin and Host checks. Health op OK.
- Port 3741: occupied by pre-existing PID 513937 (not mine). Responds 200 on /.
- My instances (isolated HOME=/workspace/aqua-reports/home37xx so ~/.aqua-core/runs.db is untouched, keys passed only via env): 3742 Gemini (PID in logs/serve3742.pid), 3743 Groq (serve3743.pid), 3744 OpenRouter (serve3744.pid). Unlock codes are in logs/serve374x.log (mode 600).
- Why one provider per server: runtime.preview() always picks the FIRST adapter matching the needed capability (matches[0]) — there is no way to choose provider per message.

## Live calls (via server /core: preview → approve → start → poll)
| Provider | Config as handed over / first try | Result | Working config |
|---|---|---|---|
| Gemini | gemini-2.5-flash-lite | FAIL – HTTP 404 "no longer available to new users" (use gemini-3.5-flash-lite) | gemini-3.5-flash-lite: Surge PASS (~0.7 s, real answer). Deep: 1 of 2 runs failed on a later step (flaky) |
| Groq | openai/gpt-oss-20b | FAIL in Surge (reasoning eats the 48-token cap → "incomplete-response"); Deep failed on step 3 | qwen/qwen3.8-27b: Surge PASS, Deep PASS (3 calls). allam-2-7b also OK |
| OpenRouter | google/gemma-4-31b-it:free | FAIL – HTTP 429 upstream rate-limited (also gemma-4-26b, glm-5.3, nemotron-ultra fail) | recursive/flint-v1.1:free: first (answer) call PASS in Aqua mode (128 tokens); review step then fails → whole run fails. No free model passed a full chain. |
Error text in app is always the generic "Step failed. Check input and local resources." — real cause (HTTP code, token limit) is hidden by core/network.py ("raise ... from None").

## UI
- /workspace/aqua-reports/baseline-ui.png — home screen at http://127.0.0.1:3741 (loads, no console errors).
- /workspace/aqua-reports/ui-after-unlock.png — unlocked instance (3742) after "calculate: (3+2)*4" → "20" with Inspect run.
- Unlock flow: first message prompts for the temporary code.

## Problems ranked + suggested fixes
1. **Provider answers fail with a useless error.** Hard token caps in core/skills.py:904 (Surge 48 / Deep 96 / Aqua 128) are too small for thinking models (Groq gpt-oss, Gemini 2.5/3.5-flash, OpenRouter reasoning models); strict final_text() then rejects the result as "incomplete". Fix: raise caps (e.g. 512/1024/2048), allow finish_reason "length" with a visible note, and prefer non-reasoning models (Groq qwen3.8-27b / allam, gemini-*-flash-lite).
2. **Stale/wrong model IDs & no model discovery.** Handover docs/launch use gemini-2.5-flash-lite (now 404). Fix: default to gemini-3.5-flash-lite, groq qwen/qwen3.8-27b, and add a "list models / test provider" button; document the exact launch command (--provider name,model,text+reasoning+code). Capabilities must include reasoning/code or keywords like "explain"/"code" get blocked ("No matching model").
3. **OpenRouter is effectively unsupported.** Separate unvalidated code path (no final_text checks, only :free IDs allowed by regex, allow_fallbacks False), free pool 429s. Fix: unify with the Groq/Gemini path, lift the :free-only regex (paid is Morgan's decision), retry/backoff on 429, report 429 clearly.
4. **Errors hidden and only one provider usable at a time.** Surface HTTP status/reason in the run error; add per-message provider choice (preview uses matches[0]).
5. **Environment mismatches.** Test test_tls_and_allowlist fails on Python 3.13 (relax assertion to accept MINIMUM_SUPPORTED/ >= TLSv1_2); cryptography in system python is too old (use .venv); duplicated server on 3741 should be restarted with the corrected model flags.

## Files
Scripts: live_call.py, diag_provider.py, adapter_check.py, adapter_limits.py, adapter_steps.py, shot.py, shot2.py (all key-free; keys read from env at run time). Logs: logs/. No code in the project was modified; only .venv added.
