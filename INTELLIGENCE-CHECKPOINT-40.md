# Checkpoint 40 — supplied-source selection bias and disagreement audit

208 callable operations retained. Numeric claim review distinguishes the
selected-quote classification from a separate audit of every valid
structured row in the supplied source text. The selected status remains
backward compatible in the result; the report labels both statuses at the
top and warns when they differ. This helps identify omitted matching or
conflicting rows in the supplied text. All comparable normalized values are
counted; multiple distinct values warn of source disagreement even when
none matches the claim. No inference from arbitrary prose is attempted.

The audit uses exact dimensions, explicitly known unit scales and exact
context qualifiers. Incomparable, invalid structured and unstructured
lines are counted separately. A valid row is a complete line in the
existing five/nine-field format and within the 240-character quote budget.
Up to six alternate comparable rows are shown, differing rows first, with
source identifier, exact line, source-relative character offset, quote and
normalized value; additional samples are counted but not printed. Distinct
selected quotes and distinct comparable quote counts are not evidence of
publisher independence. Repeated source labels/text do not establish
corroboration.

The report verifier recomputes the audit with rational arithmetic after
verifying original input, row identities and selected quote provenance.
Both implementations share the strict parser and unit vocabulary. Older
interrupted claim runs may need restart because artifacts changed.

## Controlled synthetic comparison
Seed 40040, 36 cases, explicit unit-scale alternate rows. Expected outcome
is the classification across both supplied rows, not just the selected one.
24 cases deliberately hide an opposite value; 12 same-value controls.

- Selected-only classification vs full supplied rows: 12/36.
- New full supplied structured-row audit: 36/36.
- Seven new test methods; 32 focused claim tests pass.

This is a local structured-data test, not real-world claim verification,
publisher authentication, full-text natural-language research, or proof
of source truth. No external web/model calls, model training, or physical
iPad tests.
