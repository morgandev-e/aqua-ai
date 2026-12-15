# Core Securities 17
- 108 registered operations; eight added for bond and European option intake, valuation, verification, report.
- Bond: fixed coupon PV, YTM via bisection, duration, convexity, DV01. Black-Scholes-Merton: call/put, delta, gamma, vega, quote parity and bounds. Bad quotes fail at intake, not after calculation. No market data or trading advice.
- 150 randomized cases each for bond and option models, golden cases, zero/negative yield and invalid contracts.
- Opt-in single-owner shared device workspace uses a separate durable local SQLite store, TLS, expiring HttpOnly Secure SameSite=Strict cookies, token digests, exact host/origin and revocation. Shared run access survives host restart at same origin before expiry. Paired devices can read/delete each other's shared runs by design. Temporary jobs refused. No chat/attachment sync, cloud hosting or encryption at rest.
- Real two-client HTTPS regression covers pairing, shared view, unauthorized request rejection, restart, expiry/logout/revocation, deletion and no temporary writes. Physical iPhone/iPad still not tested.
