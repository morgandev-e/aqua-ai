"""Explicitly authorized, one-shot Gemini/Groq connectivity check. No chat data."""
import argparse
import json
import os
from network import meter
from providers import ExternalAdapter,ProviderResponseError

def probe(provider, model, key, allow_network=False, adapter_factory=ExternalAdapter):
    if provider not in {"gemini", "groq"}:
        raise ValueError("Probe supports Gemini and Groq only.")
    out = {"provider": provider, "status": "not-run", "requests": 0}
    if not key or not model:
        return dict(out, reason="missing-config")
    if not allow_network:
        return dict(out, reason="network-not-authorized")
    samples = []
    token = meter.set(samples.append)
    try:
        adapter = adapter_factory(provider, model, ("text",), key)
        value = adapter.generate("Return the requested word only.", "Reply AQUA_OK", 128, lambda: False)
        out["status"] = "passed" if value.strip() == "AQUA_OK" else "unexpected-response"
    except ProviderResponseError as error:
        out.update(status="failed",reason=error.reason)
    except Exception:
        out.update(status="failed",reason="request-or-config-failed")
    finally:
        meter.reset(token)
    out["requests"] = len(samples)
    if samples:
        out["latency_ms"] = samples[-1]["ms"]
        if "tokens" in samples[-1]:
            out["tokens"] = samples[-1]["tokens"]
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["gemini", "groq"], required=True)
    parser.add_argument("--model", required=True, help="Exact model enabled on your account")
    parser.add_argument("--allow-network", action="store_true", help="Authorize one request; account charges may apply")
    args = parser.parse_args()
    result = probe(args.provider,args.model,os.getenv("AQUA_"+args.provider.upper()+"_KEY",""),args.allow_network)
    print(json.dumps(result))
    return 0 if result["status"] == "passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
