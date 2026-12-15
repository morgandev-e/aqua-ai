# Checkpoint 27 — document passage context and quote integrity
Same 203 callable operations. Existing document workflow is strengthened,
not a new model. No merge from the separate Noelle PDF branch in this checkpoint.

## Changes
- FTS5 Porter matching now tracks individual highlighted word intervals.
  Rank terms visible in the actual 260-character excerpt rather than the
  full source line. Choose bounded offsets with context near the match;
  binary-search repeated hits to avoid quadratic scanning.
- Retrieve complementary terms across a contiguous window of up to three
  lines, never across physical PDF page boundaries or blank lines.
  A short numeric line immediately after a matching colon label can be added
  as adjacent context, not inferred to be a confirmed answer. Keep the
  mode's existing three/five/eight-line total budget.
- Candidate selection prioritizes new query terms and total visible
  term coverage; ties prefer useful continuations, stronger individual
  lines, shorter windows and the existing FTS ranking. Return exact
  original line numbers, physical page numbers and character offsets.
- Quote verification requires exact bounded excerpt length/content,
  strictly increasing unique source lines, and matching physical page.
  The workflow also recomputes the expected retrieval for its mode to
  reject genuine but unrelated replacements. This is deterministic
  reproduction, not independent semantic verification.
- The report explicitly labels passages as excerpts, not a synthesized answer.
  No OCR, new model, external provider or page layout inference.

## Controlled experiment
Seed 27027, 36 synthetic documents (12 per category). Each contains a
known target passage and distractor pages. Two-line budget. Measure
whether every target line is returned. Compare the previous checkpoint's
line-only FTS ranking (same tokenizer and per-line unique-term/BM25 ordering)
against the new implementation.

| Case type | Previous | New |
|---|---:|---:|
| Split query terms | 0/12 | 12/12 |
| Numeric continuation | 0/12 | 12/12 |
| Single-line target | 12/12 | 12/12 |
| Total | 12/36 | 36/36 |

This is a deliberately constructed diagnostic, not a blind benchmark or
a general measure of PDF comprehension. It does not resolve synonyms,
arbitrary descriptions, scanned text, table structure, or conflicting
claims. An initial regression clipped the number after a matching term;
the offset preference was corrected and the original document tests pass.

A single local timing on a repetitive 7,600-character input: approximately
8 ms (host-specific, not an iPad measurement).
Nine new test methods include split phrases, continuations, page isolation,
blank boundaries, long lines, plain text, quote tampering, valid but wrong
evidence, and all three modes with zero network calls; the stress experiment
is one of the nine. Run with PYTHONPATH=core:tests python tests/document_context_test.py.

## Remaining
Continue research verification and document comprehension without claims
of model training. Live Gemini, Groq and Brave need authorized credentials;
physical iPad testing still needs hardware. Other team's four workstreams
unchanged.
