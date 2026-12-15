# Aqua Core Engineering 06 — 2026-12-14

This checkpoint continues the actual Evidence 05 application. It preserves the
12 departments and 635 reference listings, advances the runtime to 57 registered
operations, and expands the original educational notes to 155 (75 finance).
These are callable operations and reference entries, not 635 deployed agents.

## New engineering functionality

- Static Python scanner: bounded input, token, node and nesting sizes;
  compilation without execution; source digest and precise line/column
  findings for ten targeted rule patterns plus syntax checks. Includes mutable
  defaults, unreachable statements, bare catches, swallowed exceptions,
  return in finally, literal zero division, duplicate dict keys, assertion
  warnings, dynamic execution and literal identity comparison.
- Three real review steps: scanner, reproducibility check and report. The
  reproducibility check reruns the same scanner; it does not prove semantic
  correctness or security. User source is not executed.
- Five real repair steps: input validation, baseline, bounded candidate
  search, separate evaluation and final report. Narrow pure Python subset
  with one function and 1–3 integer/Boolean arguments; local assignments,
  arithmetic, comparisons, branches and constrained range loops. Resource
  limits apply to source shape, numeric magnitude, loops and steps.
- Candidate selection examines up to 96 single-token alternatives. Require
  one training-example-passing candidate; leave ambiguity unresolved.
  Held-out results must match provided expectations and agree between a
  recursive AST interpreter and separately implemented stack evaluator.
  Up to eight unlabeled probes check agreement only.
- Accepted repair outputs a unified diff and downloadable candidate source;
  submitted or project files are never edited. No inference requests.
- Both workflows integrate with the existing Chat, stored execution
  records and Headquarters handoffs; use Search off and normal Chat.

## Verification

62 unittest methods passed, including nine new engineering methods.
These include exact static findings, syntax failures, non-execution,
real accepted patches, ambiguity, held-out rejection, unchanged valid
baseline, tampering, forbidden syntax, bounded inputs, authenticated HTTP
and 200 randomized comparisons of both restricted evaluators against
owned Python oracles. See results/engineering06/tests.log.
Eight original computing notes were added with source links.

Reference documentation:
- https://docs.python.org/3.12/library/ast.html
- https://docs.python.org/3.12/tutorial/controlflow.html
- https://docs.python.org/3.12/reference/compound_stmts.html

## Limits

This is a small local tool-based capability increase, not a general coding
agent and not model-weight training. A passing patch is only supported by
the specified examples. No production security assurance, live provider
calls, paid services, or browser/device rendering verification. Existing
local storage and runtime limitations remain. Next: multi-file engineering
analysis, source-aware dependencies and diagnostics.
