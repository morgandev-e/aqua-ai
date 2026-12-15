# Checkpoint 31 — affected caller regression intelligence

208 callable operations retained. Existing regression-review reports now
match supported unchanged module-level calls against changed declarations.
Direct function calls, explicit import aliases and simple module attributes
are tracked lexically in both submitted manifests. Relative imports are
supported for regular submitted packages. The call expression must have
the same structural AST, unchanged first-line mapping and column, and
a consistent target. Added/repaired calls and already-invalid calls are
not labeled as regressions. Potential affected callers are prioritized in
the proposed test plan, with source line, column, target and failure reason.

This is not runtime symbol resolution. Unresolved, decorated, repeated,
rebound or unsupported bindings, dynamic control flow and argument
unpacking can prevent a match. Nested calls and methods are outside
the supported scan. Counts describe only simple module-level candidate
sites; no claim of complete project coverage. Side effects and monkeypatches
can alter real bindings. Call findings are capped at 24; a larger request
fails explicitly. Interrupted older regression artifacts may require rerun.

Try tests/fixtures/regression/callers.json via regression-review with Search
off. Expected: two potential caller regressions and one compatible call.
Seven new automated tests cover lexical aliases, relative packages,
shifted lines, repaired/preexisting/new calls, uncertain binding abstentions,
changed targets, four trusted CPython call outcomes, runtime dispatch
and tampered-artifact rejection. No untrusted source was executed.
No paid or live provider calls or physical iPad tests were performed.
