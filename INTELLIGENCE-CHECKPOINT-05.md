# Aqua Core Evidence 05 — 2026-12-14

Continues the actual Finance 04 application in place. Previous recoverable
checkpoints, all 12 departments, 635 catalog/reference listings, 147 educational
notes (75 finance), research vault, PDF evidence and finance calculations
are preserved. Four new callable operation registrations bring the total to 49.

## Working integration
- `statement-source: …` or attach a small TXT/text PDF with Search disabled and
  type `statement-source`: source candidate extraction, independent source
  check, and proposal report with no financial metrics calculated.
- Each recognized metric requires a supported exact label and one numeric token.
  Handles simple decimal amounts, comma grouping and accounting parentheses.
  Unsupported recognized rows, missing fields and >3 candidates block the field.
  Multiple supported candidates require explicit review; no ambiguity is guessed.
- Candidate data includes exact line text, physical-line number, browser-supplied
  physical PDF page if available, parsed amount, and submitted source digest.
  Independent split/decimal normalization checks the selected quoted amounts;
  the original source and stored manifest are checked at review and approval.
- Accessible local review dialog from Chat and Execution. All 23 fields, entity,
  fiscal year, currency and scale are required. A reviewer confirms accounting
  context and selection before the new financial run may start.
- Authenticated loopback API verifies completed non-temporary parent and creates
  a one-use ten-minute grant bound to its source manifest. Approval consumes the
  grant, verifies same stored input, selected candidates and metadata, and starts
  a separate local run. Direct ordinary Chat/API attempts to start the internal
  approved workflow are blocked; deleting parent invalidates unused grants.
- The approved run records five actual dependencies: source binder, financial
  intake, analyst, reconciliation verifier and report. Report includes both
  normalized CSV line references and selected original source mapping. If an
  approved but inconsistent amount is chosen, reconciliation flags the year and
  withholds its financial ratios. Child retains selected quotes and is separately
  saved and deletable, not automatically deleted with its parent.
- No external model or query is used in this workflow. All source and reviewed
  child data is local under existing unencrypted normal-run storage rules.

## Scope & limitations
Single fiscal year only in source extraction; the existing strict CSV path
still accepts 1–3 years. Exact source consistency is not authenticity, complete
filing interpretation, semantic proof or true audit assurance. No multi-column
table assignment, OCR, automatic scale or unit inference, or external source
fetching. Input is a narrow text passage up to 7,500 characters / 250 lines,
not an entire long annual report. A user must verify the original document.
The test PDF was created locally with synthetic data. The app uses PDF.js;
pypdf is used only as an independent optional fixture check, not as a runtime
dependency. Browser rendering and physical phone testing remain unverified.

## Verification
Six additional unittest methods cover complete three-physical-page manifest
workflow, all 23 figures, exact approved mapping, unsupported and ambiguous
numbers, inconsistent approved selection with ratios withheld, source tampering,
wrong physical page, cross-run approval, expired/replayed tickets, explicit
approval, direct-route bypass, deleted and temporary runs, and authenticated
HTTP execution with outbound requests prohibited. The independent pypdf test
extracts the actual three-page synthetic fixture and passes all 23 candidates
with checked source pages. See results/evidence05.

No paid services, model training, active background agents or live inference.
The next checkpoint will focus on engineering intelligence: deeper code review,
structured diagnostics, test generation and independent evaluation of repairs.
