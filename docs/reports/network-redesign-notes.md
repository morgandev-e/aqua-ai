# Aqua Core → Network redesign (15 Dec 2026, EAT / UTC+3)

Project: /workspace/aqua-run/aqua/aqua (not a git repo). Originals backed up first to
/workspace/aqua-reports/backup-2026-12-15-network/ (same relative paths). Nothing pushed or published.

## What changed (files)
New
- network-flow.js: live renderer. One canvas loop on 3 stacked canvases (static structure / half-res glow / live particles). No DOM per particle.
- core/activity.py: in-memory activity journal plus a generic event schema (below).
- tests/network_activity_test.py: 4 unit/HTTP tests (schema, cursor, real run hops, failures routed to Debugging, endpoint auth).
- tests/network_browser.py: browser test (static render, real events spawn particles, zero motion with no events, demo isolation, focus plus Esc).
Edited
- core/runtime.py: emits run_start/step_start/agent_move/file_move/step_end/error/run_end from the real scheduler.
- core/serve.py: new authenticated op `activity` on POST /core ({op:"activity", since:<cursor>} → {cursor, events, truncated, active}).
- core/public_assets.py, index.html: register and load network-flow.js.
- map.js: mounts the renderer in network mode, shares the camera, passes focus on highlight, side data for labels.
- lab.js: neon department palette, the "Demo load" toggle, and focus-exit wiring (window.aquaNetwork for tests).
- local.js / core-connection.js: `activity` poll through the existing unlocked session (read op, retried like health/list).
- lab.css: black canvas, ring core, department hubs, HUD, console, focus panel, demo badge.
- tests/operation_suite.py: adds network_activity_test to the main suite (596 → 600 tests).
Kept: tabs, sidebar, filters, room directory, zoom/pan/pinch, fly-to, click-to-open inspector, Planned connections legend, old Event log.

## How to use
- Live mode (default): only real events move anything. When idle, the threads glow dimly as static structure.
- Demo mode: the **Demo load** button in the top toolbar (between Room directory and Filters). It shows a yellow badge "DEMO · simulated load", and the HUD reads "DEMO · LIVE PAUSED / SIMULATED (NOT REAL)".
  Turning demo on clears live visuals and pauses live polling. Turning it off clears all demo visuals, and live events that came in meanwhile appear in the console only (no particles). Live and demo are never shown together. Off by default.
  For scripts: window.aquaNetwork.setDemo(true|false).
- Focus: click a department or room (or an agent dot) to light only its threads and particles (everything else drops to about 12%). The right panel shows agents/files in/out, in flight, working here, active runs, and a table of what is moving. Click empty space or press Esc to exit.
- Semantic zoom (wheel/pinch toward the cursor, drag to pan). Detail fades in and nothing is hidden: 100% = core + 12 departments → about 2.6x room labels and agent ids → about 5x each agent's role/task/status → about 9x file names, size and status on the particles. Labels are drawn only for visible items, use a coarse screen grid against overlap, and widths are cached.
- Unlimited threads: each concurrent agent heading to a department gets its own fibre from the core ring. New fibres draw outwards (easeOutExpo, 520 ms), idle extra fibres retire after 8 s, and there is no cap.
- Mobile: the lab is already desktop-only (≥960px plus a fine pointer). Under that, it redirects to chat and the renderer never mounts (browser "mobile" suite passes).

## Event schema (core/activity.py), reusable by the coming workforce/workflow views
```
{seq, ts, type, run, agent, role, from:{dept,room}, to:{dept,room}, file, bytes, ms, status, detail}
type ∈ agent_move | file_move | step_start | step_end | run_start | run_end | error
dept "core" = Aqua Core. Producers call runtime.activity.emit(type, run=, agent=, role=, source=room, target=room, file=, bytes=, ms=, status=, detail=)
Consumers poll POST /core {op:"activity", since:<last cursor>} (Bearer unlock code). Ring buffer 5000 events, in memory.
```
Today's producer (the step scheduler) emits:
| backend moment | events |
|---|---|
| run accepted | run_start (detail "kind · mode", "· retry/resume" on resume) |
| step scheduled | step_start + agent_move core→step room (agent "step@run8") + one file_move per dependency (dep room → step room, "dep.out", bytes) |
| step done | step_end (ms, bytes) + file_move step room→core ("step.out") + agent_move room→core (status complete) |
| run failed | error from the failing step's room → debug.reproduce (Debugging), plus step_end failed |
| run finished | run_end (state, ms) |

## Event → what appears on the canvas
| event | canvas | console line |
|---|---|---|
| agent_move core→room | bright comet in the department's neon colour, travelling core ring → department hub → room on that agent's own fibre. The whole route glows and fades after it passes. Aqua starburst on arrival. The agent then sits as a still dot in the room while its step is still running. | `hh:mm:ss.mmm LIVE agent move  agent plan@1a2b3c4d Aqua Core → Intelligence/Task planning · plan` |
| agent_move room→core | comet back to the ring, small burst, removes the agent dot | same, arrow reversed |
| file_move | small glowing particle with a short trail between the two rooms (via the department hub if the same department, via the core ring if not). Name/size/status label at close zoom. | `file math.out (2 B) Documents/Mathematical validation → Quality/Evidence review` |
| error | red comet from the failing room to Debugging/Reproduction, red burst | `error <run> <room> → Debugging/Reproduction · <reason>` |
| step_start / step_end / run_* | no particle (updates the agent dot's status/label, run counters) | one line each |

Example from the real log (real-events.jsonl, run 23d3e2a4, "calculate: (3+2)*4"). Screenshot 02-real-run.png was taken while these were in flight:
- agent_move core→documents.math (math@23d3e2a4) → cyan comet on the Documents fibre
- file_move documents.math→core "math.out" → particle back to the ring
- file_move documents.math→quality.evidence "math.out" (handoff) → particle Documents → ring → Quality
- agent_move core→quality.evidence (verify@23d3e2a4) → amber comet on the Quality fibre
- then the live Gemini run 70394079: agent_move core→intelligence.synthesis (answer@70394079) → cyan comet to Intelligence
The console tail and the in-flight list captured at the same instant are in proof-report.json → real_frame.

## Proof (all under /workspace/aqua-reports/network-redesign/)
- 00-before.png (original, 1440×900), 00-before-vs-after.png
- 01-after-idle.png (live, idle: static structure, 0 particles), 02-real-run.png + 02b-real-run-later.png (real runs)
- 03-ring-core.png, 04-focus-engineering.png, 05-zoom-L0..L3.png (100%, about 285%, about 583%, about 993%), 06-demo-heavy.png
- network-recording.webm / .mp4 (26 s at 1440×900: idle → 3 real runs → demo heavy load → focus → zoom in → fit), recording-contact-sheet.png
- real-events.jsonl (735 real events from this server session, 6 local tool runs plus 1 live Gemini call per proof pass, among others), proof-report.json, fps.json
- Scripts: proof.py, record.py, run_tests.sh. Test logs: test-logs/

## FPS (headless Chrome on this GPU-less box, software raster, 1440×900, dpr 1; rAF-interval average over 120 frames)
- Idle live: 60. Zoomed in at L1/L2/L3: 60 / 60 / 59.5.
- Demo heavy load (about 350-430 particles in flight + about 165-177 agents working in rooms + about 300 lit threads, 180+ dynamic fibres), sampled each second for 10 s: 60, 60, 59.5, 58.1, 56.3, 55.4, 56.7, 57.6, 57.6, 58.5 (min 55.4, mean about 58).

## Tests (final run, logs in test-logs/)
- Main suite tests/operation_suite.py: **600 run, 599 passed, 1 failed**. The failure is the known Python 3.13 TLS quirk device_test.test_tls_and_allowlist. 208/208 operations dispatched, 0 missing. (It was 596 before; +4 new network_activity tests.)
- runtime_test 4/4, advanced 11/11, network_activity_test 4/4, provider_readiness_test, release_test (asset inventory includes network-flow.js), benchmark_c2: all OK.
- Node: connection_test.js, catalog.cjs, office.cjs, projection.cjs: OK.
- Browser (Chrome 157): network_browser (new) OK, local.py OK, center.py OK, knowledge_browser OK, and browser.py suites regression, directory, map, interact, profile, views, quality, geometry, mobile, motion: **10/10 OK**.
- Not run: chat_core.py (needs the reportlab package, not installed; unrelated).

## Limitations / notes
- FPS was measured headless with software rendering. A real desktop GPU should do the same or better, but it wasn't measured on Morgan's machine.
- 3D tilt is faked in 2D: a gentle mouse parallax (≤6 px, off when the OS asks for reduced motion) plus depth-of-field dimming/shrinking toward the edges. No real blur (too costly).
- Local tool steps finish in about 1 ms, so a run's dispatch and return particles fly almost together. That is true to the data. Agent dots only stay in a room while the step is genuinely still running.
- The journal is in memory (last 5000 events) and starts empty after a server restart. Only the desktop launcher (core/serve.py) exposes it, not the iPad device server.
- The network canvas stays black even with the lab's light-theme toggle.
- The recording is 26 s (a bit over the 10-20 s target) so it could show idle, real runs, demo, focus and zoom.
- Existing bug, not from this change: a console error "<path> attribute d … undefined" from lab.js:52 when the Execution run page opens (a missing icon name). Confirmed on the backed-up original. Left alone (out of scope).
- Proof runs were saved in ~/.aqua-core/runs.db (the 3741 server's normal store, now 66 of its 100-run limit, about 40 of them from today’s test and proof runs). Nothing was deleted.
- The earlier test servers on 3742/3743/3744 were left running.
