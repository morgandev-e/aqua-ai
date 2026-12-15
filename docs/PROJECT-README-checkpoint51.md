# Aqua Core — complete local pilot, final handoff

**Start with [START-HERE.md](START-HERE.md)** for current setup, verification, known limitations and the handoff to the next developer. The notes below are cumulative historical records; earlier operation counts, test results and setup limitations describe those checkpoints, not necessarily the current build.

---

# Aqua C.2 • Chat and Control Center

Extract the ZIP and open a terminal in the directory that contains index.html. Use Python 3.11 or newer with SQLite and FTS5. No packages are needed for the built-in tools.

```sh
python core/serve.py
```

On Windows, use `py -3 core/serve.py` if needed. Open **http://127.0.0.1:3741/** in a private desktop profile. Type a question into Chat and unlock with the temporary code printed in the terminal. Keep the code private. Restarting changes it. Close the launcher with Ctrl+C. Do not publish this service, forward the port, run two copies on the same database or run it on a shared account.

## Try it in ordinary Chat

- Could you work out 18 percent of 250?
- All robins are birds. All birds are animals. Are all robins animals?
- Find PDF in our catalog
- Build and test a dark calculator with design research
- How far is it from 0,0 to 0,90?
- Show source core/router.py classify
- Which tools are available?

Attach one small text PDF and ask a question with terms found in the PDF. Select **View page** on a citation to open the original page. CSV attachments use numeric reconciliation. Python and HTML attachments get static checks. The launcher rejects images, incomplete PDF text and requests exceeding 8,000 characters. It processes the current attachment only. No OCR is included.

For a reproducible debugging example, paste these two lines together.

```text
Debug Python: if ready
    print(123)
```

**Inspect run** opens the recorded steps in desktop Execution. Use Information flow to review the actual dependency transfers for that run. The topology in Network is still a plan. Agent Center shows worker capacity, not a count of role descriptions. Desktop headquarters requires a fine pointer, a non-mobile browser and a window at least 960 CSS pixels wide.

## Data and permissions

Ordinary Chat keeps the existing browser history behavior. The launcher additionally saves normal run inputs, outputs and checkpoints in **~/.aqua-core/runs.db**, outside this folder, unencrypted. Chat deletion and run deletion are separate. Use Execution → Delete for runs. Deletion is logical and copies may remain on disk or in backups. Back up this folder only with the launcher stopped. Temporary Chat keeps runs in bounded process memory and requests removal after completion. Avoid secrets in prompts and documents.

**Stop** requests cooperative cancellation. An already transmitted request may still be processed. Resume a stopped, failed or interrupted local job in Execution. External jobs require a new message and approval. A fresh request may repeat earlier work. The optional `/local` shortcut keeps the text out of the Chat transcript and opens a desktop approval screen. It saves a run even outside normal Chat. Use ordinary Chat for attached files and research.

## Optional public research

Restart with `python core/serve.py --web`. Ask **Find papers about photosynthesis**. Review the public query before choosing **Allow once**. Only the query and returned DOI identifiers go to Crossref. The first three results are screened for relevant title terms and rechecked by DOI before citation. This verifies metadata. It does not verify full-text findings. Clicking a DOI opens the publisher route in your browser.

## Optional server model adapters

The launcher ignores provider keys from browser storage. External model requests require all of the following.

1. Set the matching private server environment variable using your shell's secure secret facility. Use AQUA_GROQ_KEY, AQUA_GEMINI_KEY or AQUA_OPENROUTER_KEY. Keep keys out of command arguments, project files, Chat and screenshots.
2. Start the launcher with one or more `--provider` arguments. For example, replace MODEL_ID with an identifier you have independently verified before using `python core/serve.py --provider groq,MODEL_ID,text+reasoning+code`. Use gemini or openrouter for the other adapters. OpenRouter accepts only owner/model:free identifiers. Availability, upstream routing, quotas and prices are unverified. Groq or Gemini may bill the account.
3. Review the destination, current message and call limit in Chat. Choose **Allow once** only if you approve disclosure and any possible charges. The first configured model declaring the required capability is proposed. No automatic provider fallback occurs. Cancel preserves the draft. Text and generated drafts only, no prior transcript or attachments. The code path is protocol-tested with local doubles. No live provider has been certified.

The legacy static app is still available separately without the launcher, as described in STATIC.md. Its older browser credentials, direct requests, model discovery and fallback behavior still apply there. Use the launcher for C.2. Origins have separate browser storage. No credentials or history are migrated.
## Optional local inference

Tools use only the Python standard library. General language requests need a trusted local GGUF model. No model or Python environment is bundled. For the small benchmark model, use a separate virtual environment. The optional commands below download software and about 105 MB of weights from public hosts. They do not call a hosted model.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.38
python core/model_setup.py
python core/serve.py --model "$HOME/.aqua-core/smol-q4.gguf"
```

For Windows PowerShell activate with `.venv\Scripts\Activate.ps1` and use the same Python commands. Wheel availability depends on platform. The test used Linux x86-64 and Python 3.12. The setup helper checks SHA-256 before accepting the [SmolLM2 135M Instruct Q4_K_M](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF) weights. This small model is for testing, with substantial quality limitations. You can point --model at a different trusted llama.cpp-compatible model. Review its license and resource needs first.

Try `/local Explain why water freezes.` with Surge and then Deep. The latter routes an explanation through draft, critique and revision. A critique by the same model can repeat the original mistakes.

A local function writer handles explicit arithmetic operations with numeric examples. More ambiguous transformations require a model. Try “Write Python to triple a number. Tests: scale(4) == 12, scale(-1) == -3”. A returned function must meet the example contract. Rejection means that no verified function was produced.

See RELEASE.md for the test record, limitations and reproduction commands. PHASE-C.md and PHASE-B.md describe earlier checkpoints.

## Aqua Core Knowledge Foundation 1 (intelligence checkpoint)

This checkpoint adds two local specialist operations to C.2. The existing launcher,
control center, provider connections, catalog, and permission model are preserved.

Examples in ordinary Chat:

- Who are you?
- What is compound interest?
- Knowledge: subjects
- Knowledge: finance
- Knowledge: discounted cash flow
- Knowledge: sound waves
- Finance: help
- Finance: compound 1000 5 10 1
- Finance: npv 10 -100 110

The knowledge pack contains original concise educational notes and further-reading
links. No live price, current legal or medical guidance, or personal advice is produced by
this index. The finance tool evaluates hypothetical scenarios supplied by the user
with two numeric representations; it never places trades or contacts a provider.
Only exact known educational topic titles auto-route from a simple question.
Other ordinary chat requests keep the existing model path.

This is not model retraining; no weights are included. Neither Hermes, OpenClaw,
nor OpenBot is installed in this checkpoint. The provider adapter limitations
described above still apply.

See INTELLIGENCE-FOUNDATION.md for counts, validation and the next proposed batch.

## Intelligence Foundation 2

Use "capabilities: all" to inspect actual operations or "capabilities: finance"
for one specialist's contract. These are local callable routines, not independently
trained models. The preview and recorded Execution steps include effect and
scope information. New finance operations are listed in "finance: help";
knowledge includes 135 notes across 23 subject areas. See
INTELLIGENCE-CHECKPOINT-02.md for verification and current limits.

## Aqua Core Research 03

Open the local launcher as above, then Headquarters → Execution → Research vault.
Paste only source text you are authorized to retain. Give the source title,
publisher, date, rights basis and clean HTTPS pointer when applicable. Select an
exact quotation that appears once in the pasted text. Review the proposed record
and explicitly approve it within two minutes. Only the short quotation, metadata,
your separate interpretation and hashes are retained, not the full pasted source.

The vault is local-only, separate from Chat and never added to model prompts.
Search the notebook directly. In a revision, re-paste the source and approve;
the active record is replaced only when its expected revision is current. Expiry
excludes records from normal searches; use Include expired notes to inspect or
delete them. Deletion affects the current database record, not copies elsewhere,
backups or recoverable disk bytes. The SQLite database is not encrypted.
Private research is not automatically crawled, uploaded or trained into a model.
Exact matching does not confirm that the publisher wrote the text or that the
claim is true. A URL is a pointer, not an assertion that it was fetched.

Small text PDFs now carry a structured browser-extracted page manifest. Page
references mean one-based physical pages, not printed page labels, and only
these references get clickable PDF previews. Text that says "Page 99" cannot
change the manifest's physical page number. The local server checks the quoted
span and page against the supplied manifest; it does not independently parse
the original PDF bytes. Printed labels are not used as physical indexes.

## Aqua Core Finance 04

Use ordinary Chat with Search off:

- Type **statement: help** for the exact input format.
- Attach `tests/fixtures/finance/annual-valid.csv` and type **statement** to
  run the included synthetic example, or paste the CSV after `statement:`.
- Use `capabilities: statement_analyze` to inspect its purpose and limits.
- Select Inspect run to see the four actual steps: intake, analyst, independent
  verifier and report. Download the final text report from Chat or Execution.

The strict template accepts one company, one currency and scale, one to three
consecutive full fiscal years, and 23 named values per year. Every required
value must be supplied; it does not guess, extract figures from arbitrary PDFs,
or convert currencies. Use actual financial statement definitions consistently.
The own-company label and currency are user-supplied and not authenticated.
Expense and capex inputs use positive cost magnitudes, with signed other income,
tax benefits, cash flow and foreign exchange effects. Other cash adjustments,
mixed scopes and partial periods are not supported. Use only unrestricted cash
and cash equivalents, consistently classified as current, with simplified
income statement other income containing all remaining nonoperating items.
No separate total equity movement reconciliation or indirect CFO reconstruction
is attempted.

The analyzer checks the balance equation; current and debt subtotal bounds;
gross, operating and net income; cash roll-forward, cash ties and year-to-year
opening/closing continuity. Differences are exact at the supplied precision;
rounding can trigger a flag. A flag is not proof of fraud or an accounting error.
Ratios are withheld for flagged years. Across-year metrics also require a
previous valid year. Nonpositive denominators yield undefined metrics.
Debt-to-equity here means interest-bearing debt / positive book equity.
Free cash flow uses CFO minus cash capex, a simplified definition. All numeric
results are in the reported scale, percentage, or ratio as labeled.

The verification step reparses the original submitted CSV and independently
recalculates using integer-cent and Decimal arithmetic, comparing against the
rational calculation. Evidence line numbers refer to the normalized submitted
CSV, not necessarily original filing pages. This is local consistency screening,
not financial advice or audit assurance. No provider/model call is needed.

## Aqua Core Evidence 05 — source-to-finance workflow

In the local launcher, normal Chat (not a temporary chat), with Search off:

1. Attach `tests/fixtures/finance/source-single-year.pdf` (or the matching TXT)
   and type **statement-source**. Alternatively paste text after
   `statement-source:`. Type `statement-source: help` for requirements.
2. Aqua proposes exact labeled amounts, with source lines and physical PDF page
   indexes when available. A missing or unsupported source row blocks that field;
   multiple supported candidates require your selection. Four or more candidates
   for a metric block it. No values or reporting periods are inferred.
3. Choose **Review figures** in Chat or the saved Execution run. Supply the
   entity, fiscal year, currency and scale. Inspect each exact quote and sign
   convention against the original. Confirm the checkbox and approve.
4. Aqua saves a separate five-step local financial statement run. Its final report
   maps each approved amount to the original source line, page where applicable,
   exact quote and parent extraction digest. Download the report or inspect
   the actual specialist handoffs. The parent and child records are separately
   deletable, as are Chat history and any downloaded copies.

This is a deliberately strict **single-period** source extractor, not a general
10-K/PDF table parser. Use a narrow passage with one explicit amount on each
recognized label line; amounts may use comma thousands separators or accounting
parentheses. Mixed-period columns, currency symbols, footnote suffixes, ambiguous
dashes, mismatched signs and missing metrics are not guessed. Extracted PDF
text is the browser-supplied physical-page manifest, not an independent parse
of original PDF bytes. Metadata and accounting scope are reviewer attestations.
If the source has incompatible accounting definitions, do not approve.

Approval is bound to the saved verified extraction, is single-use and expires
after ten minutes. Source approval requires a normal saved run rather than a
temporary extraction; no provider, model or research web request is made.
The resulting financial screen is not audit assurance, a valuation or
investment advice. Source records and outputs remain in the local SQLite
database under the existing deletion/retention rules.

The included PDF is synthetic and contains no real issuer data. Its independently
extracted physical-page text was checked with pypdf using an optional test,
not production browser testing. The normal runtime still needs no additional
Python package for these operations.

## Aqua Core Engineering 06 — bounded Python review and repair

Launch the existing local application, open normal Chat and keep Search off.

- Attach a small Python file and type `code-review`, or paste Python after
  `code-review:`. Try `code-review: help` and the synthetic
  `tests/fixtures/engineering/defective_review.py` fixture. The report contains
  line-level syntax defects and rule-based findings. It compiles but never
  executes submitted Python. It is not a full linter or a security audit.
- Attach `tests/fixtures/engineering/repair-add.json` and type `code-repair`,
  or paste the JSON after `code-repair:`. Try `code-repair: help` for the
  input contract. Supply one restricted integer/Boolean function, explicit
  examples for candidate selection, and distinct held-out examples.
- The repair search considers bounded single-operator and integer-literal
  changes. A candidate must be unique on the selection examples and pass
  the held-out examples through two independently implemented restricted
  evaluators. Generated boundary probes check evaluator agreement only,
  not independently known correct answers.
- Inspect the real steps in Headquarters and download the proposed Python
  candidate only when the workflow accepts one. No submitted program is
  executed, no project file is modified, and no external model is called.

The supported repair subset is intentionally narrow: pure functions with
bounded integer/Boolean operations, local assignments, conditionals and
bounded range loops. Arbitrary Python, imports, external calls, recursion,
and unbounded execution are rejected. A verified candidate is not a proof
of correctness beyond the supplied examples. Review any patch before use.

## Aqua Core Architecture 07 — multi-file Python project review

In the local launcher, use normal Chat with Search off:

1. Attach `tests/fixtures/project/architecture.json` and type
   `project-review`, or paste JSON after `project-review:`.
2. Use `project-review: help` for the schema. Supply a `files` object mapping
   1–12 root-relative Python file names to complete source strings. Include
   every regular package's `__init__.py`. Optionally declare non-local import
   roots in `external` and select submitted paths in `changed`. The whole
   manifest must fit in 7,500 characters and at most 48 import references.
3. Aqua inventories the files, checks syntax and targeted static rules in
   parallel with import analysis, verifies the result, and renders a report.
   Open Inspect run or Headquarters → Execution for the dependency map.
   Arrows point from importers to referenced files; dashed arrows denote
   possible package submodule references. Amber nodes belong to potential
   cyclic groups. The text report is the accessible equivalent.
4. Download the report or dependency evidence JSON. Use the changed-file
   impact list to plan downstream tests. No source file is edited.

Paths in a manifest are labels only: the workflow does not read the filesystem,
execute imports or run submitted code. It resolves explicit names against the
submitted regular-package inventory, distinguishes declared external roots
from unclassified names, and reports unresolved local and invalid relative
references. Declared external roots are not verified installed. Namespace
packages, implicit package initializer edges, dynamic imports, import hooks,
symbol lookup and runtime search paths are outside scope. Syntax-failed files
are visibly skipped in dependency extraction. Static findings are capped
at eight displayed findings per file (scanner records at most 100). A potential
cycle can be harmless depending on import order and conditional/deferred code.
Test results are not a deployment or security assurance.

The dependency graph is checked against fresh source extraction, with an
independently implemented transitive closure algorithm used to verify
reachability. The source resolution rules and output formatting are shared.
Normal runs retain supplied source in local SQLite under the existing
retention/deletion controls; temporary runs use memory. No model is needed.

## Aqua Core Regression 08 — compare two project versions

Use normal local Chat with Search off. Attach
`tests/fixtures/regression/changes.json` and type `regression-review`,
or paste the manifest after `regression-review:`. Try
`regression-review: help` for a working example.

- Supply exactly `before` and `after`, each a complete small project manifest
  with `files` and optional `external` declarations. File paths are labels.
  Each snapshot supports 1–12 files, regular package ancestry, up to 48 import
  references, 36 recorded findings and 40 top-level public declarations.
  The entire pair must fit within 7,500 characters and bounded artifact sizes.
- Aqua inventories changed paths and separate source hashes, analyzes both
  snapshots, compares observed evidence, verifies the comparison and prepares
  a prioritized test plan. Separate snapshot analysis can run in parallel.
- Findings at identical mapped source lines are matched across shifts. A
  finding after an edited or moved line is an unmatched finding, not guaranteed
  new. An unmatched old finding is not guaranteed fixed. Removed and
  syntax-incomparable files are excluded from finding-match counts.
- Unique directly defined public functions/classes are compared by declaration
  presence and restricted shape. A signature shape covers parameter names,
  kinds, required/default presence, and function versus async function versus
  class. It does not check default expressions, annotations, class bases,
  method definitions, decorators, rebinding, or dynamic exported symbols.
- Track imports that become unresolved or uncertain even when the importing
  source is unchanged. Compare explicit graph edge pairs and observed
  potential cyclic groups. Triage downstream impact as the union of reverse
  reachability calculated separately in each snapshot. Do not merge the
  before/after graph into one invented version.
- A P0 compiler blocker is addressed before runtime checks in the plan, P1
  highlights declaration/defect/import concerns, P2 review and changed-file
  checks, P3 potential affected dependent integration checks. These are proposed
  priorities, not observed runtime failures. A clean static comparison does
  not prove equivalent behavior.
- Download the report in Chat or open Headquarters → Execution for the
  prioritized review list and downloadable comparison evidence JSON.

No source is executed, modified or read from disk, and there are no external
provider calls. Normal runs use existing local persistence; temporary runs
remain in memory. Example report and evidence are included in
`results/regression08`. Browser rendering remains to be verified.

## Aqua Core Behavior 09 — before/after acceptance tests

Open local Chat with Search off. Attach
`tests/fixtures/behavior/comparison.json` and type `behavior-review`, or
paste a JSON contract after `behavior-review:`. Type `behavior-review: help`
for the complete schema and a small working example.

Supply exactly `before`, `after` and `contracts`. Both snapshots use
the same explicit regular-package `files` and optional `external` format
as regression-review. A contract selects a unique submitted file path and a
function name, plus explicit `cases` with `args` and `expected` fields.
Use 1–6 contracts, 1–8 cases per contract and up to 24 cases total. Both
snapshots and all contracts must fit within 7,500 characters.

Each selected source file must consist of exactly one supported pure
function, with 1–3 plain positional arguments and bounded integer/Boolean
arithmetic, comparisons, assignments, conditional branches and restricted
range loops. Unsupported syntax, imports, arbitrary calls, I/O, recursion,
floats, arbitrary Python execution and package-level execution are outside
scope. Integer magnitude is capped at 10^12; range length, AST and
instruction counts are also bounded. Case arguments and expected values
are user-provided; no expected answer is inferred.

Aqua evaluates both versions in the bounded AST interpreter, then checks the
saved observations and evaluates each version independently via the custom
instruction-tape interpreter. It compares exact result types as well as
values. For each supplied case:

- Retained: pass before and after.
- Regressed: pass before, fail after.
- Improved: fail before, pass after.
- Still failing: fail before and after.
- Inconclusive: unsupported/missing source or target, arity mismatch,
  budget exhaustion or interpreter disagreement in either version.

A consistent computation error can count as a failing acceptance example
because no valid expected result was returned; budget stops never count as
conclusive failures. The candidate status reflects only the supplied
candidate examples; a passing candidate may have inconclusive before/after
classification if the old version was unsupported.

Use Inspect run or Headquarters → Execution to see version counts, actual
case results and specialist handoffs. Download the report or verified
behavior evidence JSON. The source and expected-value contract are linked
by digest; saved outcomes are checked against fresh evaluations. The
interpreters share parser validation and numeric bounds, so agreement is
not proof of arbitrary Python correctness. No files are read by path,
modified or deployed. No external model/provider is needed.

Example report and evidence are included under `results/behavior09`.
Previous static regression triage remains available as a separate workflow.

## Aqua Core Portfolio 10 — local quantitative portfolio analysis

Use normal local Chat with Search off. Attach
`tests/fixtures/portfolio/risk.json` and type `portfolio-risk`, or paste
JSON after `portfolio-risk:`. The `portfolio-risk: help` command contains a
working example.

Supply 2–6 unique asset labels, long-only percentage weights summing exactly
to 100%, and 3–60 equally spaced chronological rows of simple total returns
in percent (same asset-column order). Select frequency (annual, quarterly,
monthly, weekly or trading_daily), tail_pct (5, 10 or 20), a currency label
and positive hypothetical capital. Optionally supply up to eight simultaneous
one-period shock rows. Numeric values except tail_pct are quoted decimal
strings, at most six decimal places. Returns between -100% and +200% are
supported. Total contract length is bounded at 7,500 characters.

The four-step workflow validates the complete input, calculates sample
statistics using exact rational centered moments and compounding, verifies
with an independent Decimal raw-moment and wealth-path implementation, and
renders a report. The report provides:

- Periodic mean return and sample volatility (n-1 denominator).
- Illustrative annualized volatility with square-root-of-time scaling.
- Compounded sample return, wealth index, maximum drawdown and hypothetical
  ending capital.
- Sample asset mean/volatility, pairwise correlation and variance contribution.
  Correlations for constant series and contributions for zero portfolio
  variance are undefined. Variance contributions may be negative.
- Empirical signed loss-tail threshold and worst-k mean loss, using
  k = ceiling(n * tail_pct / 100). This explicitly defined sample statistic
  is not a future risk guarantee or a fitted expected-shortfall model.
- Weighted scenario return, hypothetical P/L and ending value for each shock.

Open Inspect run or Headquarters → Execution for the wealth-index graph and
risk evidence JSON. The JSON includes the entire canonical submitted input,
source SHA-256, metrics and check digests, so the computation is reproducible.
It contains the user-supplied return data; keep the export private as needed.

Assumes constant weights rebalanced before each period, chronological
equally spaced returns, no fees, taxes, external cash flows or execution
friction. Wealth remains zero after complete loss. Square-root volatility
scaling is illustrative under uncorrelated equal-variance periods.
Small samples, especially tails, can be unstable. Display precision is six
decimals; a small nonzero number may display as zero. Independent checks
agree within one last displayed unit. Source dates, asset returns and currency
labels are user assertions, not independently verified market data.
No live market retrieval, price forecasts, investment advice, order execution
or external model is used.

Reference learning links: NIST sample correlation and Investor.gov education
on allocation, diversification and rebalancing. Existing finance calculators
and statement workflows are preserved. The included synthetic sample and
its report are in tests/fixtures/portfolio and results/portfolio10.

### Core Valuation 11
Use `dcf-valuation: help` in local Chat to see the strict hypothetical FCFF contract, or attach `tests/fixtures/valuation/example.json` and type `dcf-valuation` with Search off. Four operations validate inputs, compute annual FCFF/terminal value, independently verify, and produce a report. Headquarters shows scenario values and a base sensitivity matrix, with downloadable source-bound JSON. No live prices, forecast validation or trading recommendations.

Connection resilience: authenticated observations retry at most twice following an interrupted response, with bounded timeout and backoff. A genuine forbidden response clears the matching session; a stale forbidden response cannot clear a newer one. Writes are not automatically replayed. After an ambiguous write, inspect saved runs before retrying. The launcher still binds to loopback only; opening 127.0.0.1 on another device does not connect to this computer. Physical iPhone/iPad browser and cross-device deployment remain untested. Do not expose this pilot over LAN or the internet.

### Core Forecast 12
Use `financial-forecast: help` in Chat, or attach `tests/fixtures/forecast/example.json` with Search off and type `financial-forecast`. Four local operations validate assumptions, model annual operating and financing cash, independently verify, and report. Supply explicit opening balances, annual revenue growth/margins, reinvestment, tax, debt service and a minimum cash buffer. Up to three scenarios and six years each. Headquarters displays annual results and can export full evidence JSON. FCFF sequences can be used as input to `dcf-valuation` after separately specifying rates, terminal assumptions, cash, debt and share count; no automatic substitution or invented inputs. This annual-endpoint educational model is not a complete three-statement model or prediction.

### Core Peers 13
Use `peer-comparison: help` in local Chat, or attach `tests/fixtures/peers/example.json` with Search off and type `peer-comparison`. Compare 2–6 common-only nonfinancial companies with aligned user-attested reporting and valuation dates, accounting basis, industry, currency and scale. Closing balance checks and strictly bounded ratios prevent invalid denominators from entering group medians. Market inputs may be wholly unavailable. Headquarters displays 17 metrics, valid counts, unweighted median and downloadable full evidence. No live quotes, FX conversion, company ranking or investing advice.

### Core Buyout 14
Use `leveraged-buyout: help` or attach `tests/fixtures/buyout/example.json` and type `leveraged-buyout` with Search off. Hypothetical cash-free debt-free acquisition sources and uses, one amortizing debt tranche, capped mandatory principal, optional excess cash sweep, exit multiple and fees, sponsor MOIC and single-terminal-flow annualized IRR plus base exit sensitivity. Up to three equal-horizon scenarios and six annual periods. Returns withheld after any modeled cash-buffer breach or nonpositive exit EBITDA; zero proceeds have undefined conventional IRR. Headquarters displays debt and cash schedules with complete downloadable source-bound evidence. Not a full deal execution, refinancing or lender covenant model.

### Core Merger 15
Use `merger-analysis: help` in local Chat, or attach `tests/fixtures/merger/valid-usd.json` with Search off and type `merger-analysis`. Match acquirer and target currency, scale, fiscal period and accounting basis. Explicit USD/EUR mismatch blocks preview and fails intake if submitted directly, with no calculations. Model cash/debt/stock consideration, new shares, offer premium, synergy contributions, recurring and first-year EPS and break-even net synergy. User-supplied assumptions only; no actual acquisition accounting or financing recommendation. Full downloadable evidence in desktop Headquarters. See PHYSICAL-DEVICE-CHECKLIST.md for desktop and mobile test steps and deployment restrictions.

### Core Device 16
100 registered callable operations. Run `release-check: run` in Chat to check the package inventory, independent asset hashing, registry alignment, and the M&A golden EPS/currency guard.
Run the entire operation-execution and authorization suite using `PYTHONPATH=core:tests python tests/operation_suite.py`; run `node tests/connection_test.js` for transport tests. OpenSSL is required for the ephemeral TLS test certificate.

The separate `core/device_serve.py` launcher is a private-network HTTPS pairing pilot, NOT public hosting. It requires an existing certificate trusted by both devices, a private IPv4 bind and the matching hostname. Read PHYSICAL-DEVICE-CHECKLIST.md. It uses single-use expiring codes and revocable in-memory per-device sessions. External models, API keys, web access, project tools and arbitrary source access are excluded. Desktop history is not shared. Keep the original desktop launcher unchanged and do not port-forward either launcher.

### Core Securities 17
108 operations. Two new workflows: `bond-valuation: help` and `options-pricing: help`. Attach the example JSON in tests/fixtures/securities/ or paste it after the command. Both models are hypothetical and use supplied assumptions, no live prices. Bad put-call parity or theoretical bounds block a quoted pair before model pricing. Bond settlement is a coupon date, with no credit/default model or embedded options; options are European only with continuous dividends.

Cross-device sync is opt-in: add `--sync` to the separate TLS device launcher. All paired devices are explicitly treated as the same owner and can read, stop and delete shared saved runs. The separate database under ~/.aqua-device-sync stores runs and hashed session identifiers; it is not encrypted by Aqua, so use synthetic data and OS disk protection. Cookie sessions survive reload and host restart at the same hostname/port up to the original 2-hour expiry; logout/revoke ends access, not saved-run retention. Temporary jobs are blocked rather than saved inadvertently. The Synced runs panel reads authoritative server records on opening or Refresh; chat transcripts, provider credentials, original attachments and desktop jobs are NOT synced. No public service, production security review or physical iOS testing.

References: https://www.optionseducation.org/advancedconcepts/black-scholes-formula ; https://www.optionseducation.org/advancedconcepts/put-call-parity ; https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html .

### Core Monte Carlo 18
112 operations. `monte-carlo: help` or attach tests/fixtures/securities/monte-carlo.json and type monte-carlo. Exact terminal risk-neutral GBM with antithetic sampling; seeded reproducibility, independent two-pass variance replay, call/put/payoff parity diagnostic relative to analytic Black–Scholes, standard errors and approximate confidence intervals. Uses 1,000–200,000 even-numbered paths with a bounded volatility horizon; no market forecasts. Model convergence is statistical, not guaranteed monotonic.

Encrypted sync: install `python -m pip install -r requirements-sync.txt`. The opt-in `--sync` launcher requires a host-only 16+ character passphrase, ideally a long randomly generated password or passphrase. Keep it safely; there is no password recovery. SQLite runs in memory; the entire serialized database, including records and hashed device sessions, is written as an authenticated AES-256-GCM encrypted snapshot (~/.aqua-device-sync/runs.aqdb), using scrypt (N=2^17, r=8, p=1), independent random 96-bit nonces and an authenticated version/salt header. Atomic ciphertext-only temporary file + fsync + rename, single-writer advisory lock, no plaintext SQLite journals, max 64 MiB. Requires Python 3.11+ with SQLite serialize/deserialize support; same-origin cookie session rules otherwise unchanged. Sensitive plaintext exists in process memory, potentially swap/core dumps, and device-side browser history; this is not a replacement for OS disk protection. Whole snapshots are not intended for large or multi-tenant production databases. Rollback to an older valid encrypted snapshot is not cryptographically prevented. No independent security audit.

Migration: stop old launcher, use existing trusted HTTPS settings with `--sync --migrate-sync` once. Refuses overwrite, active SQLite journals, invalid legacy file or incorrect passphrase. Reads old file read-only, verifies record counts and creates encrypted snapshot. The old plaintext runs.db stays unchanged for safe migration; verify then separately remove or secure original and any backups. New launches use encrypted file only. Do not distribute the passphrase or database together.

References: https://cryptography.io/en/latest/hazmat/primitives/aead/ ; https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html ; https://docs.python.org/3/library/sqlite3.html ; https://www.optionseducation.org/referencelibrary/faq/option-price-behavior .

### Core Market Risk 19
124 callable operations. `normal-risk: help`, `forward-valuation: help`, `swap-valuation: help`. Attach matching JSON in tests/fixtures/market-risk and type the command without colon. All three use four local operations (validate, calculate, independently check, report), no API calls. Normal risk uses constant-capital linear P&L, IID daily returns and explicit confidence and horizon; VaR and ES are signed loss amounts, not capped at zero. The single-curve swap uses supplied discount factors and regular payments at a reset date; equity forwards use continuous rates/yield, theoretical futures equivalence under deterministic rates only. No live pricing or regulatory capital certification. The encrypted sync runtime accepts these workflows and persists actual risk reports and events for paired devices. See INTELLIGENCE-CHECKPOINT-19.md.

### Core Portfolio Quant 20
140 callable operations. Use `correlated-mc: help`, `efficient-frontier: help`, `portfolio-attribution: help`, `portfolio-stress: help`. Attach matching JSON from tests/fixtures/portfolio-quant and type the command name. Correlated simulation uses a Cholesky factor of a strictly positive-definite correlation matrix for 2–6 assets, one-year jointly normal arithmetic returns (not geometric prices), reproducible 10,000–100,000 paths, covariance/correlation, empirical VaR and ES plus analytic benchmarks. Long-only frontier enumerates feasible active faces using exact rational covariance solves; independent first-order convex optimality certificates against simplex/target-return slice vertices check all output points. Euler contribution and stressed correlation/vol/mean regimes extend portfolio risk. No live data or model calls. Encrypted sync supports these operations; real hardware remains unverified.

### Core Portfolio Lab 21
160 callable operations. Use `gbm-simulation: help`, `ratio-optimizer: help`, `portfolio-backtest: help`, `capm-analysis: help`, `risk-parity: help`. Attach matching JSON from tests/fixtures/portfolio-lab and type command name. GBM simulates correlated geometric prices on a bounded time grid with analytic lognormal references and independent log-accumulator replay. Ratio optimizer searches a finite long-only weight grid; undefined zero-denominator candidates are excluded. Backtest uses strictly prior rolling observations and includes transaction costs against drifted allocations, separately reports baseline and two optimized strategies. CAPM is single-factor OLS on supplied excess returns. Risk parity uses positive risk budgets and independent Euler contribution validation. Full fixture output and CSV wealth are in results/portfolio-lab21. The sample is synthetic (12 monthly rows, 6 out-of-sample); not evidence of real-market performance.

## Core Validation Lab 22
180 operations. Five new four-step workflows: `walk-forward`, `backtest-bootstrap`, `multi-factor`, `bond-portfolio`, `drawdown-recovery`. Each supports help or the matching JSON in tests/fixtures/validation-lab. Results and CSVs in results/validation-lab22. Nested selection uses only earlier observations. Paired block-bootstrap intervals are exploratory, conditional on the fixed six-period realized series, not a reliable inference of real-market skill. Host TLS preflight: see PHYSICAL-DEVICE-CHECKLIST.md. Physical devices still unverified.

## Core Strategy Lab 23
200 operations. Five four-step workflows: `cost-optimizer`, `robust-covariance`, `threshold-rebalance`, `regime-diagnostics`, `strategy-compare`. Each supports help or matching JSON in tests/fixtures/strategy-lab. Cost-aware long-only grid objective uses sample mean less risk-aversion × sample variance (periodic percentage points squared) less estimated turnover fee, with hold-current candidate. Fixed-intensity diagonal covariance shrinkage reduces off-diagonal magnitude but does not guarantee positive definiteness or robust outlier estimates. Backtest compares five fixed rules on matching data and fees, first funded at benchmark weights. Regime labels use trailing data only; not forecasts. Results include full decision ledger and two synthetic datasets under 0/10/50 bps costs. No live market feeds, model calls or trades; synthetic tests do not establish live investment performance. Physical iOS remains untested.

## Checkpoint 25: public web discovery (opt-in)
This is separate from `web: topic`, which still uses Crossref publication metadata.
On the desktop backend, configure `AQUA_BRAVE_KEY` securely in the host environment
and launch with `python core/serve.py --web`. Confirm account terms and potential
charges before use. No key is stored in browser JS. Type `public-web: solar panels`
in Chat (Search may be off; the explicit prefix selects this route). The ordinary
Search toggle still defaults to Crossref. Review the exact query and destination
and choose Allow once. This enables one fixed Brave Search API request only.
The result is a bounded collection of human-facing search snippets and links,
not a verified factual answer. No full page fetch, no automatic model synthesis,
no previous chats or attached files, no fallback or automatic retry. Public
HTTPS link filtering is syntactic: links are not checked for safety or truth.
Links with queries, fragments, explicit ports and IP literals are excluded;
this may omit relevant sources. The paired-device backend remains local-only.
Live provider access has not been tested. Brave may charge; no free tier is
assumed. See https://api-dashboard.search.brave.com/documentation/services/web-search.

## Checkpoint 26: static engineering analysis
Use `code-review:` with Python source, `project-review:` with a submitted
manifest, or `regression-review:` with before/after manifests. These now
flag simple path-dependent uninitialized local reads, constant literal sequence
index bounds, and calls on non-callable literals. This analysis is intentionally
limited; it is not a type checker or security audit and never executes submitted
source. See INTELLIGENCE-CHECKPOINT-26.md for coverage and limits.

## Checkpoint 27: grounded document context
Document searches now select exact matching excerpts and nearby complementary
lines on the same physical PDF page, including bounded numeric continuations
after a matching colon label. Results are evidence, not a generated answer.
The workflow verifies exact spans and regenerates its selected excerpts.
The text-only, 8,000-character request limit, OCR limitations and physical
page numbering are unchanged. See INTELLIGENCE-CHECKPOINT-27.md.

## Checkpoint 28: local numeric claim review
Use `claim-review: help` to view a sample evidence manifest, then supply
structured JSON via Chat or a JSON attachment with Search off. Aqua verifies
the exact selected source rows and compares compatible entity/metric/date/unit
values, reporting agreement, contradiction, conflicting evidence or unsupported.
This compares supplied evidence only, not factual truth or publisher trust.
See INTELLIGENCE-CHECKPOINT-28.md.

## Checkpoint 29: explicit equivalent units
Claim review now handles exact same-currency and count scales (e.g.
USD_million, USD_thousand and USD) plus percent/bps/ratio_fraction.
Currency exchange is deliberately unsupported and arbitrary abbreviations
are not inferred. Original quotes and both the claim and source normalized
values are displayed. Try tests/fixtures/claims/scales.json.
See INTELLIGENCE-CHECKPOINT-29.md.

## Checkpoint 30: static call-shape regression
Regression review now reports examples of previously valid Python call shapes
rejected by a revised public function signature. It does not execute supplied
source or certify semantic compatibility. See INTELLIGENCE-CHECKPOINT-30.md.

## Checkpoint 31: unchanged caller risks
Regression review now checks supported, unchanged module-level calls against
revised public function signatures and identifies potential caller regressions
with source anchors and focused test suggestions. No submitted code executes.
Try tests/fixtures/regression/callers.json; see INTELLIGENCE-CHECKPOINT-31.md.

## Checkpoint 32: combined repair assessment
Behavior review combines supplied behavioral cases with static project
regression signals and reports a separate conservative repair assessment.
Passing examples alone cannot override uncovered changes or static risk.
Try tests/fixtures/behavior/repair-gate.json; see INTELLIGENCE-CHECKPOINT-32.md.

## Checkpoint 33: adversarial repair evidence
Code repair now supports optional explicit finite-grid properties and
unlabeled examples distinguishing ambiguous one-token candidates. Property
failure blocks a patch; candidate predictions are not expected outputs.
See INTELLIGENCE-CHECKPOINT-33.md and the repair-property-reject.json fixture.

## Checkpoint 34: reporting context
Numeric claim review can now require explicit period start, scope, basis
and actual/forecast/estimate/target status in the source row before comparing
values. Qualified and unqualified evidence is not combined. Try
tests/fixtures/claims/qualified-context.json and see INTELLIGENCE-CHECKPOINT-34.md.

## Checkpoint 35: document retrieval proximity
Document excerpt selection now prefers tight visible query-term clusters,
reduces repeated snippets competing for the same evidence budget, and
preserves short numeric search terms. Exact source spans and physical page
boundaries remain enforced. Targeted fixture comparison (not a general
PDF benchmark): 14/48 to 48/48. See INTELLIGENCE-CHECKPOINT-35.md.

## Checkpoint 36: source excerpt coverage
Document reports distinguish partial, distributed and contiguous lexical
matches, disclose missing and unselected query tokens, and validate the
final summary and selected excerpts against original input. Token coverage
is not a synthesized answer or proof of factual support. See
INTELLIGENCE-CHECKPOINT-36.md.

## Checkpoint 37: research record integrity
Public discovery discloses discarded and duplicate rows and does not equate
distinct snippets or hostnames with independent evidence. Crossref validates
all saved records before bounded DOI lookups and excludes conflicting metadata.
The two routes remain discovery only; see INTELLIGENCE-CHECKPOINT-37.md.

## Checkpoint 38: nested expression caller regression analysis
Static caller review now observes supported nested module-level expression
calls and accounts for bare annotations versus actual rebinding. The repair
gate flags these newly visible caller risks. This is bounded lexical triage,
not dynamic execution or whole-project correctness. See
INTELLIGENCE-CHECKPOINT-38.md.

## Checkpoint 39: disjoint source excerpts
Document retrieval can now select multiple nonoverlapping excerpts on a
long physical source line within the existing budget. Contiguous coverage
requires adjacent visible spans without hidden gaps. See
INTELLIGENCE-CHECKPOINT-39.md for the controlled comparison and limits.

## Checkpoint 40: supplied-source selection bias
Numeric claim review retains the selected-quote result and separately
audits every valid structured row in the supplied text. Reports flag hidden
disagreement, show bounded exact alternate quotes, and disclose repeated
quotes and unstructured/invalid rows. This is not free-text fact checking.
See INTELLIGENCE-CHECKPOINT-40.md.

## Checkpoint 41: connection recovery
Shared-mode pairings have unique local session markers, concurrent Chat
connection prompts are coalesced, and temporary server failures retry
read-only observations without replaying commands. Real loopback HTTPS
tests cover split-span document sync and host restart. Physical iPad and
browser emulation are not verified. See INTELLIGENCE-CHECKPOINT-41.md and
PHYSICAL-DEVICE-CHECKLIST.md.

## Checkpoint 42: Gemini and Groq adapter readiness
Groq accepts bounded namespaced model IDs and uses max_completion_tokens
with tool_choice disabled. Both providers validate final text and completion
status; Gemini joins non-thought parts. No real provider calls were made.
See INTELLIGENCE-CHECKPOINT-42.md.

## Checkpoint 43: literal argument unpacking
Regression review recognizes statically countable list/tuple spreads and
string-keyed dictionary spreads. Unknown expansions still abstain.
The repair gate flags newly exposed incompatible callers; see
INTELLIGENCE-CHECKPOINT-43.md for measured fixture results and limits.

## Checkpoint 44: research title coverage
Crossref titles must meet a bounded lexical coverage threshold, also
checked before DOI lookups. Reports disclose matched/missing words and
do not claim semantic relevance or verified article findings.
See INTELLIGENCE-CHECKPOINT-44.md.

## Checkpoint 45: shared page binding
Encrypted HTTPS sync now requires a matching page binding for commands.
A fresh page bootstraps with authenticated health; re-pair replaces the
previous cookie session and stale tabs cannot dispatch commands using
a replacement cookie. See INTELLIGENCE-CHECKPOINT-45.md.

## Checkpoint 46: document excerpt budget
A bounded subset search recovers additional visible document terms when
the greedy excerpt selection misses a better combination. It keeps the
same excerpt budget and exact source verification and retains the
original selection unless a strict token superset is found.
See INTELLIGENCE-CHECKPOINT-46.md.

## Checkpoint 47: alias-aware regression review
Static Python regression review follows simple known lexical assignment
aliases, including direct module attributes, without executing user code.
See INTELLIGENCE-CHECKPOINT-47.md for benchmark and limitations.

## Checkpoint 48: public-search lexical discovery ranking
The public-web report ranks visible title/snippet topic coverage,
retains weak matches, shows provider position and missing terms, and
flags repeated normalized snippets. No additional calls or page
fetching. See INTELLIGENCE-CHECKPOINT-48.md.

## Checkpoint 49: physical-page evidence audit
Document reports distinguish full-query physical pages from pages
actually represented by verified excerpts and attribute visible tokens
to each excerpt. Page co-occurrence is not semantic entailment.
See INTELLIGENCE-CHECKPOINT-49.md.

## Checkpoint 50: explicit re-export caller review
Static Python regression review follows up to six public lexical
re-export edges to a direct declaration, with bounded cycle rejection.
See INTELLIGENCE-CHECKPOINT-50.md.
