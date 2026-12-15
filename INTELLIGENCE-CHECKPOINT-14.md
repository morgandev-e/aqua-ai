# Aqua Core Buyout 14
December 14, 2026

## Implemented
- 93 callable local operation contracts, 213 original knowledge notes (115 finance), 12 departments and 635 catalog reference listings retained.
- Four new specialist operations: transaction intake, buyout modeling, independent verification, and report.
- Sources and uses with a positive sponsor equity plug; cash-free debt-free acquisition price, fees and initial funded cash. Single tranche interest on opening debt, mandatory repayment capped by remaining debt, sweep capped by available cash and remaining debt. No new funding or borrowing invented.
- Up to three scenarios and six annual years, explicit EBITDA, depreciation, capital expenditures, change in noncash working capital, simplified positive-taxable-income tax, modeled debt and cash. First cash-buffer breach and peak funding gap. Withholds returns for infeasible paths and nonpositive final EBITDA.
- Exit enterprise value, exit costs, equity residual, nonnegative limited-liability sponsor proceeds, MOIC, annualized positive-terminal-flow IRR, and base exit multiple sensitivity. Zero proceeds show total loss with no conventional IRR root.
- Fraction debt/cash roll-forward with Decimal fractional-power root; independent Decimal cumulative movements and bisection root. Source and analysis integrity hashes.
- Existing Chat and Headquarters integration, detailed annual schedules, report and downloadable full evidence JSON.

## Verification
- Eight new test methods including 300 seeded cases with a separate float oracle, transaction and return golden fixtures, loss and funding gap handling, capped debt repayment, malformed input, extreme bounds and artifact tampering, and authenticated local HTTP workflow.
- Full regression suite: 128 Python test methods plus previous Node transport checks and top-level JS syntax checks. Sample and logs in results/buyout14.
- NYU Stern leverage and buyout method source pointer in knowledge index.
- Hypothetical annual endpoint model only. No live data, actual investment recommendations, fund fees, refinancing, multi-tranche waterfalls, timing of distributions, lender covenant tests or intrayear liquidity. No paid external calls or model weight training. Browser rendering and physical device access remain unverified; local launcher is loopback-only.

## Run
`python core/serve.py` then unlock with the terminal code. Type `leveraged-buyout: help` for the contract, or use tests/fixtures/buyout/example.json.
