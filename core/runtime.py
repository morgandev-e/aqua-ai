"""Single-owner, single-process scheduler. Only the coordinator commits outputs."""

import hashlib
import json
import os
import secrets
import sqlite3
import threading
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from network import RemoteError, meter, public_query, redact, research
from providers import Approved, Chain, LocalModel, ProviderError, ProviderResponseError, is_free
from router import capability, validate
from skills import MODEL_STEPS, ROLES, plan, work
import capabilities
from evidence import Vault
from activity import Activity
import statement_source
import merger
import securities
import monte_carlo
import market_risk
import portfolio_quant
import portfolio_lab
import validation_lab
import strategy_lab
import claim_review
import visuals


RUN_LIMIT = 1000  # saved runs kept in runs.db; nothing is ever deleted automatically
RUN_WARN = 900    # 90%: the chat and Control Center show a warning from here on


class RunLimitError(ValueError):
    """The saved-run store is full. The message is shown to the user as-is."""


def storage(count):
    return dict(saved=count, limit=RUN_LIMIT, warnAt=RUN_WARN, warning=count >= RUN_WARN, full=count >= RUN_LIMIT)


class Store:
    def __init__(self, path, db=None):
        self.memory = {}
        self.db = db if db is not None else sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, record TEXT)")
        self.vault = Vault(self.db)

    def save(self, r):
        if r.get("temporary"):
            now = time.monotonic()
            self.memory = {k: v for k, v in self.memory.items() if v[0] > now}
            if len(self.memory) >= 12 and r["id"] not in self.memory:
                self.memory.pop(min(self.memory, key=lambda k: self.memory[k][0]))
            self.memory[r["id"]] = (now + 180, json.dumps(r))
            return
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO runs VALUES (?,?)", (r["id"], json.dumps(r)))

    def get(self, key):
        if key in self.memory:
            expires, data = self.memory[key]
            if expires > time.monotonic():
                return json.loads(data)
            del self.memory[key]
        row = self.db.execute("SELECT record FROM runs WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("Unknown run.")
        return json.loads(row[0])

    def count(self):
        return self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]

    def all(self):
        return [
            json.loads(row[0])
            for row in self.db.execute("SELECT record FROM runs ORDER BY rowid DESC")
        ]

    def remove(self, key):
        if self.memory.pop(key, None):
            return
        with self.db:
            self.db.execute("DELETE FROM runs WHERE id=?", (key,))


class Runtime:
    def __init__(self, store, model=None, dispatch=work, web=False, adapters=(), *, fallback=False, retry=False):
        # fallback/retry are opt-in launcher flags; both are shown in the approval and bound to its ticket
        self.web, self.adapters, self.fallback, self.retry = web, adapters, fallback, retry
        self.grants = {}
        self.source_grants = {}
        self.store, self.model, self.dispatch = store, model or LocalModel(), dispatch
        self.lock = threading.RLock()
        self.active = {}
        self.busy = 0
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.activity = Activity()
        for r in store.all():
            if r["state"] == "running":
                r["state"] = "interrupted"
                for e in r["events"]:
                    if e["status"] == "running":
                        e["status"] = "interrupted"
                store.save(r)

    def preview(self, request, mode, external=False):
        kind, body, tasks = plan(request.strip(), mode)
        required = capability(body) if kind in ("answer", "coding") else kind
        loaded = bool(self.model.engine)
        info = dict(
            kind=kind,
            roles=[ROLES[s][1] for s in tasks],
            usesModel=kind in ("answer", "coding"),
            loaded=loaded,
            capability=required,
            blocked="",
            destination="",
            calls=0,
            contracts=capabilities.preview(tasks, ROLES),
        )
        if kind == "merger_analysis" and body.strip().lower() not in ("help","template"):
            try:
                merger.parse(body)
            except ValueError as exc:
                info.update(blocked=str(exc)[:160])
        elif kind in strategy_lab.EXAMPLES and body.lower() not in ("help","template"):
            try:strategy_lab.parse(kind,body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind in validation_lab.EXAMPLES and body.lower() not in ("help","template"):
            try:validation_lab.parse(kind,body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind in portfolio_lab.EXAMPLES and body.lower() not in ("help","template"):
            try:portfolio_lab.parse(kind,body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind in portfolio_quant.EXAMPLES and body.lower() not in ("help","template"):
            try:portfolio_quant.parse(kind,body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind in market_risk.EXAMPLES and body.lower() not in ("help","template"):
            try:market_risk.parse(kind,body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind=="monte_carlo" and body.lower() not in ("help","template"):
            try:monte_carlo.parse(body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind in ("bond_valuation","options_pricing") and body.lower() not in ("help","template"):
            try: securities.parse(kind,body)
            except ValueError as exc: info.update(blocked=str(exc)[:160])
        elif kind == "statement_reviewed":
            info.update(blocked="Use Review figures on a completed saved source extraction.")
        elif kind == "claim_review" and body.strip().lower() not in ("help","template"):
            try:claim_review.parse(body)
            except ValueError as exc:info.update(blocked=str(exc)[:160])
        elif kind == "public_web":
            public_query(body)
            if not self.web or not os.getenv("AQUA_BRAVE_KEY"):
                info.update(blocked="Public web search requires --web and a server-side Brave key.")
            else:
                info.update(destination="api.search.brave.com", payload=body, calls=1)
        elif kind == "web":
            public_query(body)
            if not self.web:
                info.update(blocked="Public research is off. Restart the launcher with --web.")
            else:
                info.update(destination="api.crossref.org", payload=body, calls=4)
        elif kind in ("answer", "coding") and (not loaded or external):
            matches = [a for a in self.adapters if required in a.caps]
            if matches and external:
                # FREE ONLY: retries and switching are offered only when the first provider is free,
                # and only to free targets (providers.is_free). Anything else is sent once, as before.
                first_free = is_free(matches[0].provider, matches[0].model)
                free_others = [m for m in matches[1:] if is_free(m.provider, m.model)]
                if self.fallback and first_free and free_others:
                    # shown in the approval: these providers may answer if the first one fails
                    info.update(fallbacks=[m.label for m in free_others])
                if self.retry and first_free:
                    info.update(retries=2)
                info.update(
                    destination=matches[0].label,
                    payload=body,
                    calls=2 if kind == "coding" else len(tasks),
                )
            elif not loaded:
                info.update(
                    blocked="No matching model. Load a local GGUF or explicitly configure a server provider."
                )
        if kind == "answer" and info["destination"]:
            info["visualTools"] = visuals.status()  # what Aqua may contact if a chart helps
        if info["destination"]:
            with self.lock:
                now = time.monotonic()
                self.grants = {k: v for k, v in self.grants.items() if v[0] > now}
                if len(self.grants) >= 32:
                    self.grants.pop(next(iter(self.grants)))
                ticket = secrets.token_urlsafe(24)
                self.grants[ticket] = (
                    now + 90,
                    hashlib.sha256(request.encode()).digest(),
                    mode,
                    info["destination"],
                    tuple(info.get("fallbacks", ())),
                    int(info.get("retries", 0)),
                )
                info["ticket"] = ticket
        return info

    def start(self, request, mode="Surge", resume=None, ticket=None, temporary=False, _approved_statement=False):
        with self.lock:
            if len(self.active) >= 2:
                raise ValueError("Both run slots are occupied.")
            engine = self.model
            if resume:
                if self.store.get(resume).get("destination"):
                    raise ValueError("Network tasks require a new preview.")
                r = self.store.get(resume)
                if (
                    r["state"] not in ("interrupted", "cancelled", "failed")
                    or resume in self.active
                ):
                    raise ValueError("Cannot resume this run.")
            else:
                if not temporary and self.store.count() >= RUN_LIMIT:
                    raise RunLimitError(
                        f"Saved-run limit reached ({RUN_LIMIT} of {RUN_LIMIT}). Delete old runs in "
                        "Control Center → Execution to save new chats. Nothing was deleted."
                    )
                if (
                    mode not in ("Surge", "Deep", "Aqua")
                    or not isinstance(request, str)
                    or not 0 < len(request.strip()) <= 8000
                ):
                    raise ValueError("Expected a mode and 1–8000 characters.")
                kind, body, tasks = plan(request.strip(), mode)
                if kind == "statement_reviewed" and not _approved_statement:
                    raise ValueError("Use Review figures on a completed saved source extraction.")
                dest = ""
                if ticket:
                    grant = self.grants.pop(ticket, None)
                    if (
                        not grant
                        or grant[0] < time.monotonic()
                        or grant[1] != hashlib.sha256(request.encode()).digest()
                        or mode != grant[2]
                    ):
                        raise ValueError("Review this request again.")
                    dest = grant[3]
                    if kind in ("answer", "coding"):
                        engine = next(a for a in self.adapters if a.label == dest)
                        tries = grant[5] if len(grant) > 5 else 0
                        backups = [a for a in self.adapters if a.label in grant[4]] if len(grant) > 4 else []
                        if (tries or backups) and is_free(engine.provider, engine.model):
                            backups = [a for a in backups if is_free(a.provider, a.model)]
                            if tries:
                                engine, backups = Approved(engine, tries), [Approved(a, tries) for a in backups]
                            engine = Chain(engine, backups)
                if kind == "web" and (not self.web or dest != "api.crossref.org"):
                    raise ValueError("Approve research first.")
                if kind == "public_web" and (not self.web or not os.getenv("AQUA_BRAVE_KEY") or dest != "api.search.brave.com"):
                    raise ValueError("Approve configured public search first.")
                r = dict(
                    temporary=temporary,
                    destination=dest,
                    id=uuid.uuid4().hex,
                    kind=kind,
                    body=body,
                    mode=mode,
                    tasks=tasks,
                    outputs={},
                    events=[],
                    created=time.time(),
                    ms=0,
                    model_calls=0,
                    characters=len(body),
                    version=1,
                )
            validate(r["tasks"], ROLES)
            if len(r["events"]) >= 12:
                raise ValueError("Attempt budget exhausted.")
            r.update(state="running", error="")
            key = r["id"]
            self.store.save(r)
            self.activity.emit("run_start", run=key, status="running",
                               detail=r["kind"] + " · " + r["mode"] + (" · retry/resume" if resume else ""))
            signal = self.active[key] = threading.Event()
            threading.Thread(target=self.run, args=(r, signal, engine), daemon=True).start()
            return key

    def source_preview(self, key):
        with self.lock:
            r=self.store.get(key)
            if r["kind"]!="statement_source" or r["state"]!="complete" or r.get("temporary") or "source_extract" not in r["outputs"]:
                raise ValueError("Only completed saved source extractions can be reviewed.")
            manifest=json.loads(r["outputs"]["source_extract"])
            verified=statement_source.verify(r["body"],manifest)
            if verified!=r["outputs"].get("source_verify"):
                raise ValueError("Invalid source extraction")
            now=time.monotonic()
            self.source_grants={k:v for k,v in self.source_grants.items() if v[0]>now}
            if len(self.source_grants)>=16:
                self.source_grants.pop(next(iter(self.source_grants)))
            ticket=secrets.token_urlsafe(24)
            self.source_grants[ticket]=(now+600,key,verified)
            return {"ticket":ticket,"manifest":manifest}

    def source_approve(self,key,ticket,choices,metadata,approve):
        with self.lock:
            if approve is not True or not isinstance(ticket,str):
                raise ValueError("Explicit approval required")
            grant=self.source_grants.pop(ticket,None)
            if not grant or grant[0]<=time.monotonic() or grant[1]!=key:
                raise ValueError("Review expired or wrong run")
            r=self.store.get(key)
            if r["kind"]!="statement_source" or r["state"]!="complete" or r.get("temporary"):
                raise ValueError("Saved source run required")
            manifest=json.loads(r["outputs"]["source_extract"])
            if statement_source.verify(r["body"],manifest)!=grant[2]:
                raise ValueError("Source changed since review")
            package=statement_source.review_package(key,manifest,choices,metadata)
            statement_source.bind(package)
            request="statement-reviewed: "+json.dumps(package,separators=(",",":"),ensure_ascii=False)
            return self.start(request,r["mode"],_approved_statement=True)

    def cancel(self, key):
        with self.lock:
            if key in self.active:
                self.active[key].set()

    def remove(self, key):
        with self.lock:
            if key in self.active:
                raise ValueError("Stop the run before deleting it.")
            self.store.remove(key)
            self.source_grants={k:v for k,v in self.source_grants.items() if v[1]!=key}

    def run(self, r, signal, engine):
        start = time.monotonic()
        # model answers get 3 minutes (long answers, retries with backoff); local tools keep 60 s
        budget = 180 if r["kind"] in ("answer", "coding") else 60
        stop = lambda: signal.is_set() or time.monotonic() - start > budget
        pending = {}
        outputs = r["outputs"]

        def perform(name, args, event):
            def observe(sample):
                with self.lock:
                    if event["status"] == "running":
                        event.setdefault("requests", []).append(sample)
                        self.store.save(r)

            if stop():
                raise InterruptedError
            capabilities.authorize(name, r["kind"], r.get("destination", ""), engine, self.web)
            with self.lock:
                if stop():
                    raise InterruptedError
                if name in MODEL_STEPS and engine.engine:
                    r["model_calls"] += 1
                self.busy += 1
            scope = meter.set(observe)
            try:
                if r["kind"] in ("web", "public_web"):
                    expected = "api.crossref.org" if r["kind"] == "web" else "api.search.brave.com"
                    if r.get("destination") != expected or not self.web:
                        raise PermissionError
                    return research(name, r["body"], args, stop)
                value = self.dispatch(name, r["kind"], r["body"], args, engine, r["mode"], stop)
                if name == "manifest" and not value.startswith("Hi,"):
                    value += "\nPublic research: " + ("approval required" if self.web else "off")
                    value += (
                        " · Provider routes configured: "
                        + str(len(self.adapters))
                        + " · "
                        + str(self.busy)
                        + "/2 local worker slots in use."
                    )
                return value
            finally:
                meter.reset(scope)
                with self.lock:
                    self.busy -= 1

        try:
            while len(outputs) < len(r["tasks"]):
                with self.lock:
                    if stop():
                        raise InterruptedError
                    for name, deps in r["tasks"].items():
                        if (
                            name in outputs
                            or name in pending
                            or not all(d in outputs for d in deps)
                        ):
                            continue
                        if len(r["events"]) >= 12:
                            raise ValueError("Attempt budget reached.")
                        room, role = ROLES[name]
                        event = dict(
                            step=name,
                            contract={k: capabilities.CONTRACTS[name][k] for k in ("effect", "goal", "evidence", "limit")},
                            role=role,
                            room=room,
                            dependencies=deps,
                            status="running",
                            started=time.time(),
                            sequence=len(r["events"]) + 1,
                        )
                        if r.get("destination") and (
                            name in MODEL_STEPS or name in ("web", "citations", "public_search")
                        ):
                            event["destination"] = r["destination"]
                        r["events"].append(event)
                        self.store.save(r)
                        agent = name + "@" + r["id"][:8]
                        self.activity.emit("step_start", run=r["id"], agent=agent, role=role, target=room, status="running", detail=name)
                        self.activity.emit("agent_move", run=r["id"], agent=agent, role=role, target=room, status="running", detail=name)
                        for d in deps:
                            self.activity.emit("file_move", run=r["id"], role=role, source=ROLES[d][0], target=room,
                                               file=d + ".out", bytes=len(outputs[d].encode()), status="handoff", detail=d + " → " + name)
                        pending[name] = (
                            self.pool.submit(perform, name, {d: outputs[d] for d in deps}, event),
                            event,
                        )
                if not pending:
                    raise ValueError("Unresolved dependency.")
                ready, _ = wait(
                    [p[0] for p in pending.values()], timeout=0.1, return_when=FIRST_COMPLETED
                )
                with self.lock:
                    if stop():
                        raise InterruptedError
                    for name, (future, event) in list(pending.items()):
                        if future not in ready:
                            continue
                        try:
                            value = future.result()
                        except Exception as exc:
                            exc.aqua_step = name  # lets the error say which step failed
                            raise
                        if len(value) > 15000:
                            raise ValueError("Output budget exceeded.")
                        # Expand only when the parser reports a fault.
                        if name == "syntax" and value.startswith("Line "):
                            r["tasks"]["diagnose"] = ["syntax"]
                            validate(r["tasks"], ROLES)
                        if name == "diagnose" and value.startswith("Suggested repair"):
                            r["tasks"]["recheck"] = ["diagnose"]
                            validate(r["tasks"], ROLES)
                        if name == "evaluate" and value.startswith("Rejected"):
                            r["tasks"].update(
                                repair=["contract", "implement", "evaluate"],
                                retest=["examples", "repair"],
                            )
                            validate(r["tasks"], ROLES)
                        outputs[name] = value
                        event.update(
                            status="complete",
                            ms=round((time.time() - event["started"]) * 1000, 2),
                            size=len(value.encode()),
                        )
                        del pending[name]
                        self.store.save(r)
                        agent = name + "@" + r["id"][:8]
                        self.activity.emit("step_end", run=r["id"], agent=agent, role=event["role"], source=event["room"], target=event["room"],
                                           bytes=event["size"], ms=event["ms"], status="complete", detail=name)
                        self.activity.emit("file_move", run=r["id"], role=event["role"], source=event["room"], target="core",
                                           file=name + ".out", bytes=event["size"], status="returned", detail=name + " → Aqua Core")
                        self.activity.emit("agent_move", run=r["id"], agent=agent, role=event["role"], source=event["room"], target="core",
                                           status="complete", detail=name)
            state = "complete"
        except InterruptedError:
            state = "cancelled" if signal.is_set() else "failed"
            if not signal.is_set():
                r["error"] = "Time budget reached."
        except Exception as exc:
            state = "failed"
            r["error"] = (
                # the real cause: provider/model, HTTP status and reason (key-like text is redacted)
                ((exc.aqua_step.replace("_", " ").capitalize() + " step failed · ") if getattr(exc, "aqua_step", None) else "")
                + redact(str(exc))[:400]
                if isinstance(exc, (ProviderError, ProviderResponseError, RemoteError))
                else str(exc)[:160]
                if type(exc) == ValueError and not r["model_calls"]
                else (
                    "The generated function did not pass verification."
                    if "retest" in pending
                    else "Step failed. Check input and local resources."
                )
            )
        finally:
            with self.lock:
                if signal.is_set() and state == "complete":
                    state = "cancelled"
                signal.set()
                for future, event in pending.values():
                    future.cancel()
                    event["status"] = state
                r.update(state=state, ms=round(r["ms"] + (time.monotonic() - start) * 1000, 2))
                note = engine.attribution() if hasattr(engine, "attribution") else None
                if note:  # a retry or provider switch happened: keep it in the run record
                    r["answered_by"] = note
                for future, event in pending.values():
                    self.activity.emit("step_end", run=r["id"], agent=event["step"] + "@" + r["id"][:8], role=event["role"],
                                       source=event["room"], target=event["room"], status=state, detail=event["step"])
                if state == "failed":
                    # Failures are routed to the Debugging department so they show on its threads.
                    rooms = [e["room"] for e in r["events"] if e.get("status") in ("failed", "running")] or [e["room"] for e in r["events"][-1:]]
                    origin = rooms[-1] if rooms else "core"
                    self.activity.emit("error", run=r["id"], agent="debug@" + r["id"][:8], role="Failure triage",
                                       source=origin, target="debug.reproduce", status=state, detail=r.get("error", ""))
                self.activity.emit("run_end", run=r["id"], ms=r["ms"], status=state, detail=r["kind"])
                try:
                    self.store.save(r)
                finally:
                    self.active.pop(r["id"], None)

    def health(self):
        with self.lock:
            return dict(
                occupied=self.busy,
                free=2 - self.busy,
                runs=len(self.active),
                model=bool(self.model.engine),
                providers=[m.label for m in self.adapters],
                web=self.web,
                publicWeb=self.web and bool(os.getenv("AQUA_BRAVE_KEY")),
                storage=storage(self.store.count()),
            )

    def snapshot(self, key=None):
        with self.lock:
            records = [self.store.get(key)] if key else self.store.all()
            for r in records:
                r.pop("body")
                values = r.pop("outputs")
                if key and r["state"] == "complete":
                    last = list(r["tasks"])[-1]
                    r["result"] = values[r["kind"] if last == "verify" else last]
                if key:
                    r["artifacts"] = values
            return (
                records[0]
                if key
                else [
                    dict(id=r["id"], kind=r["kind"], state=r["state"], created=r["created"])
                    for r in records
                ]
            )
