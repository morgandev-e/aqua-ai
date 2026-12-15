# Checkpoint 47 — static alias-aware Python regression review
December 15, 2026

208 callable operations retained. The static review now preserves known
lexical references through direct simple and annotated assignment, chained
assignment, module aliases and a direct attribute of a known module.
Assignment RHS is resolved before targets are overwritten. Direct function
exports remain uniquely declared, undecorated functions whose names still
match their binding; renamed or overwritten exports are not inferred.
The existing identical-call comparison, literal unpacking support,
signature binding checker and repair gate consume these resolved references.

Controlled comparison with checkpoint 46: 36 fixed cases (six assignment
alias patterns and six call shapes), with actual Python calls on trusted
fixture functions as the oracle. Old: 0/36 matched, 0/18 breaking callers
identified. New: 36/36 matched, 18/18 breaking callers identified, 0/18
false positives. Eight added tests cover the matrix, baseline, shadowing,
shifts, changed call/target, direct local aliases and overwritten exports,
tamper detection, runtime dispatch and repair-gate integration.

No submitted code is executed. This is a bounded lexical approximation:
dynamic bindings, attribute mutation, imports with side effects, function
bodies, re-export chains, branch-dependent aliases and arbitrary values
are not modeled. The existing model can miss or misclassify actual
runtime behavior; validate findings with isolated tests before repair.
This deliberately constructed development benchmark is not a general
software engineering or model intelligence benchmark. Existing interrupted
regression runs may need restarting due to changed derived artifacts.
No live provider calls, physical iPad testing, or training.
