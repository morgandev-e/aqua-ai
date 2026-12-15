# Checkpoint 28 — structured research claim verification
Five new callable operations: claim_intake, claim_extract, claim_compare,
claim_verify, claim_report. Total 208. These are deterministic operations,
not five independent language models.

## Use in Chat
Type `claim-review: help` for the synthetic template; paste the JSON
after `claim-review:` or attach a JSON document and type `claim-review`
with Search off. Each submitted record includes a source ID, declared
publisher, bounded local text and exactly one complete selected quote line.
The claim and each quote explicitly state entity, metric, date, unit and
decimal value; no ambiguous natural-language parsing is attempted.

The workflow validates the schema, checks exact unique quote matches,
extracts source line/character offset and text/quote SHA-256 digests,
compares the explicit dimensions and exact Decimal values, independently
reconstructs the row positions and expected status using a value set,
and reports the verified artifact. There are four statuses:
consistent (matching comparable records only), contradicted (different
comparable records only), conflicting (both), unsupported (no comparable
records). All describe the selected supplied evidence, not real-world truth.
Different dates, units, metrics or entities remain non-comparable rather
than being mistaken for conflicts. No automatic conversions. Repeated
full source text is identified even under different publisher labels.
Distinct text or publisher labels do not imply independent corroboration.

Limits: 1–6 records, max 1,000 chars of text each, 240 chars of quote,
7,500-char manifest. Strict JSON rejects duplicate keys, missing or extra
fields, malformed numbers, invalid dates, repeated IDs, and ambiguous or
partial quote matches. The local workflow never contacts a provider,
does not read the evidence vault automatically, does not authenticate
publishers or assess credibility, and cannot determine truth from
arbitrary prose. No source fetching, model training or new dependencies.
The public web route remains discovery-only and requires separately
authorized account credentials before live testing.

## Verification
Nine targeted test methods include all statuses, mismatched dimensions,
decimal precision, duplicate text, exact quote integrity, malformed
contracts, modified offsets/digests/fields/results, actual runtime and
help route, plus a separate 27-case Cartesian classification experiment
(three sources each matching, different, or different unit). All 27
matched the expected status from the finite oracle. No external calls.
This is a synthetic classification test, not a general fact-checking
benchmark. Other team's four workstreams remain untouched.

Try the included tests/fixtures/claims/conflicting.json with Search off.
Expected status: CONFLICTING; Example Co reported USD 125 and USD 120
in two synthetic selected records for the same metric/date/unit.

## Registry scaling correction
The first complete regression run exposed a real output-budget failure:
the operation listing exceeded 15,000 characters after adding the five
integrated operations. Changed the all-operations listing to compact
department-grouped IDs, retaining scoped role-name listings and detailed
individual contracts. Added a tenth targeted test requiring every registered
ID to appear exactly once beneath the output limit. The previous archive
was not delivered.
