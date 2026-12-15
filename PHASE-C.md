# Phase C · Intelligence pilot and verification
December 13, 2026

## What works

The approved Phase B app, office topology, catalogs, local project files and legacy Chat remain in place. This release adds a separately launched loopback service with explicit /local routing in the existing composer. The user reviews the proposed plan before the job is stored and dispatched. There is no automatic takeover of existing Chat. Standard Chat still uses the old provider adapters, including their browser key storage and fallback behavior. The pilot does not read those keys.

The rules in core/skills.py classify explicit commands and a limited set of natural language patterns. Recognized calculations skip model inference. Simple general requests use one shared local model. Deep and Aqua add critique and revision for longer requests or recognized complex intents. The maximum generated tokens per stage are 48, 96 and 128 for Surge, Deep and Aqua. Input to the model is bounded and later stages use short excerpts of earlier drafts. No prior chat, long-term memory or private chain of thought is supplied. The runtime loads a single GGUF engine and serializes inference. There is no automatic selection among different model weights or paid overflow.

The 17 registered functions span 12 departments. Assignment is by capability. A profile does not create a worker. Two execution slots can run independent tools in parallel. Submitted Python is parsed and never evaluated. Syntax failures add a diagnostic step only when needed. Document analysis and source selection share a plan, run independently and feed a line checker. The report composer combines their outputs and the input checksum. The activity view shows actual attempts, dependencies, wall time and UTF-8 output size. A dependency is an in-process handoff. Its length does not measure network traffic. The planned map has no simulated activity. Recorded handoffs are static snapshots. Events are polled during execution, so fast operations can finish between refreshes.

## Candidate screening

catalog/screen.csv contains one offline screening record per ID. core/catalog.py reads all 352 original entries and the 283 Agency Agents references. It applies shortlist decisions and metadata filters for locality, role type, startup burden and priority. This is a qualitative fit assessment for a small Python service and the existing web client. It is not an installation or comparative benchmark of 635 products.

Twenty shortlisted records cover routing, planning, primary sources, citation checks, accessibility, language diagnostics, reproducibility, browser and Python testing, embedded retrieval, PDF viewing, numeric reconciliation, reporting, contracts, permissions, recovery and four Agency reference roles. The actual implementation uses first-party tools and standard-library SQLite, AST, HTMLParser, Decimal and Fraction. The optional inference adapter uses llama-cpp-python. ExternalAdapter is a denial boundary. It does not implement new authenticated hosted calls. Existing provider connections are available only through normal Chat. The system does not install, execute or pass third-party profile instructions to the model.

## Comparison on this host

Linux x86-64, Python 3.12, CPU, two inference threads, llama-cpp-python 0.3.38, SmolLM2 135M Instruct Q4_K_M. Model SHA-256 2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d. Temperature zero, maximum 48 output tokens for the arithmetic comparison. Both routes ran in the same process after model load, direct first. SQLite was in memory for this comparison. Tests made no hosted inference calls. The optional engine and weights were downloaded separately during development.

| Measure | Direct local model | Routed arithmetic |
|---|---:|---:|
| Returned nonempty text | 8/8 | 8/8 |
| Last numeric answer correct | 1/8 | 8/8 |
| Model calls | 8 | 0 |
| Median wall time | 810.11 ms | 1.46 ms |
| Slowest case | 978.51 ms | 3.07 ms |
| Total process CPU time | 12,612.76 ms | 15.68 ms |
| Process peak RSS at end of batch | 202,440 KiB | 202,696 KiB |

These eight fixed questions cover basic arithmetic only. Exactness compares the last number in the response with the expected integer. Nonempty text can be wrong or truncated. The two memory measurements share a high-water mark and do not isolate route memory. This sample does not measure general reasoning, planner quality, or real provider latency. A separate smoke test on one explanation recorded 844.84 ms for one Surge call and 5,453.98 ms for three Deep calls. No quality advantage was established for model self-critique. Raw measurements are in results/.

## Reliability and boundaries

- Runtime tests exercised all 12 department identifiers and verified dependency outputs. A barrier proved two independent branches reached execution concurrently. Cancellation prevented later output commits. The restart test reopened an on-disk database with a deliberately interrupted state, resumed and produced exactly one plan and one report. A real power-loss test was not performed.
- Unauthorized origins and tokens, non-public file paths, forbidden math syntax, invalid coordinates, an oversized request and disabled external generation were rejected. The loopback service uses a random startup bearer code held in page memory, exact Host and Origin checks, a static asset allowlist and a separate private data folder. It is a single-user prototype. It lacks TLS, per-user authentication, encrypted storage, process isolation, rate limiting and multi-host locking. Do not expose it to a network. Only load trusted weights.
- Two simultaneous jobs, two execution slots, 100 saved runs, 12 attempts per run, 8,000 input characters, 650 characters for a general model request, 15,000 characters per output, and a 60-second cooperative budget per execution or resume. Cancellation checks run between steps and during streamed generation. A native call already in progress cannot be forcibly interrupted. Timing includes scheduling and waiting. Usage counts calls and characters, without token billing or quota estimates.
- Chromium 156 with Playwright passed the local unlock, approval, actual GGUF Chat request, six-step document workflow, eight handoffs, event privacy, reload, coordinate chart and deletion checks. Static regression tests covered modes, history, drafts, attachments, export, access restrictions, layout controls, catalog search, project files and rejected settings writes. No physical iOS or live remote provider test. See results/ for logs.
- Future work includes controlled model comparison on open-ended tasks, independent model verification, signed project identity, parsing isolation, file permissions, network research and quota enforcement. Store separates persistence from scheduling. Firebase would require a new authenticated transactional implementation and defined ownership semantics. No Firebase credentials, SDK or cloud migration are present.

## Reproduce

Run from the extracted folder. Runtime tests require Python 3.11+. Local browser checks require Playwright and Chromium on PATH. Use the optional model setup in README.md for the two model tests. The browser fixture writes screenshots to a sibling pilot directory.

```sh
python tests/runtime_test.py -v
python tests/local.py
python tests/local.py "$HOME/.aqua-core/smol-q4.gguf"
python tests/compare.py "$HOME/.aqua-core/smol-q4.gguf"
python tests/shared_model.py "$HOME/.aqua-core/smol-q4.gguf"
node tests/catalog.cjs
node tests/office.cjs
```

Primary additions are core/, local.js, catalog/screen.csv, the runtime and comparison tests and results/. Integration edits are in app.js, index.html, lab.js and center.css. Earlier instructions and release notes are preserved as STATIC.md and PHASE-B.md.
