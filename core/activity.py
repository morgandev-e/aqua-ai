"""In-memory activity journal for the live Network view.

Generic, reusable hop events. Any producer (the step scheduler today, a future
orchestrator / worker pool / checker) calls Activity.emit(); the UI polls
Activity.since(cursor) through the authenticated /core "activity" op.

Event schema (all fields JSON-safe; only ids, names, sizes and timings, never
step contents or secrets):
  seq     int   monotonically increasing cursor (1, 2, 3 ...)
  ts      float unix time in seconds
  type    str   agent_move | file_move | step_start | step_end | run_start | run_end | error
  run     str   run id ("" when not tied to a run)
  agent   str   agent id, e.g. "plan@1a2b3c4d" ("" for pure file moves)
  role    str   human role label, e.g. "Bounded planner"
  from    {"dept": str, "room": str}   source; dept "core" means Aqua Core
  to      {"dept": str, "room": str}   target
  file    str   file / artifact name for file_move ("" otherwise)
  bytes   int|None  size of the moved file / produced output
  ms      float|None duration for step_end
  status  str   running | complete | failed | cancelled | ...
  detail  str   short safe text (<= 160 chars)
"""

import itertools
import threading
import time
from collections import deque

TYPES = ("agent_move", "file_move", "step_start", "step_end", "run_start", "run_end", "error")
CORE = {"dept": "core", "room": "core"}


def place(room):
    """Map a room id like 'engineering.backend' to a {dept, room} endpoint."""
    if not room or room == "core":
        return dict(CORE)
    room = str(room)[:80]
    return {"dept": room.split(".")[0], "room": room}


class Activity:
    def __init__(self, size=5000):
        self.lock = threading.Lock()
        self.events = deque(maxlen=size)
        self.counter = itertools.count(1)
        self.last = 0

    def emit(self, type, run="", agent="", role="", source=None, target=None, file="",
             bytes=None, ms=None, status="", detail=""):
        if type not in TYPES:
            raise ValueError("Unknown activity type.")
        with self.lock:
            self.last = next(self.counter)
            event = {
                "seq": self.last, "ts": round(time.time(), 3), "type": type,
                "run": str(run)[:32], "agent": str(agent)[:64], "role": str(role)[:80],
                "from": place(source), "to": place(target), "file": str(file)[:120],
                "bytes": bytes if isinstance(bytes, int) else None,
                "ms": ms if isinstance(ms, (int, float)) else None,
                "status": str(status)[:20], "detail": str(detail)[:160],
            }
            self.events.append(event)
            return event

    def since(self, cursor=0, limit=500):
        if not isinstance(cursor, int) or isinstance(cursor, bool) or cursor < 0:
            raise ValueError("Expected a non-negative cursor.")
        limit = max(1, min(int(limit), 2000))
        with self.lock:
            rows = [e for e in self.events if e["seq"] > cursor]
            dropped = bool(self.events) and cursor and self.events[0]["seq"] > cursor + 1
            return {"cursor": self.last, "events": rows[-limit:], "truncated": len(rows) > limit or bool(dropped)}
