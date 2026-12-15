# Checkpoint 29 — exact unit-aware numeric evidence comparison
Same 208 callable operations, enhanced claim-review workflow from checkpoint 28.

## What changed
An explicit finite vocabulary enables same-denomination scale equivalence.
USD, EUR, GBP, CAD, AUD, JPY, CHF, CNY, and count support the base unit
and suffixes _thousand, _million, _billion. Percentage representations
%, percent, bps, basis_points, and ratio_fraction normalize to percent
by exact powers of ten. Unknown units are exact-spelling-only, not guessed.
No currency exchange, no inferred scaling, no approximate comparison and
no cross-entity, cross-date, or cross-metric comparison.

The compare step uses isolated 50-digit Decimal arithmetic and canonical
decimal strings; the verifier uses independent Fraction arithmetic and
an exact decimal long-division renderer to independently validate conversion
and comparison artifacts. Both use the same explicitly documented unit
definition table (no claim of independent semantic validation).
Original source rows and provenance hashes are preserved; reports display
the normalized claim and every normalized source value alongside labels.
Completed saved records remain readable; interrupted pre-29 claim-review
runs with old comparison artifacts may fail verification and need rerunning.

## Testing
Eight additional test methods: 27 supported base/scale combinations, five
percentage encodings, explicit rejection of cross-currency and ambiguous
units, mismatched dimensions, mixed evidence, large and tiny exact values,
negative zero, 120 seeded arithmetic oracle cases, altered normalized
artifacts and a real local runtime test. All focused tests passed.
The large-value golden fixture initially had three too many digits in its
expected string; corrected the fixture and cross-checked both exact methods.
Synthetic arithmetic is not a general research-trust or natural-language
comprehension benchmark.

## Try it
Attach tests/fixtures/claims/scales.json with Search off, type claim-review.
Expect CONFLICTING: two USD 1,200,000 matching records, one USD 1,250,000
differing record, and one EUR 1,200,000 non-comparable record.
No live search, model calls, currency lookups or other team's changes.
Remaining: general web source verification, document understanding,
software engineering enhancements, live Gemini/Groq and iPad hardware.
