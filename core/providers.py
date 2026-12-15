"""One shared inference engine. No network adapter can be selected by a prompt."""

import os
import re
import threading
import time

from network import RemoteError, redact, transfer

# Default model per provider when the launcher is given only a provider name (free tiers, checked 15 Dec 2026).
DEFAULTS = {
    "gemini": "gemini-3.5-flash-lite",
    "groq": "openai/gpt-oss-120b",  # strongest Groq text model; same free limits as qwen (100 req/day, 8k tokens/min)
    "openrouter": "nvidia/nemotron-3.5-super-vl:free",  # fastest :free model that finished full answers (light test)
}
DEFAULT_CAPS = ("text", "reasoning", "code")
RETRY_STATUSES = {429, 500, 502, 503, 504}
THINK_HEADROOM = 1024  # extra output tokens for hidden reasoning (OpenRouter, non-lite Gemini)


# ---- FREE-ONLY allow-list --------------------------------------------------------------
# Automatic retries and provider switching may only ever touch these targets. Anything else is
# refused in code (Chain), even if the launcher configured it. Never add a paid model here.
FREE_MODELS = {
    "gemini": frozenset({"gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"}),
    "groq": frozenset({"openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"}),
}
OPENROUTER_FREE = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+:free")  # only ids ending in ":free"
NAMES = {"gemini": "Gemini", "groq": "Groq", "openrouter": "OpenRouter"}


def is_free(provider, model):
    """True only for an explicitly allow-listed free target."""
    if provider == "openrouter":
        return bool(OPENROUTER_FREE.fullmatch(model or ""))
    return model in FREE_MODELS.get(provider, ())


class Cooldowns:
    """Providers that just said "daily limit reached" (or are overloaded) are skipped for a while
    instead of being hammered. Keyed by provider/model: Groq limits are per model."""

    def __init__(self):
        self.lock = threading.Lock()
        self.until = {}

    def set(self, label, seconds, kind):
        with self.lock:
            self.until[label] = (time.monotonic() + seconds, kind)

    def get(self, label):
        """(seconds left, kind) while cooling down, else None."""
        with self.lock:
            entry = self.until.get(label)
            if not entry:
                return None
            left = entry[0] - time.monotonic()
            if left <= 0:
                del self.until[label]
                return None
            return left, entry[1]

    def clear(self):
        with self.lock:
            self.until.clear()


COOLDOWNS = Cooldowns()
DAILY = re.compile(r"per.?day|\brpd\b|daily|free-models-per-day|requests per day", re.I)
WAIT = re.compile(r"try again in\s*(?:(\d+)h)?\s*(?:(\d+)m(?!s))?\s*(?:([\d.]+)s)?", re.I)


def classify(exc):
    """(cooldown seconds, kind) for a failed free call, or (0, '') if no cooldown is warranted."""
    status, text = getattr(exc, "status", None), str(exc)
    wait = 0.0
    m = WAIT.search(text)
    if m and any(m.groups()):
        wait = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + float(m.group(3) or 0)
    try:
        wait = max(wait, float(getattr(exc, "retry_after", None) or 0))
    except (TypeError, ValueError):
        pass
    if status == 429 and DAILY.search(text):
        return min(max(wait, 600.0), 6 * 3600.0) if wait else 1800.0, "daily"
    if status == 429:
        return min(max(wait, 20.0), 120.0), "rate"
    if status in RETRY_STATUSES or "timed out" in text:
        return 20.0, "busy"
    return 0.0, ""


def short_reason(exc):
    """Plain words for the attribution line."""
    status, text = getattr(exc, "status", None), str(exc)
    if status == 429:
        return "hit its daily limit: 429" if DAILY.search(text) else "was rate-limited: 429"
    if status in RETRY_STATUSES:
        return "was busy: %s" % status
    if status:
        return "failed: HTTP %s" % status
    if "timed out" in text:
        return "timed out"
    detail = getattr(exc, "detail", None) or text
    return "failed: " + str(detail).split(":", 1)[-1].strip()[:60]


def _pause(seconds, stop):
    """Backoff wait that still reacts to Stop. Tests replace this to run instantly."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if stop():
            raise InterruptedError
        time.sleep(0.1)


class ProviderError(ValueError):
    """A model call failed. str() is shown to the user: provider/model, HTTP status and reason, redacted."""

    def __init__(self, label, detail, status=None, retry_after=None):
        detail = redact(str(detail))  # defense in depth: never surface key-like text
        self.label, self.detail = label, detail
        self.status, self.retry_after = status, retry_after
        super().__init__(label + ": " + detail)


THINK = re.compile(r"<think>.*?</think>\s*", re.S)


class LocalModel:
    def __init__(self, path=None):
        self.lock = threading.Lock()
        self.engine = None
        if path:
            from llama_cpp import Llama

            self.engine = Llama(model_path=path, n_ctx=1024, n_threads=2, verbose=False, seed=42)

    def generate(self, role, request, limit, stop):
        if not self.engine:
            raise ValueError("No local weights loaded. Use a supported tool or start with --model.")
        with self.lock:
            if stop():
                raise InterruptedError
            messages = [dict(role="system", content=role), dict(role="user", content=request[:650])]
            if sum(len(self.engine.tokenize(m["content"].encode())) for m in messages) > 730:
                raise ValueError("Use a shorter model request.")
            chunks = []
            for part in self.engine.create_chat_completion(
                messages=messages, max_tokens=limit, temperature=0, stream=True
            ):
                if stop():
                    raise InterruptedError
                chunks.append(part["choices"][0]["delta"].get("content") or "")
            result = "".join(chunks).strip()
            if not result:
                raise ValueError("Local model returned no text.")
            return result


HOSTS = {
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/models/",
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
}


class ProviderResponseError(ValueError):
    """Fixed diagnostic, never raw provider response text or credentials."""
    def __init__(self,reason):
        self.reason=reason
        super().__init__("Provider response rejected: "+reason)

def final_text(provider,data):
    """Read only final text from a bounded single candidate, not reasoning."""
    def reject(reason):raise ProviderResponseError(reason)
    if not isinstance(data,dict) or "error" in data:reject("invalid-response")
    key="candidates" if provider=="gemini" else "choices"
    candidates=data.get(key)
    if not isinstance(candidates,list) or len(candidates)!=1 or not isinstance(candidates[0],dict):
        reject("invalid-response")
    candidate=candidates[0]
    if "index" in candidate and (type(candidate["index"]) is not int or candidate["index"]!=0):
        reject("invalid-response")
    if provider=="gemini":
        feedback=data.get("promptFeedback",{})
        if not isinstance(feedback,dict):reject("invalid-response")
        if feedback.get("blockReason") not in (None,"","BLOCK_REASON_UNSPECIFIED"):
            reject("blocked-response")
        if candidate.get("finishReason")!="STOP":reject("incomplete-response")
        content=candidate.get("content")
        if not isinstance(content,dict) or content.get("role","model")!="model":reject("invalid-response")
        parts=content.get("parts")
        if not isinstance(parts,list) or not 1<=len(parts)<=128:reject("invalid-response")
        final=[]
        for part in parts:
            if not isinstance(part,dict):reject("invalid-response")
            if set(part)-{"text","thought","thoughtSignature","partMetadata"}:reject("non-text-response")
            if "thought" in part and type(part["thought"]) is not bool:reject("invalid-response")
            if "text" in part and not isinstance(part["text"],str):reject("invalid-response")
            if part.get("thought",False):continue
            if "text" not in part:reject("non-text-response")
            final.append(part["text"])
        value="".join(final)
    elif provider in ("groq","openrouter"):
        if candidate.get("finish_reason")!="stop":reject("incomplete-response")
        message=candidate.get("message")
        if not isinstance(message,dict) or message.get("role","assistant")!="assistant":reject("invalid-response")
        if candidate.get("executed_tools") or data.get("executed_tools") or any(message.get(k) for k in ("tool_calls","function_call","executed_tools","audio","refusal")):
            reject("non-text-response")
        value=message.get("content")
    else:reject("invalid-response")
    if isinstance(value,str):value=THINK.sub("",value)  # reasoning models may inline their thinking
    if not isinstance(value,str) or not value.strip():reject("empty-response")
    if len(value)>15000:reject("oversized-response")
    return value.strip()


class ExternalAdapter:
    """One fixed model, instantiated by operator configuration. No discovery."""

    def __init__(self, provider, model="", caps=(), key=""):
        if provider not in HOSTS:
            raise ValueError
        self.provider, self.model = provider, model
        self.caps = set(caps)
        self._key = key
        self.engine = bool(key and model)
        if self.engine:
            pattern = (
                r"[\w.-]+/[\w.-]+:free"
                if provider == "openrouter"
                else r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}(?:/[a-zA-Z0-9][a-zA-Z0-9._-]{0,95})?"
                if provider == "groq"
                else r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}"
            )
            if (
                not re.fullmatch(pattern, model)
                or (provider=="groq" and (len(model)>96 or model.lower() in {"groq/compound","groq/compound-mini","compound-beta","compound-beta-mini"}))
                or not self.caps
                or self.caps - {"text", "code", "reasoning"}
            ):
                raise ValueError("Invalid model identifier or capabilities.")
        self.label = provider + "/" + model

    def generate(self, role=None, request=None, limit=128, stop=None, retries=0, on_retry=None):
        if not self.engine or not stop:
            raise PermissionError
        if stop():
            raise InterruptedError
        # Retries are OFF by default: an approved call is sent once. Only when the user approved
        # retries in the preview (launcher --retry) do rate limits / 5xx / timeouts get up to
        # 'retries' more tries with backoff, to the same approved model. Truncated answers never retry.
        retries = max(0, min(2, int(retries)))
        for attempt in range(1 + retries):
            try:
                return self._generate(role, request, limit, stop)
            except RemoteError as exc:
                transient = exc.status in RETRY_STATUSES or (exc.status is None and "timed out" in str(exc))
                if exc.status == 429 and DAILY.search(str(exc)):
                    transient = False  # out of quota for the day: retrying only wastes calls
                if not transient or attempt == retries:
                    raise ProviderError(self.label, str(exc) + (" (after %d attempts)" % (attempt + 1) if attempt else ""),
                                        exc.status, exc.retry_after) from None
                if on_retry:
                    on_retry(self.label, exc)
                try:
                    wait = min(8.0, float(exc.retry_after)) if exc.retry_after else 2.0 * (attempt + 1) ** 2
                except ValueError:
                    wait = 2.0 * (attempt + 1) ** 2
                _pause(wait, stop)
            except ProviderResponseError as exc:
                # keep the type (callers and tests rely on it) but make the message say what happened
                exc.detail = self._explain(exc, limit)
                exc.args = (self.label + ": " + exc.detail,)
                raise exc from None

    def _explain(self, exc, limit):
        fr = getattr(self, "_finish", None)
        if exc.reason == "incomplete-response":
            if fr in ("length", "MAX_TOKENS"):
                return "answer cut off at the %d-token limit (finish reason: %s)" % (limit, fr)
            return "answer incomplete (finish reason: %s)" % (fr or "unknown")
        return {"blocked-response": "the provider blocked this prompt",
                "empty-response": "the provider returned no text",
                "non-text-response": "the provider returned a non-text reply",
                "credential-echo": "reply rejected (it echoed a credential)",
                "oversized-response": "reply exceeded 15,000 characters"}.get(exc.reason, "invalid provider response (" + str(exc.reason) + ")")

    def _generate(self, role, request, limit, stop):
        url = HOSTS[self.provider]
        headers = {"Content-Type": "application/json"}
        if self.provider == "gemini":
            headers["x-goog-api-key"] = self._key
            url += self.model + ":generateContent"
            payload = {
                "systemInstruction": {"parts": [{"text": role}]},
                "contents": [{"role": "user", "parts": [{"text": request}]}],
                "generationConfig": {"maxOutputTokens": limit, "temperature": 0},
            }
            if "lite" not in self.model:
                # thinking models spend output tokens on thoughts: keep thinking low and add headroom
                payload["generationConfig"].update(maxOutputTokens=limit + THINK_HEADROOM, thinkingConfig={"thinkingLevel": "low"})
        else:
            headers["Authorization"] = "Bearer " + self._key
            payload = dict(
                model=self.model,
                max_tokens=limit,
                temperature=0,
                messages=[dict(role="system", content=role), dict(role="user", content=request)],
            )
            if self.provider == "groq":
                payload["max_completion_tokens"]=payload.pop("max_tokens")
                payload["tool_choice"]="none"
                if self.model.startswith("openai/gpt-oss"):
                    payload["reasoning_effort"]="low"  # reasoning tokens count against the answer cap
            if self.provider == "openrouter":
                payload["provider"] = {"allow_fallbacks": False}
                # free models are often reasoning models: low effort, hidden reasoning, headroom for it
                payload["reasoning"] = {"effort": "low", "exclude": True}
                payload["max_tokens"] = limit + THINK_HEADROOM
        data = transfer(url, stop, payload, headers, budget=60)
        self._finish = None
        try:
            c = (data.get("candidates") or data.get("choices") or [{}])[0]
            self._finish = c.get("finishReason") or c.get("finish_reason")
        except Exception:
            pass
        # Gemini, Groq and OpenRouter share one validated reader (final text only, no reasoning).
        value=final_text(self.provider,data)
        if self._key in value:
            raise ProviderResponseError("credential-echo")
        return value.strip()


class Approved:
    """An adapter as approved in one preview: carries the approved retry count."""

    def __init__(self, adapter, retries=0):
        self.adapter, self.retries = adapter, retries
        self.engine, self.label, self.caps = adapter.engine, adapter.label, adapter.caps
        self.provider, self.model = adapter.provider, adapter.model

    def generate(self, role=None, request=None, limit=128, stop=None, on_retry=None):
        return self.adapter.generate(role, request, limit, stop, retries=self.retries, on_retry=on_retry)


class NotFreeError(ProviderError):
    """Raised instead of sending: automatic retry/switching never touches a non-free target."""


class Chain:
    """Free-only retry and provider switching (launcher --retry / --fallback).
    Tries the primary model, then the other approved free providers in order. Every target must be on
    the free allow-list or it is refused before anything is sent. A provider that just reported a
    daily limit is skipped for a cooldown. Each call records who answered, for the chat and run record."""

    def __init__(self, primary, others, cooldowns=None):
        self.primary, self.others = primary, list(others)
        self.engine, self.label, self.caps = True, primary.label, primary.caps
        self.used, self.calls = [], []
        self.cooldowns = cooldowns or COOLDOWNS
        self.lock = threading.Lock()

    @staticmethod
    def free(adapter):
        return is_free(getattr(adapter, "provider", ""), getattr(adapter, "model", ""))

    def generate(self, role=None, request=None, limit=128, stop=None):
        order = [self.primary] + self.others
        if not self.free(self.primary):
            raise NotFreeError(self.primary.label, "refused: not on the free allow-list, so it is never retried or switched")
        skipped, retried, errors, tried = [], [], [], False
        on_retry = lambda label, exc: retried.append((label, exc))
        ready = []
        for adapter in order:
            if not self.free(adapter):
                skipped.append((adapter.label, "refused: not on the free allow-list"))
                errors.append(adapter.label + ": refused (not free)")
            elif self.cooldowns.get(adapter.label):
                ready.append((adapter, True))
            else:
                ready.append((adapter, False))
        live = [a for a, cooling in ready if not cooling]
        cooling = [(a, self.cooldowns.get(a.label)) for a, c in ready if c]
        if not live:
            # nothing healthy: retry only those with a short pause (not a daily limit), soonest first
            live = [a for a, c in sorted(cooling, key=lambda x: x[1][0] if x[1] else 0) if c and c[1] != "daily"][:1]
            cooling = [(a, c) for a, c in cooling if a not in live]
        for adapter, state in cooling:
            if state:
                skipped.append((adapter.label, "is cooling down (%s limit, about %d min)" % (state[1], max(1, round(state[0] / 60)))))
        if not live:
            raise ProviderError("all free providers are cooling down", "; ".join(l + " " + r for l, r in skipped)[:500])
        for adapter in live:
            try:
                value = adapter.generate(role, request, limit, stop, on_retry=on_retry)
            except (ProviderError, ProviderResponseError) as exc:
                errors.append(str(exc))
                seconds, kind = classify(exc)
                if seconds:
                    self.cooldowns.set(adapter.label, seconds, kind)
                skipped.append((adapter.label, short_reason(exc)))
                continue
            with self.lock:
                self.used.append(adapter.label)
                self.calls.append(dict(answered=adapter.label, skipped=skipped,
                                       retries=[(l, short_reason(e)) for l, e in retried if l == adapter.label]))
            return value
        raise ProviderError("all approved providers failed", " | ".join(errors)[:600])

    def attribution(self):
        """None when the first provider answered every call cleanly; else a small plain-words note."""
        with self.lock:
            calls = list(self.calls)
        if not calls:
            return None
        answered = []
        notes = []
        for c in calls:
            if c["answered"] not in answered:
                answered.append(c["answered"])
            for label, why in c["skipped"]:
                note = (label, why)
                if note not in notes:
                    notes.append(note)
            for label, why in c["retries"]:
                note = (label, "retried after " + why.replace("was ", "").replace("hit its ", ""))
                if note not in notes:
                    notes.append(note)
        if not notes:
            return None
        labels = set(answered) | {l for l, _ in notes}
        crowded = {l.split("/", 1)[0] for l in labels if sum(o.split("/", 1)[0] == l.split("/", 1)[0] for o in labels) > 1}
        def name(label):  # "Groq", or "Groq openai/gpt-oss-120b" when one provider appears with two models
            provider, model = label.split("/", 1)
            return NAMES.get(provider, provider) + (" " + model if provider in crowded else "")
        who = " + ".join(NAMES.get(l.split("/", 1)[0], l.split("/", 1)[0]) + " · " + l.split("/", 1)[1] for l in answered)
        why = "; ".join(name(l) + " " + w for l, w in notes)
        return dict(text="Answered by " + who + " (" + why + ")", answered=answered,
                    switched=[dict(provider=l, reason=w) for l, w in notes])


def configured(entries):
    result = []
    for spec in entries:
        parts = spec.split(",", 2)
        if len(parts) == 1:  # just a provider name: use its default model and full capabilities
            parts = [parts[0], DEFAULTS.get(parts[0], ""), "+".join(DEFAULT_CAPS)]
        elif len(parts) == 2:
            parts.append("+".join(DEFAULT_CAPS))
        provider, model, caps = parts
        key = os.environ.get("AQUA_" + provider.upper() + "_KEY", "")
        if not key:
            raise ValueError("Missing server-side provider credential.")
        adapter = ExternalAdapter(provider, model, caps.split("+"), key)
        if any(m.label == adapter.label for m in result):
            raise ValueError("Duplicate model.")
        result.append(adapter)
    return result
