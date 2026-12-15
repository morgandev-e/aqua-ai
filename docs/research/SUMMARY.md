# Aqua: open-source agents, frameworks, models, tools and data APIs

Generated 2026-12-15 (Africa/Nairobi). Full data: catalog.csv (1130 rows). Excluded items with reasons: excluded.csv (182 rows). Re-runnable scripts and raw API responses are in work/.

## 1. Where the 12 departments came from

Source: **/workspace/aqua-run/aqua/aqua/office.js** (the "department(...)" calls, newest copy; edited 2026-12-14). I found no conflicting list. The same 12 are confirmed by START-HERE.md ("208 callable operation contracts, across the original 12 departments"), RELEASE.md and PHASE-C.md ("17 registered functions span 12 departments"), and by lab.js, which builds its department buttons from office.js. /workspace/aqua-run/aqua/aqua/catalog/screen.csv has lower-case groups that match the 12 plus agency-profile categories (Engineering, Marketing, Sales and so on); those are persona categories, not departments.

The 12: Intelligence & orchestration, Research & discovery, Product & design, Engineering & architecture, Debugging & reliability, Quality & evaluation, Knowledge & memory, Documents & data, Creation & artifacts, Integrations & tool platform, Security privacy & governance, Operations & continuous improvement. Each has 7 to 9 rooms in office.js (for example Creation has Reports, Documents, Presentations, Charts, Website prototypes, Graphics, Media editing, Export, Versioning).

**Gap worth knowing:** Aqua's own manifest (aqua_local.json) says her "primary specialty: Finance, economics and business", yet none of the 12 departments is about finance. I therefore added Finance & markets as a proposed 13th department (section 5).

## 2. Counts

Total 1130 catalog rows: 717 in the 12 departments, 413 in Finance and the extra fields. By category: library 405, tool 402, data-api 112, model 85, agent 68, framework 58. 119 entries are copyleft (GPL/LGPL/AGPL/MPL/EPL) and are flagged in license_notes.

| Department | Entries | Build first |
|---|---|---|
| Intelligence & orchestration | 55 | 10 |
| Research & discovery | 70 | 10 |
| Product & design | 46 | 10 |
| Engineering & architecture | 54 | 10 |
| Debugging & reliability | 60 | 10 |
| Quality & evaluation | 80 | 10 |
| Knowledge & memory | 57 | 10 |
| Documents & data | 51 | 10 |
| Creation & artifacts | 60 | 10 |
| Integrations & tool platform | 78 | 10 |
| Security, privacy & governance | 54 | 10 |
| Operations & continuous improvement | 52 | 10 |

Reaching 50 honestly: every department reached 50 except **Product & design (46)**, where Python-callable, maintained open-source design agents are genuinely scarce (and 12 of its entries are JavaScript front-end libraries for Aqua's UI, flagged as not Python-callable). Counts are mostly libraries and tools, not "agents": there are only 68 agent and 58 framework rows in total. Quality (80) is inflated by useful but small pytest-style plugins; Integrations (78) by model-serving runtimes and model weights. Stricter ranking would cut about a quarter of those.

## 3. Top 10 build-first picks per department (ranked; reasons are in catalog.csv)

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

## 4. Field coverage beyond the 12 departments

Each field below lists its top picks (full list and build_first flags in catalog.csv, column "field"). "Dept" is the nearest existing Aqua department; "New" is the department I propose.

| Field | Entries | Dept | New | Top picks |
|---|---|---|---|---|
| Calendar & email | 21 | Integrations & tool platform | - | icalendar, caldav, google-api-python-client, himalaya, imap_tools |
| Finance & markets | 98 | Documents & data | Finance & Markets | yfinance, OpenBB, FRED API (St. Louis Fed), SEC EDGAR APIs, edgartools |
| Weather & climate | 22 | Research & discovery | Life & World Services | Open-Meteo API, US National Weather Service API, open-meteo/python-requests, MET Norway Locationforecast, Herbie |
| Sports & betting odds | 17 | Research & discovery | Life & World Services | The Odds API, football-data.org, football-data.co.uk historical odds, Kalshi API, nflreadpy |
| News & current events | 14 | Research & discovery | Life & World Services | GDELT Project APIs, miniflux/v2, The Guardian Open Platform, Hacker News API, BERTopic |
| Travel | 19 | Research & discovery | Life & World Services | osrm-backend, valhalla, OpenSky Network API, Amadeus for Developers (Self-Service), holidays |
| Maps & places | 22 | Tools | Life & World Services | osmnx, Nominatim public API, Nominatim, geopy, Overpass API public instances |
| Health & fitness | 19 | Knowledge & memory | Specialist Domains | openFDA, NCBI E-utilities (PubMed), USDA FoodData Central, Open Food Facts API, wger |
| Legal | 18 | Research & discovery | Specialist Domains | CourtListener REST API, GovInfo API, eyecite, Caselaw Access Project, Federal Register API |
| Education & math | 25 | Knowledge & memory | Specialist Domains | sympy, lean4, Math-Verify, py-fsrs, Qwen/Qwen2.5-Math-7B-Instruct |
| Science | 20 | Research & discovery | Specialist Domains | PubChem PUG REST, UniProt REST API, astropy, rdkit, NASA Open APIs |
| Shopping & price tracking | 13 | Research & discovery | Life & World Services | changedetection.io, extruct, Open Prices (Open Food Facts), eBay Browse API, price-parser |
| Translation & languages | 12 | Documents & data | Media & Language Studio | argos-translate, LibreTranslate, CTranslate2, google/madlad400-3b-mt, lingua-py |
| Voice & audio | 25 | Tools | Media & Language Studio | faster-whisper, whisper.cpp, sherpa-onnx, piper1-gpl, silero-vad |
| Images | 15 | Creation & artifacts | Media & Language Studio | stable-diffusion.cpp, microsoft/Florence-2-large, ultralytics, immich, nunchaku |
| 3D & CAD | 15 | Creation & artifacts | Media & Language Studio | trimesh, three.js, cadquery, openscad, pyvista |
| Home & IoT | 14 | Integrations & tool platform | Life & World Services | home-assistant/core, paho.mqtt.python, mosquitto, zigbee2mqtt, frigate |
| Recipes & food | 8 | Research & discovery | Life & World Services | recipe-scrapers, mealie, TheMealDB, ingredient-parser, kitchenowl |
| Music | 16 | Tools | Media & Language Studio | MusicBrainz API, music21, ACE-Step, ListenBrainz API, pretty-midi |

Fields already covered inside the 12 departments (not repeated above): documents and PDFs, spreadsheets and data analysis, OCR (Documents & data); memory and RAG (Knowledge & memory); academic papers (Research & discovery); computer-use and browser agents, MCP and sandboxes (Integrations & tool platform); security (Security); coding (Engineering); video editing (Creation & artifacts, tagged "[video]", 33 entries); design (Product & design).

**Betting odds, honestly:** there is no free, legal, full-coverage live odds feed. The Odds API has a free plan of 500 credits per month (verified on its page), which is enough for a hobby dashboard, not a product. football-data.org is free for non-commercial use (10 calls per minute, verified), and as far as I know its free tier has no odds (not verified). football-data.co.uk has free historical odds as CSV. API-Football includes odds on the free plan but only 100 requests per day (verified). Prediction markets (Kalshi, Polymarket read-only) give probabilities rather than bookmaker odds and have their own regional/legal limits. I excluded OddsPortal-style scrapers. Aqua should display odds and never place bets; legality varies by US state.

**Fields where open source is weak:** shopping and price tracking (no open price-history source; use changedetection.io on pages you are allowed to fetch, official retailer APIs, schema.org markup, and Open Prices), music generation (only ACE-Step is Apache-licensed; most strong models are non-commercial), and health/legal (data APIs are good, medical/legal LLMs are research-grade; always show a not-advice notice).

## 5. Proposed new departments

1. **Finance & markets** (98 entries): Aqua's declared specialty. Covers market data, filings, portfolio and risk, forecasting, backtesting, accounting and business analysis. Hard rule: analysis and paper trading only; no auto-execution.
2. **Life & World Services**: weather, sports and odds, news, travel, maps and places, shopping, recipes, home and IoT. Mostly free data APIs with small tool wrappers, so it is cheap to build.
3. **Specialist Domains**: health and fitness, legal, education and math, science. Needs a shared "not professional advice" guardrail and source-citation rule. Education and math fits Morgan's stated goal of relearning math (sympy, Lean, Math-Verify, FSRS spaced repetition, math models).
4. **Media & Language Studio**: images, 3D and CAD, voice and audio, music, translation. Optionally move Creation's "[video]" entries here, since Creation already has 60 rows. Remember Aqua's no-audio-models rule for hosted modes.

## 6. Notable exclusions (all in excluded.csv with reasons)

182 candidates failed verification: 105 no commit/release/PyPI upload in about 12 months, 39 archived, 21 licence problems or unresolved, 13 repo not found, 4 model weights not redistributable or undeclared.

- **Archived (surprises):** microsoft/autogen (superseded by Microsoft Agent Framework, which is listed), huggingface/text-generation-inference, TabbyML/tabby, vanna-ai/vanna, kuzudb/kuzu, langchain-ai/open_deep_research and local-deep-researcher, Azure/PyRIT, protectai/llm-guard, rhasspy/piper (moved to a GPL fork, listed), bytedance/UI-TARS and UI-TARS-desktop, google/pytype.
- **Licence:** AutoGPT (platform is Polyform Shield), meilisearch (Business Source Licence text in main LICENSE), soda-core (Elastic), lakeFS (BSL text), MinerU (custom additions), WrenAI (multi-licence by folder), AI-Scientist (Responsible-AI source licence), OmniParser (CC-BY code and AGPL weights), PurpleLlama (Llama licence), Tandoor (Commons Clause text), and **ProsusAI/finbert, which is CC-BY-NC-SA** (I had assumed Apache; the model card disagreed).
- **Quiet but widely used libraries cut by the strict 12-month rule:** python-docx, python-pptx, jinja2, Real-ESRGAN, Segment Anything v1, ControlNet, bark, gpt4all, one-api, stable-diffusion-webui, transitions, radon. They still work; re-admit them if you value stability over recent commits. For documents and slides, Aqua still needs a maintained route: use typst, pandoc, WeasyPrint or XlsxWriter, or accept python-docx/python-pptx knowingly.
- **Never listed (excluded by policy from my own knowledge; not re-fetched this run):** n8n, Remotion, vectorbt (Commons Clause), Dify and Open WebUI (modified licences), Sentry server (FSL), Llama, Gemma and Codestral weights, FLUX.1-dev, SDXL/SD3.5 (RAIL or community licences), CogVideoX-5B, XTTS, MusicGen, NLLB/SeamlessM4T, Moirai, DeepSeek-Coder, and scrapers that break site terms (nba_api, pybaseball, soccerdata, scholarly, ddgs, FastF1, garminconnect). Verify before relying on this negative list.

## 7. Ideas Morgan may not have considered

- Finance & markets as its own department (Aqua's declared specialty). Prediction-market probabilities as an honest alternative to scraped betting odds.
- On-device speech and models for the iPhone XS Max: sherpa-onnx and mlc-llm are the realistic starting points; Maestro can drive iOS UI tests.
- DBOS or Temporal-style durable workflows instead of hand-rolled checkpoints; OpenTimelineIO for video edit lists; mteb to benchmark embedders before choosing one; FSRS spaced repetition plus Math-Verify and Lean for a math tutor; changedetection.io for price and restock alerts; A2A and MCP as the agent-to-agent standard so Aqua's departments can talk to outside agents later.

## 8. Methodology and limits

- **Verified from the source, 2026-12-15:** for every GitHub repo I queried GitHub GraphQL for licence (SPDX), archived flag, last commit on the default branch, latest release and star count. Activity = newest of last commit on the default branch, latest GitHub release and PyPI upload (last_activity shows the date, the commit date and the PyPI upload date); cut-off 2025-12-01. Where GitHub said "Other/none" I read the LICENSE text myself and recorded the result in license_notes. For models I used the Hugging Face model-card licence tag. PyPI names were checked for existence. Stars are recorded only for GitHub repos (fetched), not for models or APIs.
- **README check:** for entries that claim OpenAI-compatible or LiteLLM backends I scanned the README for backend keywords; 24 entries show "backend support unverified" in the integration column. That is a weaker check than running them.
- **Data APIs (112):** I checked each docs URL is reachable (a few returned 403/timeouts to my fetcher and are marked). Only 24 have their stated limits confirmed on the live docs page; the rest carry a "numbers recalled, NOT verified" tag in caveats. One correction made from verification: CourtListener allows only 5 requests/min, 50/hour, 125/day on a free token (I had assumed 5,000/hour).
- **Not done:** I did not install or execute any tool, and I recorded no benchmarks. what_it_does, integration mode, hardware notes and the real-tool versus mixed label are my judgement from knowing each project plus the verified metadata; treat them as a starting point. "mixed" marks real code whose behaviour is mostly role prompts or which is research/demo grade; no pure persona-prompt packs are listed (Aqua already holds 283 agency profiles). Ranking is by my view of usefulness to Aqua (Python core, free-tier APIs, no GPU on this box: 8 CPUs, 15 GB RAM), not by stars.
- **Licence caution:** a GitHub licence field does not cover bundled data, model weights or enterprise folders; those are noted where I found them. This is not legal advice. Flagged copyleft (GPL/AGPL) tools are safest behind a subprocess or HTTP boundary.
