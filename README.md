# Aqua

Aqua is a personal AI assistant built by Morgan (GitHub: morgandev-e). You chat with **Aqua Core**, a "boss" AI that plans the work, hands parts of it to specialist agents, checks their answers and shows you the result. It answers with free AI models (Gemini, Groq, OpenRouter free models) and switches to another free model if one is busy. Over 200 built-in tools (math, finance, documents, code checks, charts) run with no AI model at all.

## Try it

**Live link:** https://morgandev-e.github.io/aqua-ai/ *(the site is on GitHub Pages; Aqua's "brain", the API server, is being moved to Render, so until then the page loads but can't answer)*

**You need an access code.** Aqua is not open to everyone. Morgan gives each friend their own guest code, and can turn any code off at any time. After 10 wrong tries from one connection, unlocking is paused for a while.

## How it's built (short)

- The web page (plain HTML/JS) lives in this repo and is published to GitHub Pages. It holds no keys or secrets.
- The server (`core/serve_public.py`, Python) runs on Render's free plan. AI keys and the admin code exist only as Render environment variables, never in this repo.
- Saved chats/runs and guest codes are kept in Firestore (server-only access; only hashes of guest codes are stored).
- Running it yourself on one computer: see [docs/SETUP.md](docs/SETUP.md).

## License

**All rights reserved.** There is no open-source license. You may look at the code here, but you may not copy, modify, redistribute or reuse it without written permission from the owner (morgandev-e).
