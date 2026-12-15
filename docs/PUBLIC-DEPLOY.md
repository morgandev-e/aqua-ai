# Public deploy: site on GitHub Pages, API on Render

- **Site:** https://morgandev-e.github.io/aqua-ai/ — built by `.github/workflows/pages.yml` with `scripts/build_pages.py` on every push to main. Only the allow-listed frontend files (`core/public_assets.py`) plus `config.js` are published.
- **API ("brain"):** `core/serve_public.py` on Render's free plan, described by `render.yaml`, started by `scripts/render_entrypoint.sh` with `--retry --fallback` (free models only).
- **Point the site at the API:** edit the one line in `config.js` (`apiBase`). It is `null` until the Render service is live: the site then shows "Aqua isn't live yet", makes no API calls and never sends a code anywhere (CSP `connect-src 'self'`). Set it to the exact https:// address Render gives the service.
- **Secrets:** only as Render environment variables (`sync: false` in render.yaml): AQUA_ADMIN_CODE (19+ characters; the server refuses to start with a shorter one), GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, FIREBASE_SERVICE_ACCOUNT_JSON. Never in the repo or the site.

## Access
- Unlock with the admin code or a friend's guest code. The server returns a signed session token (30 days) that the browser keeps in localStorage and sends as `Authorization: Bearer`. No cookies, so it works on iPhone Safari, which blocks third-party cookies.
- Admin: Control Center → Execution → **Guest codes**: type a name, **Create code** (shown once), **Turn off** to revoke (that friend is signed out at once). Only SHA-256 hashes of guest codes are stored (Firestore collection `aqua_guests`).
- Guests see and control only their own runs. Vault, activity journal and guest admin are admin-only. Guests share a daily budget of model runs (AQUA_GUEST_DAILY_RUNS, default 150) plus 30 runs per guest per hour.
- 10 wrong codes from one client IP in 15 minutes pause unlocking for that IP for 15 minutes. Rate limits: 240 requests/min per IP, 120/min per session. Lockout and rate-limit counters are in memory, so they reset when Render restarts the service (e.g. after it sleeps).
- Client IP on Render: Cloudflare's `CF-Connecting-IP`, else the edge-added `X-Forwarded-For` entry (third from the right); the client-controlled left-most entry is never trusted.
- CORS: only `AQUA_ALLOWED_ORIGIN` (https://morgandev-e.github.io). Rotating AQUA_ADMIN_CODE signs every session out.

## Storage
Render's free disk is temporary. Runs (`aqua_runs`) and guest codes (`aqua_guests`) live in Firestore when FIREBASE_SERVICE_ACCOUNT_JSON is set, and reload on every start. The evidence vault is still in memory on Render (lost on restart).
