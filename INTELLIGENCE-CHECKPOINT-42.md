# Checkpoint 42 — Gemini and Groq adapter readiness
December 15, 2026

- Groq namespaced model identifiers are accepted with a strict ASCII bound;
  obvious compound automatic-tool models and malformed identifiers are rejected.
- Groq requests use max_completion_tokens and tool_choice none, with fixed
  destination and no tool definitions or automatic fallback.
- Gemini joins final text parts in order, excluding thought parts.
- Both validate single candidate, completion status and final output bounds.
  Unexpected tool calls, refusals, malformed and empty responses are rejected.
  Probe diagnostics are fixed labels rather than raw responses.
- Malformed token usage is ignored rather than corrupting an answer or meter.
- Tests use synthetic transport fixtures and cover exact approval, no fallback,
  credential-echo rejection, and cancellation before network dispatch.

Protocol references:
- https://console.groq.com/docs/models
- https://console.groq.com/docs/api-reference
- https://ai.google.dev/api/generate-content

Live credentials were not configured. No real inference requests were sent.
Model availability, quota, response quality, pricing, and physical iPad behavior
remain unverified. No training or model-weight changes. OpenRouter remains
outside this checkpoint. No new callable specialist operations.
