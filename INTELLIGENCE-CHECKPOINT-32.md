# Checkpoint 32 — combined repair assessment

The 208-operation runtime is unchanged. Existing behavior-review now
combines two independent restricted function evaluators with the static
project regression review and reports a separate repair assessment:
- reject supplied case failure;
- review static risk;
- inconclusive evaluation or unavailable static check;
- review uncovered changes or altered external declarations;
- no reproduced fix;
- improvement on supplied cases.

Static triage flags potential defects, changed declarations, imports,
cycles and unchanged caller regressions, not proved runtime failures.
A passing behavior suite cannot override a static risk or incomplete
assessment. Changed files without supplied contracts are displayed.
The final result is recomputed from submitted snapshots and evidence,
including the new assessment, rather than trusting an altered decision.
Six new tests cover the decision branches, runtime and artifact tampering.
The static summary shows at most six example risks; use regression-review
for full supported static detail. Previous saved results remain readable;
older interrupted behavior-review runs may need a restart.

Try tests/fixtures/behavior/repair-gate.json: both candidate behavioral
examples pass, but the changed util signature breaks an unchanged caller,
so the assessment is REVIEW STATIC RISK. A clean, covered arithmetic fix
with a reproduced baseline failure instead reports improvement on supplied
cases.

No automatic source edits, arbitrary code execution, deployment approval,
provider inference or model-weight changes. Static review and the two
restricted interpreters cannot establish general correctness. No live
Gemini/Groq calls or physical iPad test were performed.
