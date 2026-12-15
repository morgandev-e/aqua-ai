# Checkpoint 30 — public Python call compatibility

208 callable operations retained. The existing regression-review workflow now
produces concrete examples of positional/keyword call shapes that the old
top-level public function signature accepts and the new one rejects. Checks
cover positional-only and keyword-only parameters, defaults (presence only),
variadic arguments, duplicate bindings, removed keywords and new required
parameters. Async/sync changes are reported separately.

The checker operates on parsed signatures, never executes supplied source,
and reports at most two witnesses per changed uniquely named function.
No rejected shape found is not a guarantee of behavioral compatibility:
decorators, annotations, classes, dynamic bindings, argument values and
default expression semantics are outside scope. Older interrupted regression
runs may require restarting because the comparison artifact changed.

Validation: 18 trusted fixture signatures, 5,760 actual Python binding
checks, 324 ordered old/new pairs against an exhaustive fixture call grid,
runtime workflow and tampered artifact rejection. All 13 focused tests
(including prior regression tests) passed. No external inference, model
training, physical hardware or changes to the other team's responsibilities.

Try regression-review: followed by a JSON snapshot pair, e.g.
{"before":{"files":{"a.py":"def quote(price, tax=0): return price+tax"}},"after":{"files":{"a.py":"def quote(price, *, tax): return price+tax"}}}
