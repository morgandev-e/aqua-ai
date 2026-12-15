"""One shared inference engine. No network adapter can be selected by a prompt."""

import os
import re
import threading

from network import transfer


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
    elif provider=="groq":
        if candidate.get("finish_reason")!="stop":reject("incomplete-response")
        message=candidate.get("message")
        if not isinstance(message,dict) or message.get("role","assistant")!="assistant":reject("invalid-response")
        if candidate.get("executed_tools") or data.get("executed_tools") or any(message.get(k) for k in ("tool_calls","function_call","executed_tools","audio","refusal")):
            reject("non-text-response")
        value=message.get("content")
    else:reject("invalid-response")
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

    def generate(self, role=None, request=None, limit=128, stop=None):
        if not self.engine or not stop:
            raise PermissionError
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
            if self.provider == "openrouter":
                payload["provider"] = {"allow_fallbacks": False}
        data = transfer(url, stop, payload, headers)
        if self.provider in ("gemini","groq"):
            value=final_text(self.provider,data)
        else:
            # Keep the separate OpenRouter response behavior unchanged.
            candidate = data["choices"][0]
            if candidate.get("finish_reason") != "stop":
                raise ValueError
            value = candidate["message"]["content"]
        if not isinstance(value, str) or not value.strip() or self._key in value:
            if self.provider in ("gemini","groq"):
                raise ProviderResponseError("credential-echo" if isinstance(value,str) and self._key in value else "empty-response")
            raise ValueError
        return value.strip()


def configured(entries):
    result = []
    for spec in entries:
        provider, model, caps = spec.split(",", 2)
        key = os.environ.get("AQUA_" + provider.upper() + "_KEY", "")
        if not key:
            raise ValueError("Missing server-side provider credential.")
        adapter = ExternalAdapter(provider, model, caps.split("+"), key)
        if any(m.label == adapter.label for m in result):
            raise ValueError("Duplicate model.")
        result.append(adapter)
    return result
