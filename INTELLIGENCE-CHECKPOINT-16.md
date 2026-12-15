# Aqua Core Device 16
- Added release_scan, release_verify, release_report, reaching 100 callable operations (not 100 individual models).
- Every operation has an individual contract/authorization check. The regression harness observes successful dispatches for all 100; model and Crossref tests use controlled fixtures. A passing dispatch is not proof of general AI correctness.
- Added a separate TLS-only private-network device launcher and one-use codes, isolated sessions and full revocation. No desktop database or provider credentials are used. Both devices can run supported local jobs, but cannot share runs or recover them after re-pairing. TLS certificate provisioning is operator-managed, no public hosting is enabled.
- Added tests for private binding, trusted versus untrusted TLS, static allowlist, origin/host, pairing reuse and expiry, session authorization, two-client isolation, unsafe workflow blocks and revocation. JS tests cover transient read recovery and no retry of state-changing calls, including pairing.
- Physical Safari tests are still required. Checklist in PHYSICAL-DEVICE-CHECKLIST.md. No model weights were trained, no paid API was called.
