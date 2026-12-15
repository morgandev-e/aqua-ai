# Checkpoint 46 — bounded document evidence selection
December 15, 2026

208 callable operations retained. The existing greedy exact-window
selector can miss a better combination of excerpts even when all tokens
are available. If the greedy pass leaves visible-match opportunities
unselected, a bounded subset search over individual candidate window
coverage masks tries to preserve every already visible token while adding
more. The existing selection wins ties and is retained if no strict
superset is found. Maximum 64 distinct coverage masks; 120,000 expansion
attempts; same 3/5/8 excerpt budget. Repeated identical masks retain a
single deterministic representative. Original source/page/offset verification,
the 260-character window limit, and visible coverage analysis are unchanged.
Selection is not globally optimal: window generation, deduplication and
search limits apply. A better lexical set may sacrifice some redundant
context (including numeric continuation context); no claim synthesis.

Seed 46046, 12 shuffled synthetic cases per category, 3 excerpts:
- greedy trap: full visible coverage 0/12 -> 12/12
- compact control: 12/12 -> 12/12
- missing-source control: 0/12 -> 0/12, missing token consistently reported.
All already visible tokens retained on these fixtures.

Timing on this host, 120 shuffled four-line trap cases, ranker only:
prior median 0.452 ms, p95 0.696 ms; new median 0.479 ms, p95 0.739 ms.
Single-run measurements are not a physical-device or large-document
latency benchmark. Tests include frozen checkpoint 45 baseline,
nondecreasing coverage, exact spans, budget/cap behavior, preserved numeric
context when already complete, runtime dispatch and tamper rejection.
These are supplied synthetic text manifests, not PDF extraction or OCR
quality tests. No live providers, model training, or physical iPad checks.
Interrupted earlier document workflows may require restart.
