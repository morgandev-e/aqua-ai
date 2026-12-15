# Checkpoint 34 — reporting-context-aware numeric evidence

Existing 208-operation runtime retained. The claim-review workflow now
accepts explicit optional context on the claim and exact source rows.
The four fields are period_start (ISO date no later than the end date,
or "instant" for point-in-time measures), scope, basis, and status
(actual, forecast, estimate or target). These are exact user/source labels,
not inferred classifications. A nine-field source row extends the original
five fields in this order: period_start | scope | basis | status.

Qualified claim/source rows compare only when every contextual field and
the existing entity, metric, date and normalized unit match. Mixing qualified
and unqualified rows is non-comparable. Legacy five-field claims and rows
remain supported but the report explicitly states that their comparison
does not establish reporting context. Unit conversions remain exact,
same-currency only. No context is inferred from a publisher, surrounding
prose or a matching figure.

The independent Fraction-based verifier reconstructs context from the original
source columns and validates provenance, dimensions and comparison output.
The final report reruns that verifier; an altered artifact and recomputed
digest cannot manufacture apparent agreement. No external source authentication,
natural-language fact extraction or source credibility proof is claimed.

Seven new tests cover mismatched context with matching numbers, qualified/
unqualified records, scaled units, 32 independent oracle combinations,
validation and provenance tampering, and successful network-denied runtime
dispatch. All 25 focused tests passed. Try
tests/fixtures/claims/qualified-context.json with claim-review and Search
off; expect one match and four non-comparable rows. These are synthetic data.

No model/provider calls, model weights, external data, automatic editing,
or physical iPad validation in this checkpoint. Exact input labels are
required; legacy results must not be treated as full-context evidence.
