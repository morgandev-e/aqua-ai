# Checkpoint 39 — disjoint source excerpts and visible coverage

208 callable operations retained. A long extracted PDF or text line can
contain several distinct matching passages. The previous ranker selected
at most one 260-character window per source line, leaving terms invisible
even with remaining budget. The document workflow now considers bounded,
nonoverlapping windows on the same line when a packed set covers more
terms than its original primary window. It retains existing 3/5/8 excerpt
budgets for Surge/Deep/Aqua and single-window ranking at a one-excerpt
budget. Window selection remains heuristic, not globally optimal.
Citation verification permits repeated line numbers only when exact source
intervals are in sorted, nonoverlapping order on the actual page.
Shortened, overlapping, out-of-order, changed or wrong-page quotes fail.
The final report still recomputes selection and original-source comparison.

Coverage is now computed separately for each exact span. Contiguous
coverage requires genuinely adjoining visible spans on the same page,
with at most three consecutive source lines. A cropped line tail or
unshown beginning cannot be silently bridged. Disjoint windows with all
tokens present are distributed evidence, not a contiguous match.

## Controlled comparison

Frozen checkpoint-38 ranker: tests/document_rank_checkpoint38.py.
Seed 39039; manifest text only, synthetic amounts, 12 shuffled cases per
category. Success means every retained query token appears in verified
selected excerpts at the same budget.

| Category | Before | After |
|---|---:|---:|
| Two distant passages on one line | 0/12 | 12/12 |
| Three distant passages on one line | 0/12 | 12/12 |
| Compact passage control | 12/12 | 12/12 |
| Total | 12/36 | 36/36 |

Six new automated tests cover budgets, repeated line IDs, three windows,
tampering, false continuity across cropped gaps, real local workflow,
and seeded comparison. 36 focused document/probe tests passed. This is
targeted synthetic retrieval, not a claim of real-world PDF answer
accuracy. The implementation neither synthesizes facts nor authenticates
documents, reads OCR-only pages, trains a model, calls live web or model
providers, nor verifies a physical iPad. Older interrupted document
artifacts can need restarting due to changed selection.
