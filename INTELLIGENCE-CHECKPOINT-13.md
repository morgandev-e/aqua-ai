# Aqua Core Peers 13
December 14, 2026

## Implemented
- 89 callable local operation contracts, 205 original notes (107 finance), 12 departments and 635 catalog reference listings retained.
- Peer-comparison workflow: intake, analyze, verify, report. Requires 2–6 companies, aligned user-attested annual period and valuation date, industry, accounting basis, currency and scale.
- Balance equation and component checks; common-only nonfinancial peer scope. No currency conversion, market data collection or claims that the figures are audited. Market fields all supplied or all absent; no preferred or minority claims in supported market bridge.
- 17 ratios: growth, margins, average asset/equity returns, liquidity, debt/equity, interest coverage, cash margins, net debt/EBITDA, EV/sales, EV/EBITDA, P/E and P/B. Excludes invalid denominators and negative EV multiples. Exact Fraction group median, independent Decimal pairs and statistics.median verifier; source and analysis integrity hashes. Each metric shows actual valid count.
- Existing Chat and Headquarters integration: side-by-side table, unweighted group median, downloadable evidence JSON and plain report.
- All preceding connection safeguards retained.

## Verification
- Eight new unittest methods, including 300 seeded randomized peer groups checked with a separate float/statistics oracle, golden values, mismatch and balance rejection, missing market data, zero/negative earnings and equity, negative EV, extreme bounds, tampering and authenticated loopback workflow.
- Full regression suite: 120 Python test methods; previous Node transport checks and top-level JavaScript syntax checks. Logs and sample evidence in results/peers13.
- Method reference: NYU Stern financial measures and ratios (source index).
- Educational supplied input arithmetic only; no pricing feed, verified filing data, prediction, recommendations, independent model weight training, or agent installation. No browser rendering or physical device validation. Local launcher remains loopback-only.

## Run
`python core/serve.py`, unlock with terminal code and use `peer-comparison: help`. Example in tests/fixtures/peers/example.json.
