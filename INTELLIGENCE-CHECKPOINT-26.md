# Checkpoint 26 — static program analysis
Focus: software engineering intelligence. Same 203 callable operations;
existing single-file review, project review, and regression review now share
four additional static finding rules.

- `local_before_assignment` and `local_maybe_unassigned`: compute must/may
  assignment sets across simple function suites. Parameters start bound; a local
  annotation without a value does not initialize it; augmented assignment reads
  its target before writing; branch merges intersect guaranteed bindings and
  union possible bindings. Return/raise terminate a syntactic path. Constant
  branches and straightforward constant boolean short-circuits are pruned.
- `literal_index_bounds`: constant integer indexes into literal lists, tuples,
  strings, and bytes, with negative index semantics. Starred literal sequences
  and slices are not flagged by this rule.
- `literal_noncallable`: calls on literal non-callable values, including literal
  lists, dictionaries, numbers and strings. Defects are conditional on the
  statement actually executing.
- Analysis never executes submitted code, imports, functions, or subprocesses.
  The verifier recomputes the source digest, rule IDs and positions; this is
  reproducibility checking, not an independent general program verifier.
- Eligibility intentionally abstains from loops, try/except, imports, complex
  assignment targets, closures/comprehensions, dynamic scope, deletes and other
  unsupported forms. Function-local variable checks are conservative risk
  signals, not a feasibility solver; repeated correlated conditions can yield
  false positives. Unresolved global names and general type errors are not
  covered. The existing analyzer still scans other supported syntactic rules.

## Experiments
Nine new test methods cover control flow, supported and unsupported syntax,
literal bounds/negative indices, noncallable literals, actual runtime review,
tampering, and propagation into the existing regression workflow.
Generated 32 owned two-branch functions (64 input outcomes) from a fixed set of
assignment, no-op, early-return and raise branches, with or without initial
assignment. Executed only these owned fixture functions in the test harness
to compare actual UnboundLocalError outcomes against static local-binding
findings; all 32 agree. NameError for absent global binding is explicitly
outside the local-binding rule. No user-provided code executed.
Existing project and regression tests continue to use these new findings.
No provider calls, no model weights changed, no external packages installed.

## Scope and next
Physical iPad, live Gemini/Groq and live Brave remain pending external access.
Next: expand document retrieval/grounded answer checks, verify research
evidence, and deepen engineering behavior validation. Other team's iPhone,
OpenRouter, autonomous workforce and model training workstreams unchanged.
