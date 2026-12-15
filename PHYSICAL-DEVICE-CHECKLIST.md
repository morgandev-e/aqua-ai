# Aqua physical-device smoke test · Core Portfolio Lab 21
Use synthetic fixtures only; no real keys, private data or external providers. Record device/OS/browser, pass/fail, and a screenshot of failures (hide the terminal code).

## Desktop — executable now
1. Extract ZIP. In its app folder run `python core/serve.py` (Windows: `py -3 core/serve.py`). Open http://127.0.0.1:3741/ in a fresh browser profile. Unlock using the temporary code printed in the terminal. Expected: Chat loads, no provider setup.
2. With Search off, paste `merger-analysis: help`. Attach `tests/fixtures/merger/valid-usd.json`, type `merger-analysis`, accept the local run. Expected: Base recurring EPS 2.290472, recurring accretion 14.523585%, first-year EPS 2.163113, first-year accretion 8.155660%.
3. Attach `tests/fixtures/merger/mismatched-usd-eur.json`, type `merger-analysis`. Expected: Currency mismatch warning before run approval; no deal or EPS result. No network destination.
4. Open Inspect run → Execution on the valid message: check four real steps, source-to-analysis handoff, evidence JSON download and report download. Pan and zoom the headquarters network. Verify no invented active agent events.
5. Attach `tests/fixtures/finance/source-single-year.pdf`; type `statement-source` and check source extraction and page-link behavior. No OCR claim. Test long chat scroll, keyboard focus, and a landscape/narrow desktop window; Chat should remain usable.
6. Restart the local launcher. Old terminal code must be rejected, new code unlocks. Prior normal saved run should be present with same figures (no duplicate). Test Stop and reconnect on a disposable local job if it lasts long enough; if it finishes first, mark cancellation not tested rather than claiming a pass.

## Automated preflight
From the extracted app folder, with Python 3.12+, Node and OpenSSL installed:
- macOS/Linux: `PYTHONPATH=core:tests python tests/operation_suite.py`
- Windows PowerShell: `$env:PYTHONPATH="core;tests"; py -3 tests/operation_suite.py`
- `node tests/connection_test.js`
- In Aqua Chat: `release-check: run`. Expect 208 operation contracts aligned, 26 public assets, valid merger EPS, rejected currency mismatch, bond and option golden checks, rejected parity. These are automated checks, not proof of Safari compatibility.

## iPhone and iPad — private-network HTTPS pilot
1. On an operator-controlled private Wi-Fi network, keep the desktop's original launcher on loopback. Obtain a trusted TLS certificate and private key for the computer's private hostname or private IP; the same hostname must resolve on both devices, and the certificate chain must be trusted on each. If that is not configured, stop here, rather than dismissing certificate warnings. Never forward the port or expose this pilot publicly.
2. Launch separately (replace the placeholder values with your computer's actual private address, hostname and certificate/key paths):
   `python core/device_serve.py --bind 192.168.1.20 --host aqua.example.internal --port 3743 --cert /path/fullchain.pem --key /path/privatekey.pem`
   Allow only the trusted private network in the computer firewall. Keep the terminal private. Enter `pair` to generate another single-use code.
3. Open the exact HTTPS URL printed in the terminal on iPhone Safari. No certificate warning should appear. Send `calculate: (3+2)*4`. Enter the pairing code when asked. Expect 20. Repeat on iPad with a fresh code. Reject reused and expired codes.
4. On each device, run `release-check: run`; attach the valid and mismatched merger fixtures from step 2–3 above. Also test PDF document extraction, download report, scrolling, rotation, keyboard and attachment removal. Desktop Headquarters stays hidden in paired mode.
5. Briefly interrupt Wi-Fi without reloading, then restore it. Safe polling can retry; do not blindly resubmit a start if the outcome is unknown. Verify the same answer when the existing session remains alive. Background Safari and reopen; if the page reloads, a fresh pairing is required. Old server runs are not recoverable from a new pairing.
6. On the terminal type `revoke`. Both devices' next authenticated request must fail. Type `pair` to test fresh pairing. Type `quit` to shut down the pilot. Desktop runs are unaffected.

Device sessions are isolated and held in memory, expire after two hours or on revocation, and do not share desktop history/assets. Browser chat history may still be saved locally; use synthetic data only. Pairing codes expire after five minutes; no external inference, web, or arbitrary code on the paired route. No internet sync, remote model access, or production-grade authentication yet.

Status: automated loopback TLS tests run; actual iPhone and iPad testing remains pending. Record pass/fail per step, device, OS and browser. Hide codes from screenshots.


## Shared workspace (opt-in)
Repeat HTTPS setup above with `--sync`. Pair each owner device separately. In normal (not temporary) Chat on iPhone attach tests/fixtures/securities/bond.json, enter bond-valuation, and accept saving. Expect price 1044.912925. In iPad's Synced runs panel, Refresh and View run; the same record should appear. Attach options.json and run options-pricing; expect call 10.450584, put 5.573526 and quote parity passed. Attach bad-parity.json; expect a parity mismatch before execution and no price. Refresh iPhone and check the valid option report.
Reload both Safari pages, then restart the sync launcher using the same hostname, port, certificate and data folder; within two hours of pairing, sessions should remain valid and saved records survive. Sign out on iPhone; iPad remains authorized. Pair again, delete a saved run on iPad and Refresh iPhone; it should disappear. Type revoke in the terminal to invalidate all cookies. Temporary chat must be refused before submission. Browser chat transcripts and original attachments do not synchronize.


## Encrypted sync and seeded Monte Carlo
Install the optional sync dependency with `python -m pip install -r requirements-sync.txt` on the host. The new `--sync` launcher prompts for a strong passphrase (16+ characters); no passphrase in command-line arguments, browser, logs or source. Use the same passphrase on host restart. For a stopped v17 plaintext workspace, run the usual launcher with `--sync --migrate-sync`; verify the encrypted workspace first, then separately remove or secure the old plaintext backup and any historical copies. Never assume ordinary deletion securely erases SSD/cloud backups.

Attach tests/fixtures/securities/monte-carlo.json and enter monte-carlo. Compare 100,000-path call 10.475230 and put 5.590452 with analytic call 10.450584 and put 5.573526. Verify checkpoint sampling error and four-SE diagnostic. View on both devices via Synced runs. Restart the host with the same passphrase and origin, refresh another paired device and check the saved run. Try an incorrect passphrase with the host stopped; it must refuse to open instead of creating a fresh plaintext database. Do not edit your actual encrypted file for tamper tests: automated tests use disposable fixtures.

## Normal-return risk and derivatives
- Attach tests/fixtures/market-risk/normal-risk.json and send normal-risk. Expect 99% one-day VaR 23,263.478740 and ES 26,652.142203 USD. Zero provider calls.
- On the second paired device open the same run, inspect four real operations and the verified output. Restart host and verify persisted result, then delete the test run from one device and confirm removal on the other.
- Attach forward-valuation.json and swap-valuation.json with corresponding commands. Expect fair delivery price 103.045453 and pay-fixed swap PV 4,000.000000 USD.
- Change confidence_pct to "100" in risk JSON. It must be blocked before scheduling. Physical Safari compatibility still needs your test.

## Correlated portfolio simulations and frontier
- Attach tests/fixtures/portfolio-quant/correlated-mc.json and type correlated-mc. Check 50,000 paths with seed 20020, sample correlation 0.252670 against input 0.25; zero model calls.
- Attach efficient-frontier.json and type efficient-frontier. Expect minimum-variance weights 87.5% / 12.5%, mean 6.75%, annual volatility 9.682458%. Inspect 11 frontier points and four completed operations.
- Verify saved frontier on a second paired client, restart host, verify persistence, and delete the run. Test invalid correlation (all elements 1) and confirm rejection before execution.
- Attach portfolio-attribution.json and portfolio-stress.json using corresponding commands. Confirm contributions sum to portfolio volatility; in example stress ES rises from 212,785.695107 to 567,574.955118 USD.

## Portfolio lab
- Attach tests/fixtures/portfolio-lab/gbm-simulation.json and type gbm-simulation. Expect 10,000 correlated price paths, seed 21021, sample terminal means 106.255077 and 113.027664 vs analytic 106.183655 and 112.749685. Four real operations, zero provider calls.
- Attach ratio-optimizer.json and type ratio-optimizer. Expect 66 grid candidates and weights 10/10/80 (Sharpe) or 20/10/70 (Sortino).
- Attach portfolio-backtest.json and type portfolio-backtest. Expect six test months, ending capital 102,578.170690, 103,648.319768 and benchmark 104,896.959394. On paired client verify, restart host and check persistence, then delete run.
- Attach capm-analysis.json and risk-parity.json; expect sample beta 0.112805 and equal-risk weights approximately 66.666667/33.333333. Physical device testing still pending.

## Validation Lab 22 — fast physical checkpoint
**Hardware status: pending.** Requires a Mac/PC or privately hosted Python backend; iOS Safari alone cannot run this Python server. No public port forwarding. Keep the phone and iPad on the trusted network. Start the HTTPS sync launcher as above. In a second terminal on the host, run:
```
python core/device_preflight.py --bind YOUR_PRIVATE_IP --host YOUR_CERT_HOSTNAME --port 3743
```
If using a private CA, supply `--ca /path/to/public-ca.pem` (never a private key). This verifies host DNS, TLS, the Aqua page and sync mode; it does not verify iOS trust. Use a certificate trusted by both devices; do not proceed past a certificate warning. For manually installed CA trust, see https://support.apple.com/en-us/102390. Do not install an untrusted root.
1. On iPhone Safari, open the printed HTTPS URL, send `calculate: (3+2)*4`, pair, approve saving. Expect 20.
2. On iPad pair separately; open Synced runs, View run. Confirm 20.
3. On iPhone attach `tests/fixtures/validation-lab/backtest-bootstrap.json`, send `backtest-bootstrap` with Search off, approve saving. Expect 6 observations, 10,000 draws per block, confidence 95%, and every interval crosses zero. On iPad Refresh/View run; check same report.
4. Reload iPad, restart host with same certificate, origin and passphrase, then Refresh. The saved report should reappear within the two-hour session lifetime. Delete test run from iPad; verify removal on iPhone. Type revoke in backend terminal; both devices should lose access.
5. Record Safari version/OS, device, steps passed, rotation, keyboard, attachment and download behavior or screenshot (no code/passphrase). Optional browser automation: `PYTHONPATH=core:tests python tests/device_mobile_smoke.py` with Playwright and an installed Chromium binary; this is emulation only, not Safari. In the build environment the Chromium executable was missing, so that test did not run.

## Strategy Lab 23
- On the paired iPhone upload tests/fixtures/strategy-lab/strategy-compare.json and send `strategy-compare` with Search off. Approve saving. Expect six holdout observations, five strategies, benchmark return about 4.896959%; no external model calls. On iPad Refresh and View run, then restart backend and check the result is retained. Delete from the other device and verify removal. Physical test still pending.

## Checkpoint 24 — physical iPad handoff (pending)
1. On the host run the existing private HTTPS launcher and preflight; verify trusted TLS, then open that exact URL in iPad Safari (never bypass a warning).
2. Pair the iPad using the temporary code. Send `calculate: (3+2)*4`; expect 20 with Search off. Approve saving and verify the run under Synced runs.
3. Upload a small non-sensitive text PDF containing "Operating expenses were 45." on a known page, ask "What are operating expenses?" and check the literal quote and correct physical page link. Rotate the iPad, open/close keyboard and confirm Send remains visible.
4. Refresh, disconnect/reconnect Wi-Fi, restart host with the same origin and encryption passphrase, then verify the saved run. Delete the test run; confirm removal after refresh. Revoke the test session and confirm it cannot access saved runs.
5. Record model, iPadOS version, Safari results, actual failures, and any screenshots without secrets. Do not treat host/emulator tests as physical iPad success.


## Checkpoint 41 — iPad session recovery and document sync
Use a synthetic text PDF with a known page or a TXT attachment, and the opt-in
encrypted shared workspace. The physical iPad remains an uncompleted gate.
1. Pair on trusted private HTTPS with Search off. Ask for two terms from the
   attached document; verify both exact excerpts and physical page links
   for PDF. On long lines, multiple non-overlapping excerpts may have the same
   line number. Distant excerpts must be labeled distributed, not contiguous.
2. View the saved report on the other owner client; restart the host with
   the same origin and passphrase, then Refresh. The report must match.
3. Interrupt Wi-Fi while refreshing read-only saved runs. Restore the network
   and retry Refresh if necessary. If a mutating command is interrupted or
   returns a temporary server error, check Synced runs before repeating it.
   The client does not replay a write. Do not intentionally interrupt a real
   job; use a disposable fixture.
4. Sign out on iPad, verify access is denied there and a separately paired
   client remains authorized. Re-pair iPad and check the saved report remains.
   Delete the disposable job from either client, verify the other refreshes
   to an empty list, then revoke all sessions in the host terminal.
5. Record actual iPadOS/Safari model and version, each result, portrait and
   landscape layout, keyboard and attachment behavior. Keep codes private.
   A same-page re-pair now has a fresh local identity, but multi-tab cookie
   replacement and physical Safari behavior are not proven by unit tests.

Host-only verification: `node tests/connection_test.js` and
`PYTHONPATH=core:tests python -m unittest device_document_test device_test sync_test`.
Browser emulation was attempted but Chromium's installed wrapper points to
a missing executable in this environment. Physical iPad and browser
rendering results must not be marked passed.

## Checkpoint 45 — shared Safari tabs (physical test pending)
With synthetic data and the trusted private HTTPS shared launcher:
1. Open two Safari tabs on iPad at the same origin; pair and refresh both.
2. In one tab sign out, then pair again with a fresh code. Alternatively,
   pair another owner session in the same browser using the pairing UI.
3. In the older tab try Refresh or a disposable calculation. A stale page
   binding must be rejected rather than sending work under the new cookie.
   Reload the stale tab to bootstrap the currently paired owner session.
4. Verify a separately paired device remains authorized, and repeat
   logout/re-pair at the four-session cap. Record actual Safari behavior.
5. Do not share pairing codes or expose the secure launcher publicly.

A revoked browser cookie may remain until expiry or replacement; it
must not authenticate. Simultaneous pairing response order across tabs
and already-authorized in-flight reads are not fully coordinated.
