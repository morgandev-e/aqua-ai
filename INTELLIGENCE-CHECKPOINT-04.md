# Aqua Core Finance 04 — 2026-12-14

Continues the actual Research 03 application. All 12 departments, 635 reference
catalog listings, the private research vault, PDF evidence and prior capabilities
are preserved.

## Implemented capabilities

- Four new typed operation registrations, for a total of **45** callable operations:
  financial statement intake, analysis, independent verification and reporting.
- Three-statement educational consistency screening on a strict one-to-three-year
  CSV template. The 23 numeric fields cover a simplified balance sheet, income
  statement and cash flow statement; entity, currency label and units are explicit.
- Up to eleven per-year reconciliation checks (ten in the first year) and up to
  eleven metrics, including profitability, liquidity, interest-bearing leverage,
  working capital, a simplified free cash flow, return on average assets
  and revenue growth. Undefined denominators are not fabricated.
- Each source reference points to a physical row of the submitted normalized CSV.
  Exact equality differences and subtotal headroom are exposed. Years with
  inconsistencies withhold metrics. Comparison metrics require valid prior year.
- Separate Fraction and integer-cent/Decimal implementations, checked before the
  report is emitted. The verifier also checks the intake against the original
  request. This is independent arithmetic, not an independent audit or proof of
  accurate accounting definitions.
- Ordinary Chat selects this local workflow via `statement: …`, with a template
  via `statement: help`. Attach a CSV and type `statement` for the same path.
  The input is not sent to an AI model. A normal local run is stored under the
  existing retention rules; temporary mode keeps it in memory. The explicit
  statement route rejects Search being enabled when submitting private data.
- **147** educational notes, **75** of them finance, across the same 23 domains.
  Twelve new original notes introduce accounting subtotals, cash flows and 10-K
  reading. The primary source pointers consulted for this build are the SEC's
  Beginners' Guide to Financial Statements and Investor.gov's How to Read a 10-K.
  https://www.sec.gov/about/reports-publications/beginners-guide-financial-statements
  https://www.investor.gov/introduction-investing/getting-started/researching-investments/how-read-10-k
  Notes are concise original explanations, not ingested articles or model training.

## Verification

The added test module uses a fixed synthetic two-year example with independently
specified expected ratios, malformed input and revision/tampering fixtures,
eleven targeted reconciliation faults, three-year maximum-size checks, all three
modes, an authenticated loopback HTTP workflow with a dummy configured provider,
and 100 deterministic random synthetic balanced statements plus 100 one-cent
earnings perturbations. They check rational/Decimal agreement, exact working
capital and simplified free cash flow, abstention, fault flags, and rejection
of changed analysis or provenance. This is a bounded synthetic test suite,
not a real company benchmark or evidence of general intelligence superiority.

See results/finance04/tests.log and the example CSV in tests/fixtures/finance/.
No live inference or paid APIs, new model weights or external agent installations.
Browser rendering is not verified because the Chromium executable is unavailable
in this execution environment. Existing provider paths remain optional.

## Next

Improve research and financial document interoperability with a reviewable
source-to-metric extraction workflow. Then expand coding and engineering
specialties and their independent evaluation suites. Continue to preserve
source provenance, sealed experiments and human control.
