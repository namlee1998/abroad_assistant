import json
import os
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from time import sleep, time
from typing import Any

import httpx

from app.core.env import load_env_file
from app.core.schemas import TripProfile
from app.services.guardrails import validate_worker_payload
from app.services.live_data import get_weather_forecast
from app.services.metrics import estimate_openrouter_cost, metrics
from app.services.observability import span
from app.services.prompts import prompt
from app.services.budget import record_ai_spend, reserve_ai_budget


load_env_file()


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-4o-mini"
_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CIRCUIT_OPEN_UNTIL = 0.0
_CIRCUIT_FAILURES = 0


@dataclass
class AgentResult:
    name: str
    ok: bool
    payload: dict[str, Any]
    error: str | None = None


class OpenRouterClient:
    def __init__(self) -> None:
        self.api_key = os.getenv("OPENROUTER_API_KEY")
        self.model = os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
        self.fallback_models = [item.strip() for item in os.getenv("OPENROUTER_FALLBACK_MODELS", "").split(",") if item.strip()]
        self.site_url = os.getenv("OPENROUTER_SITE_URL", "http://localhost:3000")
        self.app_name = os.getenv("OPENROUTER_APP_NAME", "Aboard China Trip Readiness")

    @property
    def enabled(self) -> bool:
        return bool(self.api_key) and os.getenv("ABOARD_AI_ENABLED", "1") != "0"

    def complete_json(self, *, system: str, user: str, temperature: float = 0.2) -> dict[str, Any]:
        global _CIRCUIT_FAILURES, _CIRCUIT_OPEN_UNTIL
        if not self.enabled:
            raise RuntimeError("OpenRouter is not configured")
        if time() < _CIRCUIT_OPEN_UNTIL:
            raise RuntimeError("OpenRouter circuit breaker is open")
        reserve_ai_budget()
        cache_ttl = int(os.getenv("ABOARD_AI_CACHE_SECONDS", "86400"))
        cache_key = _cache_key(self.model, system, user, temperature)
        if cache_ttl > 0:
            cached = _CACHE.get(cache_key)
            if cached and time() - cached[0] < cache_ttl:
                result = dict(cached[1])
                result["_cached"] = True
                return result

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": self.site_url,
            "X-Title": self.app_name,
        }
        models = [self.model, *self.fallback_models]
        max_attempts = max(1, int(os.getenv("ABOARD_AI_MAX_ATTEMPTS", "3")))
        last_error: Exception | None = None
        data = None
        for model in models:
            body = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "temperature": temperature,
                "response_format": {"type": "json_object"},
            }
            for attempt in range(max_attempts):
                try:
                    with httpx.Client(timeout=25, verify=os.getenv("ABOARD_VERIFY_SSL", "1") != "0") as http_client:
                        response = http_client.post(OPENROUTER_URL, headers=headers, json=body)
                        response.raise_for_status()
                        data = response.json()
                    _CIRCUIT_FAILURES = 0
                    break
                except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                    last_error = exc
                    if attempt < max_attempts - 1:
                        sleep(min(2.0, 0.25 * (2**attempt)))
            if data is not None:
                break
        else:
            _CIRCUIT_FAILURES += 1
            threshold = max(1, int(os.getenv("ABOARD_AI_CIRCUIT_FAILURES", "5")))
            if _CIRCUIT_FAILURES >= threshold:
                _CIRCUIT_OPEN_UNTIL = time() + max(1, int(os.getenv("ABOARD_AI_CIRCUIT_RESET_SECONDS", "60")))
            raise RuntimeError("OpenRouter request failed") from last_error

        if data is None:
            raise RuntimeError("OpenRouter request failed") from last_error
        content = data["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        parsed["_usage"] = data.get("usage", {})
        parsed["_model"] = data.get("model", self.model)
        cost = estimate_openrouter_cost(parsed["_model"], parsed["_usage"])
        max_cost_vnd = int(os.getenv("ABOARD_AI_MAX_COST_VND_PER_CALL", "1000"))
        if cost["cost_vnd"] > max_cost_vnd:
            raise RuntimeError(f"AI call cost cap exceeded: {cost['cost_vnd']} VND > {max_cost_vnd} VND")
        record_ai_spend(cost["cost_vnd"])
        parsed["_cost"] = cost
        metrics.record(
            "ai_call",
            {
                "model": parsed["_model"],
                "prompt_tokens": cost["prompt_tokens"],
                "completion_tokens": cost["completion_tokens"],
                "cost_usd": cost["cost_usd"],
                "cost_vnd": cost["cost_vnd"],
            },
        )
        if cache_ttl > 0:
            _CACHE[cache_key] = (time(), dict(parsed))
        return parsed


client = OpenRouterClient()


# Fix 8: Tool registry — replaces the if/elif chain in AgentToolbox.run().
# New tools can be added by calling register_tool() or decorating a function;
# the core class never needs to be modified.
#
# Each tool function signature: (toolbox: AgentToolbox, tool_input: dict) -> dict

_TOOL_REGISTRY: dict[str, Any] = {}


def register_tool(name: str):
    """Decorator that registers a function as a named agent tool."""
    def decorator(fn):
        _TOOL_REGISTRY[name] = fn
        return fn
    return decorator


class AgentToolbox:
    def __init__(
        self,
        profile: TripProfile,
        destination_names: list[str],
        sections: dict,
        source_allowlist: list[dict],
    ) -> None:
        self.profile = profile
        self.destination_names = destination_names
        self.sections = sections
        self.source_allowlist = source_allowlist

    def run(self, tool_name: str, tool_input: dict[str, Any] | None = None) -> dict[str, Any]:
        """Dispatch tool by name through the registry. O(1) lookup, no if/elif."""
        tool_input = tool_input or {}
        handler = _TOOL_REGISTRY.get(tool_name)
        if handler is None:
            return {"error": f"Unknown tool: {tool_name!r}", "available_tools": list(_TOOL_REGISTRY)}
        return handler(self, tool_input)


# ── Tool implementations ──────────────────────────────────────────────────────

@register_tool("inspect_profile")
def _tool_inspect_profile(toolbox: AgentToolbox, _: dict) -> dict:
    return {
        "month": toolbox.profile.month,
        "duration_days": toolbox.profile.duration_days,
        "party_size": toolbox.profile.party_size,
        "interests": toolbox.profile.interests,
        "experience_level": toolbox.profile.experience_level,
        "travel_purpose": toolbox.profile.travel_purpose,
        "origin_city": toolbox.profile.origin_city,
        "marriage_cert_history": toolbox.profile.marriage_cert_history,
        "destinations": toolbox.destination_names,
    }


@register_tool("read_section")
def _tool_read_section(toolbox: AgentToolbox, tool_input: dict) -> dict:
    section_name = str(tool_input.get("section") or "")
    return {"section": section_name, "content": toolbox.sections.get(section_name, {})}


@register_tool("search_sources")
def _tool_search_sources(toolbox: AgentToolbox, tool_input: dict) -> dict:
    query = str(tool_input.get("query") or "").lower()
    matches = []
    for source in toolbox.source_allowlist:
        haystack = (
            f"{source.get('title', '')} {source.get('url', '')} {source.get('source_type', '')}"
        ).lower()
        if not query or any(token in haystack for token in query.split()):
            matches.append(source)
    return {"sources": matches[:5], "count": len(matches)}


@register_tool("get_weather")
def _tool_get_weather(toolbox: AgentToolbox, tool_input: dict) -> dict:
    section = toolbox.sections.get("weather", {})
    forecast = section.get("live_forecast") if isinstance(section, dict) else None
    if forecast:
        return {"forecast": forecast}
    return {
        "forecast": get_weather_forecast(
            float(tool_input.get("lat", 31.2304)),
            float(tool_input.get("lon", 121.4737)),
        )
    }


@register_tool("risk_check")
def _tool_risk_check(toolbox: AgentToolbox, tool_input: dict) -> dict:
    section_name = str(tool_input.get("section") or "")
    section = toolbox.sections.get(section_name, {})
    source_count = len(section.get("sources", [])) if isinstance(section, dict) else 0
    high_risk_sections = {"visa", "payment", "internet", "booking", "travel_tools"}
    return {
        "section": section_name,
        "high_risk": section_name in high_risk_sections,
        "has_sources": bool(source_count or (isinstance(section, dict) and section.get("source"))),
        "must_keep_human_review": section_name in high_risk_sections,
    }


# Derive AGENT_TOOLS from registry so it stays in sync automatically
AGENT_TOOLS: list[str] = list(_TOOL_REGISTRY)


def run_supervisor_workers(profile: TripProfile, destination_names: list[str], sections: dict, source_allowlist: list[dict]) -> dict:
    if not client.enabled:
        return {"enabled": False, "results": [], "sections": sections}

    with span("agent.supervisor_workers", profile_id=str(profile.profile_id), destinations=",".join(destination_names)):
        return _run_supervisor_workers_enabled(profile, destination_names, sections, source_allowlist)


def _run_supervisor_workers_enabled(profile: TripProfile, destination_names: list[str], sections: dict, source_allowlist: list[dict]) -> dict:
    toolbox = AgentToolbox(profile, destination_names, sections, source_allowlist)
    hard_rules = [
        "Không lưu hoặc yêu cầu hộ chiếu, CCCD, số thẻ, ảnh giấy tờ.",
        "Không khẳng định chắc chắn người dùng sẽ được cấp visa.",
        "Không tự đặt phòng/vé thay người dùng.",
        "Không tạo URL nguồn mới ngoài source_allowlist.",
        "Nếu thiếu nguồn chắc chắn, phải nói cần xác minh thủ công.",
    ]
    context = {
        "trip_profile": profile.model_dump(mode="json"),
        "destinations": destination_names,
        "current_sections": sections,
        "source_allowlist": source_allowlist,
        "available_tools": AGENT_TOOLS,
        "hard_rules": hard_rules,
    }

    # Supervisor dùng temperature=0: routing phải deterministic.
    # Worker dùng temperature=0.2 (default): cho phép variation trong nội dung.
    plan = _run_agent(
        "supervisor",
        SUPERVISOR_SYSTEM,
        {
            "task": (
                "Phân tích trip profile và chọn worker cần chạy. "
                "Với mỗi worker được chọn, viết mục tiêu cụ thể dựa trên profile này "
                "(ví dụ: marriage_cert_history, travel_purpose, duration_days). "
                "Không chọn worker không cần thiết cho profile này."
            ),
            "context": context,
        },
        temperature=0,  # deterministic: same profile → same worker selection
    )

    # Fix 9b: validate and use supervisor output; fall back to all workers only when
    # the supervisor call itself failed (not when it returns an empty/short list).
    worker_goals: dict[str, str] = {}
    if plan.ok:
        requested = plan.payload.get("workers")
        worker_goals = plan.payload.get("worker_goals") or {}
        # Only fall back if the supervisor completely failed to return a list
        workers = (
            requested
            if isinstance(requested, list) and len(requested) > 0
            else list(WORKER_SYSTEMS.keys())
        )
    else:
        workers = list(WORKER_SYSTEMS.keys())

    results: list[AgentResult] = []
    enriched = dict(sections)
    valid_workers = [str(w) for w in workers if str(w) in WORKER_SYSTEMS]

    with ThreadPoolExecutor(max_workers=min(4, max(1, len(valid_workers)))) as executor:
        futures = {
            executor.submit(
                _run_agent,
                name,
                WORKER_SYSTEMS[name],
                {
                    # Fix 9c: pass the supervisor's per-worker goal into each worker's task.
                    "task": worker_goals.get(name) or f"Enrich section {name} for the user using tools before final answer.",
                    "context": _worker_context(context, name),
                    "section": sections.get(_section_key(name), {}),
                },
                source_allowlist,
                toolbox,
            ): name
            for name in valid_workers
        }
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            if result.ok:
                section_key = _section_key(result.name)
                enriched[section_key] = _merge_section(enriched.get(section_key, {}), result.payload)

    return {
        "enabled": True,
        "model": client.model,
        "supervisor": plan.payload if plan.ok else {"error": plan.error},
        "worker_goals": worker_goals,
        "results": [_result_to_dict(result) for result in results],
        "total_cost_vnd": _sum_agent_cost(plan, results),
        "sections": enriched,
    }


def _worker_context(context: dict[str, Any], worker: str) -> dict[str, Any]:
    section_key = _section_key(worker)
    return {
        "trip_profile": context["trip_profile"],
        "destinations": context["destinations"],
        "section": context["current_sections"].get(section_key, {}),
        "source_allowlist": context["source_allowlist"],
        "available_tools": context["available_tools"],
        "hard_rules": context["hard_rules"],
    }


def _run_agent(
    name: str,
    system: str,
    payload: dict[str, Any],
    source_allowlist: list[dict] | None = None,
    toolbox: AgentToolbox | None = None,
    temperature: float = 0.2,
) -> AgentResult:
    try:
        result = (
            _run_tool_loop(name, system, payload, toolbox)
            if toolbox
            else client.complete_json(
                system=system,
                user=json.dumps(payload, ensure_ascii=False, default=str),
                temperature=temperature,
            )
        )
        if source_allowlist is not None:
            trace = result.get("_agent_trace", [])
            validated, issues = validate_worker_payload(result, source_allowlist)
            validated["_usage"] = result.get("_usage", {})
            validated["_model"] = result.get("_model")
            validated["_cost"] = result.get("_cost")
            validated["_agent_trace"] = trace
            if issues:
                validated["_guardrail_issues"] = issues
                metrics.record(
                    "guardrail_violation",
                    {
                        "agent": name,
                        "issues": issues,
                        "cost_vnd": 0,
                    },
                )
            result = validated
        return AgentResult(name=name, ok=True, payload=result)
    except Exception as exc:
        metrics.record(
            "ai_error",
            {
                "agent": name,
                "model": client.model,
                "error": str(exc),
                "cost_vnd": 0,
            },
        )
        return AgentResult(name=name, ok=False, payload={}, error=str(exc))


def _run_tool_loop(name: str, system: str, payload: dict[str, Any], toolbox: AgentToolbox | None) -> dict[str, Any]:
    if toolbox is None:
        return client.complete_json(system=system, user=json.dumps(payload, ensure_ascii=False, default=str))

    max_steps = max(1, int(os.getenv("ABOARD_AGENT_MAX_STEPS", "4")))
    transcript: list[dict[str, Any]] = []
    usage_totals = {"prompt_tokens": 0, "completion_tokens": 0}
    total_cost_vnd = 0
    last_model = client.model
    base_payload = {
        **payload,
        "agent_contract": {
            "mode": "tool_loop",
            "available_tools": AGENT_TOOLS,
            "step_schema": {
                "ready": False,
                "rationale": "short reason, no hidden chain-of-thought",
                "action": "inspect_profile|read_section|search_sources|get_weather|risk_check",
                "action_input": {},
            },
            "final_schema": {
                "ready": True,
                "rationale": "short reason, no hidden chain-of-thought",
                "final": {
                    "content": ["..."],
                    "summary": "...",
                    "risk_notes": ["..."],
                    "disclaimer": "...",
                    "confidence": "confirmed|likely|unverified",
                    "needs_human_review": True,
                    "source_urls": ["..."],
                },
            },
        },
    }

    for step in range(max_steps):
        step_payload = {**base_payload, "previous_observations": transcript}
        raw = client.complete_json(system=system, user=json.dumps(step_payload, ensure_ascii=False, default=str))
        last_model = raw.get("_model", last_model)
        usage = raw.get("_usage") or {}
        usage_totals["prompt_tokens"] += int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        usage_totals["completion_tokens"] += int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        if isinstance(raw.get("_cost"), dict):
            total_cost_vnd += int(raw["_cost"].get("cost_vnd") or 0)

        if raw.get("ready") is True and isinstance(raw.get("final"), dict):
            final = dict(raw["final"])
            final["_usage"] = usage_totals
            final["_model"] = last_model
            final["_cost"] = {"cost_vnd": total_cost_vnd}
            final["_agent_trace"] = transcript
            return final

        action = str(raw.get("action") or "")
        action_input = raw.get("action_input") if isinstance(raw.get("action_input"), dict) else {}
        with span("agent.tool", agent=name, tool=action):
            observation = toolbox.run(action, action_input)
        transcript.append(
            {
                "step": step + 1,
                "agent": name,
                "rationale": str(raw.get("rationale") or "")[:500],
                "action": action,
                "action_input": action_input,
                "observation": _compact_observation(observation),
            }
        )

    fallback = client.complete_json(
        system=system,
        user=json.dumps({**base_payload, "previous_observations": transcript, "instruction": "Return final_schema now."}, ensure_ascii=False, default=str),
    )
    final = fallback.get("final") if isinstance(fallback.get("final"), dict) else fallback
    final = dict(final)
    final["_usage"] = usage_totals
    final["_model"] = fallback.get("_model", last_model)
    final["_cost"] = fallback.get("_cost", {"cost_vnd": total_cost_vnd})
    final["_agent_trace"] = transcript
    return final


def _compact_observation(value: dict[str, Any]) -> dict[str, Any]:
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= 1200:
        return value
    return {"truncated": True, "preview": text[:1200]}


def _merge_section(section: dict, payload: dict[str, Any]) -> dict:
    merged = dict(section)
    for key in ["content", "notes", "packing"]:
        if isinstance(payload.get(key), list):
            merged[key] = payload[key]
    for key in ["summary", "disclaimer", "verification_status"]:
        if isinstance(payload.get(key), str):
            merged[key] = payload[key]
    if isinstance(payload.get("risk_notes"), list):
        merged["risk_notes"] = payload["risk_notes"]
    if isinstance(payload.get("needs_human_review"), bool):
        merged["needs_human_review"] = payload["needs_human_review"]
    merged["ai_confidence"] = payload.get("confidence", "unverified")
    if isinstance(payload.get("_agent_trace"), list):
        merged["agent_observations"] = payload["_agent_trace"]
    return merged


def _section_key(worker: str) -> str:
    return {
        "visa": "visa",
        "payment": "payment",
        "internet": "internet",
        "weather_packing": "weather",
    }.get(worker, worker)


def _result_to_dict(result: AgentResult) -> dict:
    return {
        "agent": result.name,
        "ok": result.ok,
        "error": result.error,
        "confidence": result.payload.get("confidence"),
        "model": result.payload.get("_model"),
        "usage": result.payload.get("_usage"),
        "cost": result.payload.get("_cost"),
        "tool_steps": len(result.payload.get("_agent_trace") or []),
    }


def _sum_agent_cost(plan: AgentResult, results: list[AgentResult]) -> int:
    total = 0
    for result in [plan, *results]:
        cost = result.payload.get("_cost") if result.payload else None
        if isinstance(cost, dict):
            total += int(cost.get("cost_vnd") or 0)
    return total


def _cache_key(model: str, system: str, user: str, temperature: float) -> str:
    raw = json.dumps(
        {"model": model, "system": system, "user": user, "temperature": temperature},
        ensure_ascii=False,
        sort_keys=True,
    )
    return sha256(raw.encode("utf-8")).hexdigest()


SUPERVISOR_SYSTEM = prompt("supervisor").content
BASE_WORKER_RULES = prompt("worker_base").content

WORKER_SYSTEMS = {
    "visa": BASE_WORKER_RULES + "\nBạn chuyên visa Trung Quốc cho người Việt. Ưu tiên CVASC trong source_allowlist.",
    "payment": BASE_WORKER_RULES + "\nBạn chuyên Alipay/Weixin Pay cho khách quốc tế đến Trung Quốc. Ưu tiên nguồn Ant Group và Tencent trong source_allowlist.",
    "internet": BASE_WORKER_RULES + "\nBạn chuyên checklist internet/app. Phần này dễ thay đổi, mặc định cần xác minh thủ công nếu thiếu nguồn chính thức.",
    "weather_packing": BASE_WORKER_RULES + "\nBạn chuyên thời tiết và hành lý. Dùng forecast/live data hiện có, không gọi là dự báo dài hạn nếu chỉ là seasonal average.",
}
