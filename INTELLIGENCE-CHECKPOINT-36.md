# Checkpoint 36 — citation coverage and final report integrity

208 callable operations retained. Existing document reports now distinguish
the lexical evidence status:
- contiguous matches: all retained query tokens in a verified block of
  at most three consecutive selected source lines on one page;
- distributed matches: all tokens visible but no such contiguous block;
- partial matches: only some retained tokens visible, distinguishing
  tokens matched somewhere in extracted text but outside chosen excerpts
  from tokens not matched in that text;
- overview only: no retained lexical query tokens.

The query token cap remains twelve, with the number of additional tokens
not evaluated explicitly disclosed. Coverage is computed from SQLite FTS
highlights on the original full source line, not the cropped quote or
citation metadata. A match counts only if its original token span fits
completely inside the verified excerpt. Stemming is lexical, not semantic;
contiguous matches do not establish claim support, source authenticity,
OCR completeness, or a synthesized answer.

The final report independently rechecks selected excerpt identity using the
current ranker, checks the summary against the original document, validates
the stored verification marker and recomputes coverage. A true but irrelevant
quote, modified number or invented summary cannot pass this report path.
As before, this is a local, text-only scoped workflow. Interrupted runs with
older artifacts may need repeating.

Seven new tests check absent and unselected tokens, separated pages and
blank gaps, short numbers, cropping and metadata adversaries, capped
queries and overview, stemming, real runtime dispatch and report tampering.
All 30 focused document/probe regression tests passed, including the
previous controlled retrieval comparison. No live provider calls, model
training, external source authentication, OCR or physical iPad testing.

Example: document: AQUA-DOC followed by a question and extracted content.
For "revenue forecast" with only "Revenue 125." available, the report
explicitly states PARTIAL MATCHES and "forecast" not matched in extracted text.
