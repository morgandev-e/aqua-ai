# AQUA_KNOWLEDGE.md — Aqua project knowledge (for a custom GPT)

Source: AQUA_HANDOFF.md in the private repo github.com/morgandev-e/aqua-ai, plus the research catalog summary. Key NAMES only; no secret values.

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


## Research catalog details (from docs/research/SUMMARY.md)

### 3. Top 10 build-first picks per department (ranked; reasons are in catalog.csv)

- **Intelligence & orchestration:** pydantic-ai, langgraph, instructor, semantic-router, dspy, smolagents, networkx, setfit, crewAI, agno
- **Research & discovery:** searxng, gpt-researcher, crawl4ai, trafilatura, local-deep-research, paper-qa, grobid, arxiv.py, pyalex, WikiChat
- **Product & design:** screenshot-to-code, bolt.diy, penpot, mermaid-cli, excalidraw, d2, diagrams, axe-core, ManimCommunity/manim, coloraide
- **Engineering & architecture:** aider, OpenHands, mini-swe-agent, SWE-agent, gemini-cli, qwen-code, goose, ruff, py-tree-sitter, ast-grep
- **Debugging & reliability:** debugpy, py-spy, scalene, pyinstrument, holmesgpt, trae-agent, loguru, Textualize/rich, viztracer, memray
- **Quality & evaluation:** pytest, hypothesis, playwright-python, promptfoo, deepeval, ragas, inspect_ai, lm-evaluation-harness, schemathesis, evidently
- **Knowledge & memory:** chroma-core/chroma, sqlite-vec, lancedb, qdrant, sentence-transformers, BAAI/bge-m3, BAAI/bge-small-en-v1.5, fastembed, mem0, LightRAG
- **Documents & data:** docling, markitdown, pdfplumber, pypdf, PaddleOCR, tesseract, OCRmyPDF, microsoft/Florence-2-base, Qwen/Qwen2.5-VL-7B-Instruct, polars
- **Creation & artifacts:** pandoc, typst, FFmpeg, moviepy, auto-editor, PySceneDetect, diffusers, ComfyUI, WeasyPrint, marp-cli
- **Integrations & tool platform:** ollama, litellm, openai-python, llama.cpp, modelcontextprotocol/python-sdk, fastmcp, browser-use, vllm, Qwen/Qwen3-8B, playwright-mcp
- **Security, privacy & governance:** presidio, NeMo Guardrails, guardrails-ai, gitleaks, detect-secrets, bandit, pip-audit, trivy, garak, mitmproxy
- **Operations & continuous improvement:** langfuse, opentelemetry-python, dbos-transact-py, prefect, apscheduler, tiktoken, client_python, litestream, openllmetry, limits

Cross-cutting picks (used by several departments): **ollama** + **llama.cpp** (local runtime, OpenAI-compatible API), **litellm** (one interface to Gemini, Groq, OpenRouter, Ollama, with budgets and fallbacks), **openai-python** (client for any OpenAI-compatible endpoint), **mcp python-sdk** and **fastmcp** (tool interface), **pydantic-ai** or plain **pydantic + instructor** (typed plans and tool schemas), **sqlite-vec / chroma / lancedb** (local vector store next to Aqua's SQLite), **sentence-transformers / fastembed + bge-small** (CPU embeddings), **langfuse** and **opentelemetry** (traces and cost), **dbos-transact-py** (durable workflows without a separate server), **playwright** (screenshots, UI tests, browser control), **docling** (documents to Markdown), **faster-whisper / whisper.cpp / sherpa-onnx** (speech; Aqua v14 forbids hosted audio models, so these are local, optional add-ons).

Honest pushback for Intelligence: Aqua already has a bounded coordinator with SQLite checkpoints, and her own screening catalog marks LangGraph, Pydantic AI and others "Deferred: compare against a simpler baseline". I agree. Start with deterministic building blocks (semantic-router or a SetFit classifier for intent, networkx for task graphs, pydantic + instructor for typed plans) and adopt a full framework only if a measured need appears.

### 5. Proposed new departments

1. **Finance & markets** (98 entries): Aqua's declared specialty. Covers market data, filings, portfolio and risk, forecasting, backtesting, accounting and business analysis. Hard rule: analysis and paper trading only; no auto-execution.
2. **Life & World Services**: weather, sports and odds, news, travel, maps and places, shopping, recipes, home and IoT. Mostly free data APIs with small tool wrappers, so it is cheap to build.
3. **Specialist Domains**: health and fitness, legal, education and math, science. Needs a shared "not professional advice" guardrail and source-citation rule. Education and math fits Morgan's stated goal of relearning math (sympy, Lean, Math-Verify, FSRS spaced repetition, math models).
4. **Media & Language Studio**: images, 3D and CAD, voice and audio, music, translation. Optionally move Creation's "[video]" entries here, since Creation already has 60 rows. Remember Aqua's no-audio-models rule for hosted modes.

## Environment variable names
| Name | Use | Aqua reads it as |
|---|---|---|
| GEMINI_API_KEY | Gemini answers (gemini-3.5-flash-lite) | AQUA_GEMINI_KEY |
| GROQ_API_KEY | Groq answers (qwen/qwen3.8-27b) | AQUA_GROQ_KEY |
| OPENROUTER_API_KEY | OpenRouter (free models unreliable) | AQUA_OPENROUTER_KEY |
| TAVILY_API_KEY | Web search, primary (planned) | TAVILY_API_KEY |
| BRAVE_API_KEY | Brave web search (optional) | AQUA_BRAVE_KEY |
| FINNHUB_API_KEY | Market data, primary (planned) | FINNHUB_API_KEY |
| ALPHAVANTAGE_API_KEY | Market data, backup (planned) | ALPHAVANTAGE_API_KEY |
| ODDS_API_KEY | Sports odds, display only (planned) | ODDS_API_KEY |
| FIREBASE_SERVICE_ACCOUNT_JSON | Firestore memory, server-only (planned) | FIREBASE_SERVICE_ACCOUNT_JSON |

## How to run Aqua (summary of README.md)
Python 3.12+. git clone the private repo, then bash scripts/setup.sh (makes .venv, installs cryptography, runs tests) and bash scripts/run.sh (starts on http://127.0.0.1:3741, maps keys in-process). The unlock code is printed fresh at each start; never share it. Remote access only via SSH tunnel or Tailscale. Tests: PYTHONPATH=core:tests python tests/operation_suite.py.
