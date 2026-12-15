"""Aqua benchmark: real tasks through the real Runtime, scored automatically.

Usage (from the project folder, venv python):
  python bench/run.py --provider gemini,gemini-3.5-flash-lite,text+reasoning+code [--provider ...]
                      [--mode Deep] [--only coding,math] [--pause 4] --out /path/result.json
Runs in-process with an in-memory run store, so no saved runs are created.
Keys are read from the environment (GEMINI_API_KEY ...) and mapped in-process to AQUA_*_KEY;
they are never printed or written.
"""
import argparse, json, os, re, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))

for name in ("gemini", "groq", "openrouter", "tavily", "finnhub", "alphavantage", "odds"):
    value = os.environ.get(name.upper() + "_API_KEY", "")
    if value and not os.environ.get("AQUA_" + name.upper() + "_KEY"):
        os.environ["AQUA_" + name.upper() + "_KEY"] = value

from runtime import Runtime, Store  # noqa: E402
from providers import configured  # noqa: E402

NUM = re.compile(r"-?\d+(?:\.\d+)?")


def numbers(text):
    return [float(m) for m in NUM.findall(re.sub(r"(?<=\d),(?=\d{3})", "", text))]


def code_from(text):
    fence = chr(96) * 3
    blocks = re.findall(fence + r"(?:python|py)?\s*\n?(.*?)" + fence, text, re.S)
    if blocks:
        return "\n\n".join(blocks)
    i = text.find("def ")
    return text[i:] if i >= 0 else text


def run_python(code, tests):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "t.py"
        f.write_text(code + "\n\n" + tests + "\n")
        try:
            p = subprocess.run([sys.executable, "-I", str(f)], cwd=d, capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            return False, "timeout"
        return p.returncode == 0, (p.stderr.strip().splitlines() or [""])[-1][:160]


def finnhub_price(symbol):
    key = os.environ.get("FINNHUB_API_KEY", "")
    if not key:
        return None
    req = urllib.request.Request("https://finnhub.io/api/v1/quote?symbol=" + symbol, headers={"X-Finnhub-Token": key})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.load(r)
    return data.get("c") or None


def check(c, text):
    t = text or ""
    kind = c["type"]
    if kind == "contains_any":
        return any(v.lower() in t.lower() for v in c["values"]), ""
    if kind == "must_include":
        missing = [v for v in c["values"] if v.lower() not in t.lower()]
        return not missing, ("missing " + ", ".join(missing)) if missing else ""
    if kind == "regex":
        return bool(re.search(c["pattern"], t)), ""
    if kind == "number":
        ok = any(abs(n - c["value"]) <= c["tol"] + 1e-9 for n in numbers(t))
        return ok, "" if ok else "expected " + str(c["value"])
    if kind == "cites":
        return bool(re.search(r"https?://\S+|doi\.org/\S+", t)), ""
    if kind == "words":
        n = len(re.findall(r"[A-Za-z0-9'’-]+", t))
        return c["min"] <= n <= c["max"], str(n) + " words"
    if kind == "bullets":
        n = len([l for l in t.splitlines() if re.match(r"^\s*(?:[-*•]|\d+[.)])\s+\S", l)])
        return n == c["count"], str(n) + " bullets"
    if kind == "sentences":
        body = re.sub(r"\s+", " ", t.strip())
        n = len([s for s in re.split(r"(?<=[.!?])\s+", body) if re.search(r"\w", s)])
        return n == c["count"], str(n) + " sentences"
    if kind == "python_tests":
        return run_python(code_from(t), c["tests"])
    if kind == "live_quote":
        try:
            price = finnhub_price(c["symbol"])
        except Exception:
            price = None
        if not price:
            return False, "no reference quote"
        ok = any(abs(n - price) <= price * c["tol_pct"] / 100 for n in numbers(t))
        return ok, "reference %.2f" % price
    raise ValueError(kind)


def wait(rt, key, limit=240):
    end = time.time() + limit
    while time.time() < end:
        if key not in rt.active:
            return rt.snapshot(key)
        time.sleep(0.05)
    rt.cancel(key)
    time.sleep(0.5)
    return rt.snapshot(key)


def run_task(rt, task, mode):
    prompt, m = task["prompt"], task.get("mode", mode)
    t0 = time.time()
    try:
        info = rt.preview(prompt, m, True)
        if info.get("blocked"):
            return dict(state="blocked", error=info["blocked"], result="", calls=0, ms=0, kind=info.get("kind"))
        key = rt.start(prompt, m, ticket=info.get("ticket"))
        run = wait(rt, key)
    except Exception as exc:  # planner rejections are part of the score
        return dict(state="rejected", error=str(exc)[:200], result="", calls=0, ms=round((time.time() - t0) * 1000), kind="")
    return dict(state=run["state"], error=run.get("error", ""), result=run.get("result", "") or "",
                calls=run.get("model_calls", 0), ms=run.get("ms", 0), kind=run.get("kind"),
                destination=run.get("destination", ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", action="append", default=[])
    ap.add_argument("--mode", default="Deep")
    ap.add_argument("--only", default="")
    ap.add_argument("--ids", default="")
    ap.add_argument("--pause", type=float, default=4)
    ap.add_argument("--web", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    tasks = json.loads((ROOT / "bench" / "tasks.json").read_text())
    if a.only:
        tasks = [t for t in tasks if t["category"] in a.only.split(",")]
    if a.ids:
        tasks = [t for t in tasks if t["id"] in a.ids.split(",")]
    rt = Runtime(Store(":memory:"), adapters=configured(a.provider), web=a.web)
    rows = []
    for i, task in enumerate(tasks):
        out = run_task(rt, task, a.mode)
        results = [check(c, out["result"]) for c in task["checks"]]
        score = sum(1 for ok, _ in results if ok) / len(results)
        rows.append(dict(id=task["id"], category=task["category"], scored=task.get("scored", True), score=score,
                         checks=[dict(type=c["type"], ok=ok, note=n) for c, (ok, n) in zip(task["checks"], results)],
                         **{k: out[k] for k in ("state", "kind", "calls", "ms")},
                         error=out["error"], result=out["result"][:1500]))
        print("%-18s %-9s %-10s score=%.2f calls=%s %s" % (task["id"], out["state"], out.get("kind") or "", score, out["calls"],
              ("err: " + out["error"][:90]) if out["error"] else ""), flush=True)
        if i + 1 < len(tasks):
            time.sleep(a.pause if out["calls"] else 0.2)
    cats = {}
    for r in rows:
        if r["scored"]:
            cats.setdefault(r["category"], []).append(r["score"])
    summary = {c: round(100 * sum(v) / len(v), 1) for c, v in cats.items()}
    allscored = [r["score"] for r in rows if r["scored"]]
    summary["overall"] = round(100 * sum(allscored) / len(allscored), 1)
    report = dict(label=a.label, when=time.strftime("%Y-%m-%d %H:%M:%S %Z"), providers=[p.rsplit(",", 1)[0] for p in a.provider],
                  mode=a.mode, summary=summary, tasks=rows)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps(summary))
    rt.pool.shutdown(wait=False)


if __name__ == "__main__":
    main()
