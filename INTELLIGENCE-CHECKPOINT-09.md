# Aqua Core Behavior 09 — 2026-12-14

Continues Core Regression 08. 73 registered operation contracts, 173 original
educational cards (75 finance), 12 departments, 635 preserved catalog and
reference listings. Catalog reference candidates are not automatically
activated agents.

## Working upgrade

- New local-only behavior-review command and JSON attachment route.
- Validated before/after project snapshots and explicit user-owned acceptance
  examples for 1–6 selected single-function files. One to eight test cases
  per contract, up to 24 cases total. No generated expected answers.
- Five real operations: intake, baseline interpreter, candidate interpreter,
  independent verifier and report. Baseline and candidate can run in parallel
  on the existing two-worker local scheduler.
- Reuse the restricted AST and separate instruction-tape evaluators from
  Engineering 06. Neither executes arbitrary submitted Python. Verify
  preserved AST results before obtaining VM results from both versions.
- Compare expected and observed types as well as values; distinguish
  retained pass, regressed, improved, still failing and inconclusive.
  Missing files, mismatched function names/arity, unsupported source,
  resource limits and evaluator disagreement do not produce conclusive passes
  or regressions. Consistent undefined computation errors can fail a case.
- Source and case hashes, per-case observations, explicit result states,
  separate baseline/candidate counts, and candidate-case status. Reports
  revalidate the verified evidence before rendering. Chat report and
  Execution evidence JSON downloads, plus a readable status summary.
- Six knowledge cards about acceptance contracts, typed results, evaluation
  independence, regression classifications, budgets and finite coverage.

## Verified tests

89 automated unittest methods pass, including ten new behavioral methods.
The eight-case synthetic demonstration observes 2 retained passes,
2 regressions, 1 improvement, 1 persistent failure and 2 inconclusive
comparisons. The fixtures include both output-type mismatch and an
unsupported/missing file, division by zero, and loop-budget rejection.
240 seeded randomized supplied cases compare outputs of restricted
interpreters against independently written arithmetic, comparison and
summation oracles. Test the full 24-case bound, tampered contract/observations,
deliberate evaluator disagreement, invalid inputs, unsupported source,
no source-side writes, and authenticated HTTP with outbound requests
prohibited. All previous 120 snapshot-pair, 160 graph and 200 interpreter
oracle cases and knowledge/finance tests remain.

See results/behavior09/tests.log, example-report.txt, example-evidence.json.

## Limits and next step

No general Python execution, broader runtime or integration equivalence,
multimodal training, external inference, paid API use, model-weight training,
source modification or deployment. The restricted interpreters share
validation and numeric bounds. Browser/device rendering remains unverified;
JavaScript syntax is checked. Passing supplied cases is not approval to
deploy or a guarantee about other inputs.

Next: expand explicit quantitative-research capabilities, including
versioned scenario assumptions, sensitivity and reproducible risk
calculation, before any external integration.
