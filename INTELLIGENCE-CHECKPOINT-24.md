# Checkpoint 24 — document retrieval and provider readiness
Scope split: this branch owns documents, software engineering, general web research, Gemini/Groq and physical iPad validation. It does not change OpenRouter, the physical iPhone test, autonomous workforce or model weights. Checkpoint 23 is retained separately.

## Implemented
- Document search uses FTS5 Porter Unicode tokenization, distinct query-term coverage ahead of BM25, and exact source offsets from FTS highlights. It handles some inflections, not semantic paraphrases or full OCR; multiple inflections of one stem can still count separately. Ranking is per line, not across pages. Original physical page/quote verification remains mandatory. No new operation names (200).
- Static Python review flags an apparent builtin `raise NotImplemented` as a risk, not a proof, checking visible shadowing. It does not execute or edit the submitted code.
- `core/provider_probe.py`: opt-in single Gemini or Groq request using the actual server adapter, fixed synthetic prompt, no history, files, or fallback. It reports status, measured latency and upstream usage when available; it never prints keys or raw provider errors. Model choice must be verified by owner; no claim of free usage. Tests intercept the network transport and use synthetic responses.
- No Gemini/Groq credentials were configured in this environment, so no live calls were made.

## Host commands for live testing
Configure AQUA_GEMINI_KEY and AQUA_GROQ_KEY privately in the server environment, outside the repository. Do not paste them into chat, logs or the command line. First run without the network flag (expected not-run); only after confirming model availability, permissions and potential charges run:
```sh
python core/provider_probe.py --provider gemini --model VERIFIED_MODEL_ID --allow-network
python core/provider_probe.py --provider groq --model VERIFIED_MODEL_ID --allow-network
```
A passing handshake means only the fixed prompt worked. General model quality, quotas, and chat routing require separate evaluation.

## Next research connector
Crossref remains available for DOI metadata only. General web search needs a separate authorized destination, not a silent replacement for Crossref. Candidate: Brave Search Web Search for human-facing search links, or LLM Context for agent inputs (separate credentials/terms); neither installed nor called. Require explicit provider selection, minimal query, strict HTTPS/URL and output validation, no arbitrary fetch or external instructions, and track source retrieval vs claims. Official docs: https://api-dashboard.search.brave.com/documentation/services/web-search and https://api-dashboard.search.brave.com/documentation/services/llm-context. Evaluate free options before adding paid access.

## iPad only
Physical hardware remains untested. Use the existing private HTTPS device launcher and preflight, with trusted certificate; pair from actual iPad Safari. See PHYSICAL-DEVICE-CHECKLIST.md. Record OS version, device, Safari behavior, network reconnect, orientation, keyboard, PDF attachment and citation navigation, downloads, encrypted saved-run reload/restart and revocation. Do not share credentials. Full desktop HQ remains intentionally desktop-only.

## Verification
Full suite: 410 tests passed; successful dispatch of all 200 callable operations. JavaScript syntax and connection failure/recovery tests passed. No physical devices, external provider requests or model training were used.
