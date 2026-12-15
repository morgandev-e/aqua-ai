> Historical Phase C.2 release record. For the current build, see [START-HERE.md](START-HERE.md).

# Aqua • Phase C.2 intelligence pilot
14 December 2026 • single-user local build

## Decision summary

Use this build for hands-on desktop review and local deterministic tasks. Keep external inference off until a provider and an account budget have been verified. The tiny local test model failed the synthesis trial. It is unsuitable for reliable general coding.

C.2 continues the verified Phase C source. The original ZIP SHA-256 is `0e419d45d01d3b24e2da4a0e970b61e0c1523fee390ae3b562375aa5a2e8e1d1`. No existing database, credentials, saved conversations or catalog entries were migrated. The catalog assets match the original. All 352 primary records and 283 additional profiles remain available. The office still has 130 nodes and 167 planned connections. All 38 registered operation types resolve to real rooms in 12 departments. Two worker slots share one optional local inference engine. No catalog entry automatically gains execution permission.

## What changed

- **Ordinary Chat** routes through the launcher. Unlock once in the tab. Recognized tools answer inline with expandable activity, artifact downloads and desktop inspection. The old /local review path remains. Opening just the static files retains the historical browser-based Chat path, which has a different privacy model.
- **Routing** combines weighted word and bigram similarity against curated English examples with structured argument parsing, confidence and ambiguity checks, plus local capability and mode rules. Short calculations avoid the model. General requests need an eligible model. Deep and Aqua can add a critique and revision. The critic shares its model with the writer and can repeat its mistakes. This is a small retrieval and grammar router. It has no trained semantic embedding model or autonomous planner.
- **Planning** builds an ordered dependency graph from allowed steps. Validation rejects unknown steps, missing or repeated dependencies, cycles, multiple terminal outputs and oversized plans. Independent tasks can run concurrently. Error diagnosis and a single repair branch are added conditionally. The calculator workflow uses an explicit interface specification, optional local catalog research, HTML generation, markup and structure checks, then packaging. The generated app is a constrained four-function template. No general website builder or arbitrary code runner is installed.
- **Research** uses a fixed Crossref endpoint with topic approval and at most one search and three DOI checks. Exact title, DOI and available year are rechecked through the same registry. Results link to DOI records. This does not establish research findings, peer review, independent corroboration or general web coverage.
- **Documents** reuse bundled PDF.js. Short text PDFs support targeted SQLite FTS5 retrieval. Cited text is checked against line, offset and page marker in the extracted text. The browser opens the matching original page. This establishes textual grounding only. Scans, partial PDFs and images are rejected in this route. One file, 8,000 characters including the request. Existing Office extraction is best effort. CSV reconciliation checks complete decimal columns independently using exact fractions.
- **Other tools** include arithmetic cross-checks, forward and backward reasoning over simple class inclusion statements, Python parsing with a narrow missing-colon repair, HTML language and image-alt checks, bar-chart scale checks and geodesic distance verified with a second calculation. Maps use coordinates on an offline grid, with no tiles, directions or geocoding.
- **Coding** supports short, explicit single-variable arithmetic instructions with numeric examples. Supported transformations include doubling, tripling, squaring, cubing, halving, negation and arithmetic with constants. Other example-based functions can use an eligible code model. The checker parses a restricted expression tree and interprets numeric operations as fractions. It does not execute Python. Passing examples cannot establish correctness for all inputs or floating-point behavior. No automatic source writes.
- **Self-description** reports tool scope, limitations, model presence, current slot occupancy, research permission, configured provider count and readable source paths. Source lookup is a bounded, allowlisted line search. It cannot access arbitrary files or environment values.
- **Control Center** shows real operation status, dependencies, transferred output bytes, destinations, recorded HTTP duration and provider-reported token totals when present. The API inspector separates launcher configuration from the planned topology. Agent Center reports worker capacity and the last measured request in the selected run. A dependency is an in-process handoff. Transfer size is the UTF-8 size of its source output. No simulated agents or packet animations. Fast jobs may finish between polls.

## Permissions and limits

The standard-library service binds to 127.0.0.1 with exact Host, Origin and temporary bearer checks on the API. A fixed list restricts static assets. The browser content policy limits connections to this origin. The launcher ignores legacy browser keys and suppresses automatic discovery. The static app still has its legacy browser key, discovery and fallback behavior. Never use static hosting as a substitute for the launcher when testing privacy controls.

Provider adapters are fixed to Groq, Gemini and OpenRouter. Capabilities come from operator configuration. The first matching configured provider can be proposed for a normal Chat model task. Approval covers the displayed input and any generated drafts, the displayed route, mode and maximum model calls. A single-use ticket expires after 90 seconds. No provider redirect, automatic failover, quota lookup or key migration. Provider-side processing and charges cannot be undone. Real model calls were disabled in testing. No live provider, billing controls or free-tier promises have been verified.

The launcher bounds runs to two concurrent jobs, two worker threads, 12 attempts, 60 seconds per execution session, 100 saved runs, 15,000 characters per output and 650 characters for model requests. Temporary runs are in memory and excluded from the saved list. Normal Chat text and the unencrypted local SQLite run store have independent retention. Deleting one does not delete the other. Saved runs can be removed in Execution. Stop is cooperative. An in-flight transport may finish after cancellation. A local resume uses completed checkpoints. A network run cannot replay through Resume. Re-submit and approve it again. Use a single trusted OS account and one launcher. This is not a production sandbox or a multi-user backend.

## Test record

Evidence in `results/c2/` was collected on Linux, Python 3.12 and headless Chromium 156.0.8078.79. The environment had a two-CPU quota. Browser tests used synthetic documents and isolated stores. Physical iOS and live hosted models were not tested.

| Check | Result |
|---|---|
| Baseline and advanced Python suites | 4 + 11 passed. Includes parallel steps, cancellation, interrupted recovery, invalid input, privacy, stale approvals, source mismatch, model fixtures and tampered results. |
| Routing and arithmetic | 18 fixed intent expectations and 100 seeded arithmetic checks passed. These cover known patterns. |
| Coding | Eight offline operation cases passed. A conflicting example failed closed. A controlled bad draft triggered a successful repair. The 135M local model failed to write the triple function even after a second attempt. The offline writer subsequently passed that request through Chat without inference. |
| Ordinary Chat and artifacts | Browser verified unlock, answers, cancellation of a proposed request, provider approval against a test double, 7 calculator operations, 9 dependency transfers and 6 functional tests of the downloaded HTML. The browser blocked file URLs, so the test served the exact downloaded bytes through an intercepted local URL. |
| CSV and PDF | Numeric column total passed. A two-page generated PDF returned the requested February passage and opened page 2. No physical iPhone PDF claim. |
| Public research | A real public query for photosynthesis yielded two titles matching second DOI lookups. The final recorded HTTP durations were 2714.96, 395.01 and 434.73 ms. No user data or model API was used. |
| Regression | History, draft, attachment and mode preservation, mobile exclusion, directory, keyboard and responsive checks, project-file integrity, provider timing and local GGUF browser paths passed. A browser wait initially used forbidden eval. Locator assertions replaced it. A model wait under contention exceeded 15 seconds. The retest used the job deadline plus five seconds. |
| Performance | Synthetic graph projection only had p95 of 2.40 ms for 1,000 leaves and 5.40 ms for 5,000. These measurements exclude browser rendering. |

## Candidate trials and interpretation

The shortlist remains in catalog/screen.csv. These are narrow implementations of relevant functions, with separate tests. No third-party agent application has been certified. PDF.js and Playwright were already present. The common runtime uses standard-library Python, SQLite and optional local llama.cpp.

| Candidate or capability | Measured trial | Outcome |
|---|---|---|
| 01-22 routing and 01-23 planning | 18 intent checks, invalid graphs and conditional branches | Passed in covered cases |
| R02-21 and R02-25 source checks | Crossref DOI lookup and mismatched metadata fixture, 5 offline research trials | Metadata verified only |
| 03-06 interaction review | Five markup trials and generated calculator checks | Limited to the implemented checks |
| 05-24 debugging | Five broken-syntax trials and a clean-snippet control | Missing colon repaired, no program execution |
| 06-03 Playwright | Six calculator browser cases, Chat and file workflows | Passed in Chromium |
| K07-03 FTS5 and 08-02 PDF.js | Page retrieval and a deliberately incorrect page marker | Correct page opened, incorrect reference rejected |
| 08-37 table reconciliation | Five CSV trials plus mixed cell and wrong-total controls | Passed |
| 09-02 artifact creation | Five calculator package trials plus downloaded-file tests | Constrained HTML and text only |
| 11-27 and 12-30 | Scoped denial, cancellation and restored checkpoints | Local pilot only |

**Benchmark limitations matter.** The direct baseline used local SmolLM2 135M Instruct Q4_K_M, llama-cpp-python 0.3.38, a 48-token limit and one attempt per case. The tool path repeated the same 11 cases five times. It passed 55/55 fixed output checks. The direct model met 0/11 of those exact criteria, including the percentage and class-inclusion cases. Five trials per case measure repeatability. They are not 55 independent questions. Source lookup, catalog, citations and file generation require tools the direct model did not have, and formatting constraints affect automated scoring. This cannot establish a general intelligence advantage or predict performance with a larger model.

In the paired run, median wall time was 4.26 ms for the local tools and 4,839.16 ms for the small direct model. Median process CPU was 2.34 ms and 6,927.38 ms respectively. Process peak RSS was 211,248 KiB after the routed phase and 210,352 KiB after the direct phase in the same process with weights loaded. CPU contention varied. A separate final tools-only run had median 4.05 ms and p95 14.67 ms. These in-memory timings exclude browser rendering, PDF parsing and live web traffic. The benchmark research task used a synthetic Crossref response.

## Reproduce

From the extracted folder, use the following offline checks. Browser tests additionally need Playwright, Chromium and ReportLab available in the test environment.

```sh
python tests/runtime_test.py -v
python tests/advanced.py -v
python tests/benchmark_c2.py
node tests/catalog.cjs
node tests/office.cjs
node tests/projection.cjs
python tests/chat_core.py ./screens
python tests/local.py
python tests/browser.py regression ./screens
python tests/browser.py mobile ./screens
python tests/browser.py quality ./screens
python tests/browser.py views ./screens
python tests/center.py ./screens
python tests/file-safety.py ./screens
python tests/observations.py ./screens
```

For the optional real query, add `--public` to the chat_core.py command. For the optional small model, pass its GGUF path to tests/shared_model.py, tests/benchmark_c2.py, tests/coding_model.py and tests/local.py separately. The coding model probe intentionally bypasses the offline writer to measure the model alone.

## Changed files and next decisions

New router, network, specialist and coding modules live in core/. The coordinator, skills, adapters and launcher were updated in runtime.py, skills.py, providers.py and serve.py. Browser integration changes are in app.js, attachments.js, chat-core.js, index.html, lab.js, local.js, providers.js, settings.js, style.css and center.css. Tests, raw measurements, README.md and this report accompany the source. PHASE-C.md preserves the previous release record.

Next, benchmark a more capable approved local model against held-out prompts with equal source access, then expand verified research beyond publication metadata. Before any shared deployment, design user isolation, encryption, budget enforcement and audited credentials. No deployment, cloud service, external model activation or paid infrastructure was added.
