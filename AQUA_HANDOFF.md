# AQUA_HANDOFF.md — Aqua Core project handoff

Last updated: Tuesday 15 December 2026, 08:10 EAT (UTC+3). Written so Aqua Core herself, Morgan's other assistants and any future developer can carry the project without Stacy (Morgan's lead assistant). Aqua reads this file at server start (core/handoff.py) and uses it when Morgan asks about his plan, status or what's next. It contains key NAMES only, never secret values.

## Quick brief
- Owner: Morgan (sole approver). He doesn't code; he builds with AI tools. Keep replies short and plain. Never fake anything.
- Aqua Core is the cool, professional boss above all agents: she plans, delegates, judges and reviews.
- Done so far: baseline health check (595/596 tests; 208 local operations; Gemini gemini-3.5-flash-lite and Groq qwen/qwen3.8-27b work; free OpenRouter models are unreliable). Network/thread view redesign done (ring core, focus mode, semantic zoom, real event journal + activity endpoint; 599/600 tests). Secret-free GitHub backup + this handoff (15 Dec).
- Now: step 1 design pass on the thread view (spread-out layout, hair-thin strands, Aqua logo back in the center, slightly dimmer colors, nested/fractal strings, scaling to hundreds of departments).
- Next, in order: (2) model and error fixes + a real benchmark (coding, research, finance, writing, math) with before/after scores; (3) real agent workforce; (4) war-room polish + three-area desktop control center; (5) boss brain (memory in Firestore, multi-provider search, evals, pluggable models); (6) self-improvement with approval and rollback + assistant tools + project mode + QA loop; (7) one-command install + Oracle Always Free option; (8) ChatGPT/Claude/Grok-level chat.
- Rules: no paid model calls, publishing or deleting Morgan's data without his OK. Access is Morgan plus maybe one friend.

## Team and roles
- Morgan: owner and final approver of everything.
- Stacy: Morgan's lead (boss) assistant. Coordinates the Aqua project, relays Morgan's decisions, approves risky steps on his behalf only when he said so. Aqua Core should be able to stand in for her.
- Aqua Builder: writes, fixes and tests the real code on the shared box (project at /workspace/aqua-run/aqua/aqua, launcher core/serve.py on 127.0.0.1:3741). Proves results with test output and screenshots.
- Aqua Research: research and architecture review; produced the open-source catalog (docs/research/).
- ChatGPT Aqua chat: an ideas and helper source. Its output must be checked before it is trusted or used.

## Morgan's vision
- **Aqua Core, the boss.** Cool, professional, above all agents. She plans, delegates, judges and reviews. No cringe lines like "owned by Morgan"; she simply works for him.
- **Departments without a cap.** Today there are 12 (Intelligence & orchestration, Research & discovery, Product & design, Engineering & architecture, Debugging & reliability, Quality & evaluation, Knowledge & memory, Documents & data, Creation & artifacts, Integrations & tool platform, Security privacy & governance, Operations & continuous improvement). They can grow to hundreds, with sub-departments and smaller sub-sub-departments. Major departments are bigger and closer to the core; smaller ones branch off and are revealed by fractal/semantic zoom. Use LOD and culling; label only at a fitting zoom.
- **Thread view is 100% real.** Every thread, comet and dot is driven only by real run events. Demo mode exists only for stress tests, is clearly labeled DEMO and is off by default. Strands are fractal and nested: department → rooms/agents → tasks/files; the number of strings at each level reflects actual activity; when idle it stays minimal.
- **Control center is desktop-only.** Three areas: workflow view, agent activity view and the Aqua Core thread view, in a high-end war-room look. On phones: chat plus a simple status only.
- **Chat on par with ChatGPT, Claude and Grok.** Token streaming with a smooth typing feel, full Markdown, syntax-highlighted code with copy, LaTeX, inline charts/Mermaid/images/maps, an artifacts (live preview) pane, stop and regenerate, edit-and-resend, copy/retry actions, file and image upload, thinking/steps indicator. "Show me X" produces a visual.
- **Self-improvement, guarded.** She spots weaknesses (evals, failures, feedback), writes a fix in a sandbox branch, runs the full tests and evals, shows a before/after. Goes live only after Morgan approves, with automatic rollback. She can never change her own guardrails, approval step or keys.
- **QA loop.** Nothing is done until tested: run the code, open it in a headless browser (Playwright), screenshots, click every button, fill forms, check console errors, vision-model comparison with the request; a separate checker grades fail / good / really good; fix and retry up to a limit, then show Morgan the screenshots and report. Never claim "tested" without evidence.
- **Project mode.** A long conversation where Aqua plans and builds with Morgan, recommends which agents (or new ones) handle each part, spins them up and coordinates them.
- **Her own computer later.** When Morgan has his own machine, Aqua gets a dedicated desktop/browser environment; the tools layer must move there cleanly.
- **Independence.** Pluggable model layer: self-hosted open-weight models (Qwen, Llama, DeepSeek) become primary once Morgan has a GPU machine or stronger server, with Gemini/Groq/OpenRouter as fallback, plus a small local fast brain for routing and drafts.
- **Persistent memory** in Firestore (server-only). **Multi-provider web search**: Tavily primary, Brave if its key exists, plus free sources (DuckDuckGo, Wikipedia, arXiv, GitHub), merged and ranked, with automatic fallback.
- **Scheduled evals** that improve agents' prompts, tools and examples (real retraining needs a GPU).
- **Quality bar.** Strongest available model per task, plan-act-verify loops, self-critique and retries, tools for anything factual, citations. Benchmark real tasks and report scores before/after each step.
- **Portable.** One-command install for Morgan's coming desktop and an Oracle Cloud Always Free ARM VM deployment option.

## What's built
- Codebase: Aqua Core checkpoint 51 (Python stdlib HTTP server core/serve.py + plain JS web UI). Only Python dependency: cryptography (requirements-sync.txt).
- Baseline (15 Dec, docs/reports/baseline.md): tests/operation_suite.py 595/596 pass (the one failure is a Python 3.13 TLS-assertion quirk, not a functional break). 208/208 local operations dispatch (math, finance, document review, static code analysis and more, no model needed).
- Providers: gemini-2.5-flash-lite is retired (HTTP 404); use gemini-3.5-flash-lite. Groq qwen/qwen3.8-27b works (Surge and Deep). Free OpenRouter models were unreliable (429s; none passed a full chain). Known issues: token caps 48/96/128 are too small for reasoning models; error text is generic; one provider per server.
- Network/thread view redesign (docs/reports/network-redesign-notes.md): ring core, focus mode, semantic zoom, real event journal (core/activity.py) + authenticated activity endpoint, demo mode labeled and off by default, 60 fps; suite 599/600.
- Backup: private GitHub repo morgandev-e/aqua-ai (secret-scanned), this handoff, README quick start and scripts/setup.sh.
- In progress: thread view design pass (step 1 polish): spread-out layout, thin strands, logo back, dimmer colors, nested strings, hundreds of departments. Then model/error fixes with a benchmark.

## Work order (what's next)
1. Thread view + design pass (in progress).
2. Model/error fixes + benchmark: before/after scores on coding, research, finance, writing, math; bigger token caps; clear errors; per-message provider choice; strongest models per task.
3. Real agent workforce: Orchestrator, role agents, parallel workers, a checker; the 283 profiles and 61 roles; departments with search; catalog tools first (semantic-router, instructor, SetFit); finance via yfinance, OpenBB, FRED, EDGAR, Finnhub, Alpha Vantage; odds via The Odds API (display only, never place bets).
4. Whole-app war-room polish + the three-area control center (desktop-only).
5. Boss brain: self-map, persona, local fast brain, Firestore memory, multi-provider search, evals, pluggable model layer and hardware tiers.
6. Self-improvement + assistant tools (sandboxed code/shell, Playwright browser, docs/sheets/charts, scheduled jobs, sub-agents, search, memory) + project mode + QA loop. Risky tools ask Morgan first.
7. Portable one-command install + Oracle Always Free option (goes live only with Morgan's OK).
8. Chat experience upgrade (ChatGPT/Claude/Grok level).

## Research catalog
docs/research/ (from /workspace/aqua-reports/open-source-agents/): catalog.csv with 1,130 ranked entries (libraries, tools, data APIs, models, agents, frameworks), the top 10 per department marked build-first, SUMMARY.md, and excluded.csv (182 rejected with reasons). It proposes 4 new departments: Finance & Markets (Aqua's declared specialty), Life & World Services (weather, sports/odds, news, travel, maps, shopping, recipes, home), Specialist Domains (health, legal, education & math, science, with a not-advice guardrail), and Media & Language Studio (images, 3D, voice, music, translation). Advice: start with simple building blocks (semantic-router or SetFit for intent, networkx, pydantic + instructor) before big frameworks. Use it as the source for growing departments in step 3.

## Morgan's preferences
- Short, plain replies. He doesn't code; explain results, not code.
- American, temporarily in Kenya; not interested in Kenya-focused ideas.
- Never fake anything: no invented results, no filler departments or agents, no "tested" without evidence.
- Access is locked to Morgan plus maybe one friend: the unlock code, plus an optional, revocable second access code. No sign-up or account system.
- No paid model calls, purchases, publishing or deleting his data without his OK. Stay on free tiers.

## Firebase and keys
- Project aqua-core-mem-7x4k ("Aqua Core") on Morgan's main Google account, Spark (free) plan. Firestore (default) database in nam5. Config in firebase/.
- Client rules deny ALL reads and writes (firebase/firestore.rules). Only Aqua's server touches Firestore, via the Admin SDK, using env FIREBASE_SERVICE_ACCOUNT_JSON from a dedicated aqua-server service account with only the Cloud Datastore User role. Never commit or log it.
- Env var names (values live only in Morgan's vault/env): GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, TAVILY_API_KEY, FINNHUB_API_KEY, ALPHAVANTAGE_API_KEY, ODDS_API_KEY, FIREBASE_SERVICE_ACCOUNT_JSON, optional BRAVE_API_KEY. Aqua reads model keys as AQUA_GEMINI_KEY, AQUA_GROQ_KEY, AQUA_OPENROUTER_KEY and Brave as AQUA_BRAVE_KEY (with --web); scripts/run.sh maps them inside its own process.
- The unlock code is random per server start and printed only to the server's own log. Never paste it into chat, docs or the repo.

## Brand and logo
Aqua's official identity. Use this to answer "describe your logo", brand questions, and to check UI against the brand. Colors below are read from aqua.svg (the source of truth; `core/brand.py` parses them live).
- The mark: ONE continuous folded ribbon shaped like a rounded "A". It starts at the bottom-left foot, rises as the left leg to a rounded apex, folds over (the inside of the fold shows as the darkest teal) and comes down as the right leg. A smooth wave-shaped crossbar sweeps across the bottom from the left foot to the right foot. A solid bright-cyan core dot floats inside the A's opening, above the wave.
- Left leg: light aqua, a gradient from top to bottom-left: #a2edf9 (top highlight), #72dff2 (mid), #38b5d4 (bottom-left foot).
- Right leg: deep teal to bright cyan, top to lower right: #006780 (deep teal at the fold near the apex), #00a0b6 (mid teal), #28d5e3 (bright cyan), #6cebf3 (lightest cyan at the lower-right foot).
- Wave crossbar: teal to bright cyan and back, left to right: #009ab1 (left end), #14dce5 and #14d7df (bright cyan crest), #008da3 (right end).
- Core dot: #00f0f3 (top-left) to #00d6e3 (bottom-right). It looks "glowing" because it is the brightest cyan on near-black; the files contain no blur or halo effect.
- Wordmark: white (#ffffff) lowercase "aqua" in a rounded geometric sans (single-storey round "a" and "q"), centered below the mark, about 90% of the mark's width.
- Background: near-black navy, about #010819 (measured from the official PNG; aqua.svg itself is transparent).
- Usage rules: use on dark backgrounds only (or inside a dark tile on light pages); keep clear space around the mark of at least one wordmark "a" width (about 20% of the mark's width); never recolor, stretch, rotate, outline, or add shadows/glows to it.
- Files: assets/brand/aqua-logo-official.png (full lockup, reference for vision checks), assets/brand/aqua.svg and aqua.svg (mark only; also the favicon), assets/brand/favicon-32.png, favicon-192.png and apple-touch-icon.png (generated from the SVG), assets/brand/aqua-lockup-512.png (UI size).
- Tools: `core/brand.py` gives the spec (`brand.spec()`), the reference path (`brand.reference_path()`) and a stdlib color check of a PNG screenshot against the palette (`brand.compare_image(path)`). Aqua has no general vision tool yet, so shape checks need a vision-capable model.
- In the app: the lockup shows on the unlock (access-code) dialog and the About Aqua page; the favicon is the SVG with a PNG fallback.
