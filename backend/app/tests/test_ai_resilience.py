import time

import pytest

from app.services import ai_agents


def test_circuit_breaker_blocks_openrouter_when_open(monkeypatch):
    monkeypatch.setattr(ai_agents, "_CIRCUIT_OPEN_UNTIL", time.time() + 30)
    monkeypatch.setattr(ai_agents.client, "api_key", "test")
    monkeypatch.setenv("ABOARD_AI_ENABLED", "1")

    with pytest.raises(RuntimeError, match="circuit breaker"):
        ai_agents.client.complete_json(system="{}", user="{}")

    monkeypatch.setattr(ai_agents, "_CIRCUIT_OPEN_UNTIL", 0.0)
