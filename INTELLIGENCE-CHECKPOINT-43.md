# Checkpoint 43 — literal argument unpacking in engineering review
December 15, 2026

208 callable operations retained. The regression-review workflow now
counts explicit list and tuple expansions, including nested literal
expansions, and extracts keys from explicit string-keyed dictionaries.
It recognizes empty expansions, and distinguishes repeated keys within
a dictionary (overwrite) from duplicate keywords across call arguments
(invalid). Unknown spreads, non-string keys, unpacked sets, variable
arguments and dynamic dictionaries are still skipped. It never evaluates
submitted argument values or executes submitted functions.

The existing exact cross-version call matching and repair-risk gate use
the expanded shape. This is bounded static lexical evidence, not proof
of reachability or safe execution. Function bodies, lazy expressions,
side effects and dynamic bindings remain outside the supported model.

Controlled comparison against checkpoint 42 using 24 fixed combinations
of positional and keyword spreads for a signature change:
- matched calls: 0 -> 24 of 24
- true caller regressions detected: 0 -> 5 of 5
- false positive caller regressions: 0 -> 0 (19 non-regression cases)

Seven added test methods include 72 trusted Python signature-binding
comparisons, the full 24-case end-to-end oracle, unknown spreads,
duplicates, shifted/edited calls, runtime dispatch and repair gate.
The benchmark is a narrow known-fixture test, not general coding
intelligence or model performance. No external inference, live provider
credentials, physical iPad test, autonomous workforce or model training.
Older interrupted regression or repair reviews may require restarting.
