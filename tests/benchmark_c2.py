"""Fixed synthetic tasks, no outbound traffic, no credentials or user data."""

import json, re, resource, sys, time, statistics
from runtime_test import Runtime, Store
from providers import LocalModel
from unittest.mock import patch

model = LocalModel(sys.argv[1] if len(sys.argv) > 1 else None)
rt = Runtime(Store(":memory:"), model, web=True)
samples = [
    ("math", "What is 17 percent of 350?", r"(?<![\d.])59\.5(?!\d)"),
    ("logic", "All pears are fruits. All fruits are plants. Are all pears plants?", r"^\s*yes\b"),
    ("debug", "Fix this Python syntax:\nif ready\n    print(1)", r"if ready:\s+print\(1\)"),
    ("csv", "Total each column in this CSV:\nTeam,Units\nA,12\nB,39", r"\b51\b"),
    (
        "document",
        "Extract evidence from this document: Jan 20\nFeb 31\nMarch 58",
        r"L3\b.*March 58",
    ),
    ("access", 'Check HTML: <img src="icon.png">', r"\balt\b"),
    ("map", "Distance between 0,0 and 0,90", r"10,?00[078]"),
    ("source", "Find in the file core/router.py classify", r"def classify\("),
    (
        "project",
        "Build and test a calculator with design research",
        r"(?s)<form>.*<output.*onsubmit",
    ),
    ("catalog", "Find PDF in our catalog", r"PDF\.js"),
    ("research", "Find papers about coral reefs", r"10\.1234/test"),
]
item = {"DOI": "10.1234/test", "title": ["Coral reefs in a synthetic test"]}


def fake(url, stop):
    return {"message": {"items": [item]} if "?" in url else item}


for label in (["direct"] if model.engine else []) + ["routed"]:
    trials = []
    for name, q, pattern in samples:
        times = []
        cpus = []
        checks = []
        for rep in range(1 if label == "direct" else 5):
            tick = time.perf_counter()
            cpu = time.process_time()
            if label == "direct":
                value = model.generate(
                    "Answer concisely. Include the requested result.", q, 48, lambda: False
                )
                calls = 1
                steps = []
            else:
                with patch("network.transfer", fake):
                    approval = rt.preview(q, "Surge")
                    key = rt.start(q, ticket=approval.get("ticket"))
                    while key in rt.active:
                        time.sleep(0.0005)
                run = rt.snapshot(key)
                assert run["state"] == "complete", (name, run["error"])
                value = run["result"]
                calls = run["model_calls"]
                steps = list(run["tasks"])
            times.append(round(1000 * (time.perf_counter() - tick), 2))
            cpus.append(round(1000 * (time.process_time() - cpu), 2))
            checks.append(bool(re.search(pattern, value, re.I)))
        trials.append(
            dict(
                case=name,
                steps=steps,
                passed=sum(checks),
                n=len(checks),
                ms=times,
                cpu_ms=cpus,
                model_calls_per_trial=calls,
            )
        )
        print(
            label,
            name,
            sum(checks),
            len(checks),
            statistics.median(times),
            file=sys.stderr,
            flush=True,
        )
    print(
        json.dumps(
            dict(
                route=label,
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                results=trials,
            )
        ),
        flush=True,
    )
