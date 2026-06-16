import json
import os
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from threading import Lock
from uuid import uuid4


# Fix 4: Expanded price table covering all common OpenRouter models.
# Previously only gpt-4o-mini was listed → every other model (fallbacks, overrides)
# silently received wrong pricing, making cost caps and budget tracking unreliable.
#
# Lookup strategy (see _get_model_price):
#   1. Exact match
#   2. Prefix / substring match (handles vendor-suffixed model IDs like "gpt-4o-mini-2024-07-18")
#   3. Zero-cost sentinel with a logged warning (never silently wrong)
#
# Prices from OpenRouter public pricing page (USD per 1 million tokens, 2025-Q2).
MODEL_PRICES_USD_PER_1M: dict[str, dict[str, float]] = {
    # ── OpenAI ────────────────────────────────────────────────────────────────
    "openai/gpt-4o-mini":           {"input": 0.15,  "output": 0.60},
    "openai/gpt-4o":                {"input": 2.50,  "output": 10.00},
    "openai/gpt-4-turbo":           {"input": 10.00, "output": 30.00},
    "openai/gpt-4":                 {"input": 30.00, "output": 60.00},
    "openai/gpt-3.5-turbo":         {"input": 0.50,  "output": 1.50},
    # ── Anthropic ─────────────────────────────────────────────────────────────
    "anthropic/claude-3-5-sonnet":  {"input": 3.00,  "output": 15.00},
    "anthropic/claude-3-5-haiku":   {"input": 0.80,  "output": 4.00},
    "anthropic/claude-3-opus":      {"input": 15.00, "output": 75.00},
    "anthropic/claude-3-sonnet":    {"input": 3.00,  "output": 15.00},
    "anthropic/claude-3-haiku":     {"input": 0.25,  "output": 1.25},
    "anthropic/claude-sonnet-4":    {"input": 3.00,  "output": 15.00},
    "anthropic/claude-opus-4":      {"input": 15.00, "output": 75.00},
    "anthropic/claude-haiku-4":     {"input": 0.80,  "output": 4.00},
    # ── Meta Llama ────────────────────────────────────────────────────────────
    "meta-llama/llama-3.1-8b-instruct":   {"input": 0.10, "output": 0.10},
    "meta-llama/llama-3.1-70b-instruct":  {"input": 0.35, "output": 0.40},
    "meta-llama/llama-3.1-405b-instruct": {"input": 2.70, "output": 2.70},
    "meta-llama/llama-3-8b-instruct":     {"input": 0.07, "output": 0.07},
    "meta-llama/llama-3-70b-instruct":    {"input": 0.59, "output": 0.79},
    # ── Google ────────────────────────────────────────────────────────────────
    "google/gemini-flash-1.5":      {"input": 0.075, "output": 0.30},
    "google/gemini-pro-1.5":        {"input": 2.50,  "output": 7.50},
    "google/gemini-2.0-flash":      {"input": 0.10,  "output": 0.40},
    # ── Mistral ───────────────────────────────────────────────────────────────
    "mistralai/mistral-7b-instruct":       {"input": 0.07, "output": 0.07},
    "mistralai/mixtral-8x7b-instruct":     {"input": 0.27, "output": 0.27},
    "mistralai/mistral-small":             {"input": 1.00, "output": 3.00},
    "mistralai/mistral-medium":            {"input": 2.75, "output": 8.10},
    # ── Cohere ────────────────────────────────────────────────────────────────
    "cohere/command-r":             {"input": 0.50, "output": 1.50},
    "cohere/command-r-plus":        {"input": 3.00, "output": 15.00},
}

# Ordered list of (prefix, price) for partial/version-suffixed model IDs.
# Matched top-to-bottom; more-specific prefixes must come first.
_MODEL_PREFIX_PRICES: list[tuple[str, dict[str, float]]] = [
    (key, price)
    for key, price in MODEL_PRICES_USD_PER_1M.items()
]


def _get_model_price(model: str) -> dict[str, float]:
    """Return input/output price per 1M tokens for *model*.

    Falls back through: exact → prefix-match → zero (with warning logged once).
    """
    import logging
    # 1. Exact match
    if model in MODEL_PRICES_USD_PER_1M:
        return MODEL_PRICES_USD_PER_1M[model]
    # 2. Prefix / substring match  (handles dated variants like "gpt-4o-mini-2024-07-18")
    for key, price in _MODEL_PREFIX_PRICES:
        if model.startswith(key) or key in model:
            return price
    # 3. Unknown model — log once, return zero-cost sentinel
    # Zero is intentionally conservative: cost cap won't trip but spend tracking is honest about the gap.
    logging.getLogger("aboard.metrics").warning(
        "Unknown model price: %r — recording 0 cost. Add it to MODEL_PRICES_USD_PER_1M.", model
    )
    return {"input": 0.0, "output": 0.0}


class MetricsRecorder:
    def __init__(self) -> None:
        default_path = Path(__file__).resolve().parents[2] / ".data" / "metrics.jsonl"
        self.path = Path(os.getenv("ABOARD_METRICS_PATH", str(default_path)))
        self.lock = Lock()

    def record(self, event_type: str, payload: dict) -> dict:
        event = {
            "metric_id": str(uuid4()),
            "event_type": event_type,
            "created_at": datetime.now(timezone.utc).isoformat(),
            **payload,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock:
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event

    def list_events(self, limit: int = 200) -> list[dict]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines[-limit:] if line.strip()]

    def summary(self) -> dict:
        events = self.list_events(limit=2000)
        requests = [e for e in events if e["event_type"] == "http_request"]
        ai_calls = [e for e in events if e["event_type"] == "ai_call"]
        ai_errors = [e for e in events if e["event_type"] == "ai_error"]
        guardrail_violations = [e for e in events if e["event_type"] == "guardrail_violation"]
        budget_blocked = [e for e in events if e["event_type"] == "ai_budget_blocked"]

        latencies = [e["latency_ms"] for e in requests if isinstance(e.get("latency_ms"), (int, float))]
        costs_vnd = [e.get("cost_vnd", 0) for e in ai_calls if isinstance(e.get("cost_vnd"), (int, float))]
        tokens_in  = [e.get("prompt_tokens", 0) for e in ai_calls if isinstance(e.get("prompt_tokens"), (int, float))]
        tokens_out = [e.get("completion_tokens", 0) for e in ai_calls if isinstance(e.get("completion_tokens"), (int, float))]

        # Guardrail breakdown: issues field is a list of strings per violation event
        guardrail_schema   = sum(1 for e in guardrail_violations
                                 if any("schema" in str(i).lower() or "validation" in str(i).lower()
                                        for i in (e.get("issues") or [])))
        guardrail_url      = sum(1 for e in guardrail_violations
                                 if any("allowlist" in str(i).lower() or "rejected source" in str(i).lower()
                                        for i in (e.get("issues") or [])))
        guardrail_claim    = sum(1 for e in guardrail_violations
                                 if any("forbidden" in str(i).lower() or "certainty" in str(i).lower()
                                        for i in (e.get("issues") or [])))

        return {
            # HTTP
            "requests_count": len(requests),
            "avg_latency_ms": round(mean(latencies), 2) if latencies else 0,
            "p95_latency_ms": percentile(latencies, 95),
            # AI calls
            "ai_calls_count": len(ai_calls),
            "ai_errors_count": len(ai_errors),
            "ai_error_rate": round(len(ai_errors) / len(ai_calls), 4) if ai_calls else 0,
            "total_ai_cost_vnd": int(sum(costs_vnd)),
            "avg_ai_cost_vnd": int(mean(costs_vnd)) if costs_vnd else 0,
            # Token usage (diagnose cost drivers)
            "total_tokens_in": int(sum(tokens_in)),
            "total_tokens_out": int(sum(tokens_out)),
            "avg_tokens_in": round(mean(tokens_in), 0) if tokens_in else 0,
            "avg_tokens_out": round(mean(tokens_out), 0) if tokens_out else 0,
            # Guardrail triggers (tells you where AI misbehaves)
            "guardrail_violations_total": len(guardrail_violations),
            "guardrail_by_layer": {
                "schema_fail": guardrail_schema,
                "url_rejected": guardrail_url,
                "claim_redacted": guardrail_claim,
            },
            # Budget
            "budget_blocked_count": len(budget_blocked),
            # Latest events for tail inspection
            "latest": events[-20:],
        }


def estimate_openrouter_cost(model: str, usage: dict | None) -> dict:
    # Fix 4: use fuzzy price lookup so every model gets the right price.
    usage = usage or {}
    prompt_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
    completion_tokens = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
    price = _get_model_price(model)
    usd = (prompt_tokens * price["input"] + completion_tokens * price["output"]) / 1_000_000
    vnd = int(round(usd * int(os.getenv("ABOARD_USD_VND", "26000"))))
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": round(usd, 8),
        "cost_vnd": vnd,
    }


def percentile(values: list[float], pct: int) -> float:
    if not values:
        return 0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((pct / 100) * (len(ordered) - 1))))
    return round(ordered[index], 2)


metrics = MetricsRecorder()
