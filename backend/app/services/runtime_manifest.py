from os import getenv

from app.services.ai_agents import AGENT_TOOLS, client
from app.services.budget import budget_snapshot
from app.services.prompts import prompt_manifest


def runtime_manifest() -> dict:
    return {
        "ai": {
            "enabled": client.enabled,
            "model": client.model,
            "fallback_models": client.fallback_models,
            "agent_max_steps": int(getenv("ABOARD_AGENT_MAX_STEPS", "4")),
            "max_cost_vnd_per_call": int(getenv("ABOARD_AI_MAX_COST_VND_PER_CALL", "1000")),
            "circuit_failures": int(getenv("ABOARD_AI_CIRCUIT_FAILURES", "5")),
            "circuit_reset_seconds": int(getenv("ABOARD_AI_CIRCUIT_RESET_SECONDS", "60")),
        },
        "tools": AGENT_TOOLS,
        "prompts": prompt_manifest(),
        "budget": budget_snapshot(),
        "live_api_enabled": getenv("ABOARD_LIVE_API", "1") != "0",
    }
