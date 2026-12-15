# Checkpoint 33 — adversarial repair evidence

208 callable operations retained, extending the existing local code-repair
workflow. It still searches one-token edits against visible tests and uses
held-out cases only for verification, never for selecting a winner.

Optional user-defined properties: commutative (two arguments), odd, even,
nondecreasing (one argument). The two existing restricted evaluators check
typed results on a fixed integer grid -3..3. A failed property blocks the
patch even when every supplied example passes. Undefined computations fail
the declared finite-domain requirement, while resource-budget exhaustion or
evaluator disagreement is inconclusive. Odd and nondecreasing require integer
outputs. No property is inferred or claimed to hold outside the finite grid.

Ambiguous candidates remain unselected. Aqua tests up to 32 unlabeled
argument tuples around visible examples and source literals/on a small
integer grid; supplied example inputs (including held-out inputs) are excluded.
It reports up to 3 discriminating inputs with counts of agreeing candidate
predictions and unresolved candidates. These are suggestions for further
human-labeled examples, not invented expected outputs. Equivalent candidates
may have no distinguishing sample. Output groups are capped at six per input.

The report step now recomputes evidence from the original contract, including
the property and ambiguity checks, so an altered saved patch cannot be
displayed as accepted. Typed serialized comparisons avoid bool/int coercion.
Seven new automated tests cover valid/rejected/inconclusive properties,
candidate discrimination, validation and tampering, and runtime dispatch.
The verifier and report recomputation share the same algorithms; the two
restricted evaluators are separate implementations sharing the same parser.

Try code-repair with tests/fixtures/engineering/repair-add.json and add
"properties":["commutative"] to the request JSON. Or try the new fixture
repair-property-reject.json for a subtraction candidate which passes all
supplied examples but violates commutativity.

No arbitrary Python execution, live provider inference, automatic source
edits or model-weight training. Existing saved results remain readable;
interrupted older repair runs may need restarting. No live Gemini/Groq or
physical iPad validation was performed.
