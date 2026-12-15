# Checkpoint 50 — explicit re-export aware Python regression review

208 callable operations retained. Static caller regression analysis
now follows explicit public final lexical imported bindings through
up to six forwarding edges to a unique direct undecorated function.
This includes simple imported aliases, aliases assigned from known
module attributes, multi-hop forwarding and package initializers.
The final target declaration identity remains the comparison key,
rather than treating a relay as an independently defined function.
Resolution stops for repeated edge keys, exhausted depth, unknown
or shadowed names, conditional rebinding, wildcard imports, private
relay names and overwritten public declarations. Existing call
shape matching, source mapping, verification and repair gate apply.

Controlled test benchmark against frozen checkpoint 49: 24 cases
(four forwarding patterns and six call shapes). Fixed trusted
Python fixture calls serve as the binding oracle. Baseline 0/24
matched and 0/12 breaking callers detected; new 24/24 matched and
12/12 detected, 0/12 false positives. Seven new tests cover oracle,
relative package export, unknowns and cycles, depth cap, changed
target, repaired/shifted callers, tampered artifact, runtime and gate.

This is a bounded lexical approximation; actual import initialization
order, implicit submodule attributes, dynamic exports, monkeypatching,
circular-import timing, runtime side effects, and function bodies
are not modeled. A non-cyclic reference chain does not prove that
imports execute successfully. These synthetic tests are not general
coding ability or real-project performance. No user code executed
by the analyzer. No network calls, live API tests, physical iPad
test or model training. Interrupted older regression runs may need
restart because derived artifacts can change.

Checkpoint 49 was restored byte-for-byte for its changed implementation and test files after a workspace rollback was detected. Both checkpoint suites are included.
