# Checkpoint 38 — nested expression caller regression analysis

208 callable operations retained. The regression reviewer now identifies
supported module-level calls nested in other calls, arithmetic, collection
literals, subscripts, attributes and formatted strings. The matching step
still requires the same structural call, unchanged mapped line, column and
target, valid previous argument shape and an incompatible new signature.
A bare module variable annotation does not by itself rebind a function;
assignment annotations do, and annotation assignment expressions clear
uncertain bindings. The repair assessment now includes nested caller risk
even when a separately supplied behavioral contract passes.

This is lexical triage, never execution or complete Python coverage.
Function bodies, comprehensions, lambdas, comparisons, Boolean short
circuiting, conditional expressions, argument unpacking, named expressions
and dynamic binding resolution remain outside supported call-site matching
as applicable. A tree containing an assignment expression is conservatively
skipped. Calls within supported expression trees can still encounter runtime
side effects, exceptions or unreachable paths. Counts do not claim coverage
of all syntactic calls. No submitted source executes in CPython. Oracle
tests execute only fixed trusted fixture strings. Interrupted old regression
or repair workflows may need to restart because observations can change.

Five additional test methods cover nested call locations and matching,
unsupported scopes/conditional contexts, plain annotation and shadowing
(including walrus), trusted execution comparisons and shifted lines,
and repair gate escalation. No live external model or web requests and
no physical device validation; no model weights changed.
