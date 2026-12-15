# Aqua Core Research 03 — 2026-12-14

## What changed
This is the running Aqua application carried forward from Core Intelligence 02,
not a separate research-only catalog. The 135 notes (63 finance), 23 domain
areas, 14 finance calculations, 41 callable operations, 12 departments and
635 catalog records are preserved. No autonomous agent, provider or model
weight was installed or activated.

A private evidence vault now has real authenticated local endpoints:
preview, save, list/search, and delete. It uses a separate SQLite table and the
runtime lock. Preview matches a unique exact quotation, records a SHA-256 of
normalized supplied text and the excerpt, plus source offsets, title, publisher,
date, rights basis and expiry. The full source is not committed. One-use,
two-minute approval tickets bind the displayed record to the saved record.
Revisions replace the current version with a revision check; stale updates,
duplicate excerpt fingerprints and replayed approvals fail closed.

The desktop Execution page has a Research vault button. It provides source
entry, exact-quotation preview, explicit save, search, revision and deletion.
No record is automatically put into conversation history, a model prompt, a
provider call, or a source crawler. Interpretation remains distinct from
quotation. Source rights are user-attested, not independently validated; a
source pointer is never fetched. The vault limit is 200 notes, 500 characters
per quotation and 12,000 characters for supplied text. Expiry filters search,
not physical deletion. The single-user SQLite file is unencrypted.

A separate source-anchoring improvement addresses Noelle's PDF fixture
direction: the browser sends a structured physical page manifest, preserves
printed labels separately, and quotes are located by actual extracted line
and physical-page index. The verifier rejects tampered indexes and excerpts.
Plain text with page-like markers is not page metadata. Only new physical-page
citations open previews. This checks consistency with client-extracted text,
not authenticity of the original file or the truth of a claim. OCR and
large/incomplete extraction remain unsupported in this path.

Noelle's independent Checkpoint 05 (125 routine specifications and 83
candidate examples) was reviewed, not treated as installed software or model
training. Crossref remains an opt-in metadata research path, not a full-text
claim verification service. No new external calls, paid services, credentials
or model inference were used for this checkpoint.

## Next
Build independent held-out financial-document and research evaluation cases,
measure retrieval and citation failure rates, and add a review queue. Ensure
new knowledge remains grounded, reversible and user-approved. Continue toward
a stronger general intelligence system without confusing role instructions
or tests with weight training.
