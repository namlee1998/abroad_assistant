from datetime import datetime, timezone
from uuid import uuid4

from app.core.schemas import TripProfile
from app.services.ai_agents import AgentToolbox, _run_agent


def test_worker_agent_calls_tool_before_final(monkeypatch):
    calls = []

    def fake_complete_json(*, system, user, temperature=0.2):
        calls.append(user)
        if len(calls) == 1:
            return {
                "ready": False,
                "rationale": "Need current section before deciding.",
                "action": "read_section",
                "action_input": {"section": "visa"},
                "_usage": {"prompt_tokens": 10, "completion_tokens": 5},
                "_model": "test-model",
                "_cost": {"cost_vnd": 1},
            }
        return {
            "ready": True,
            "rationale": "Observation is enough for a conservative visa checklist.",
            "final": {
                "content": ["Kiểm tra checklist visa với nguồn chính thức trước khi nộp."],
                "summary": "Visa cần xác minh theo nguồn chính thức.",
                "risk_notes": ["Không đảm bảo kết quả visa."],
                "disclaimer": "Thông tin tham khảo, cần kiểm tra với CVASC/lãnh sự.",
                "confidence": "unverified",
                "needs_human_review": True,
                "source_urls": ["https://bio.visaforchina.cn/SGN3_EN/qianzhengyewu/jichuzhishi/banliliucheng"],
            },
            "_usage": {"prompt_tokens": 12, "completion_tokens": 7},
            "_model": "test-model",
            "_cost": {"cost_vnd": 2},
        }

    monkeypatch.setattr("app.services.ai_agents.client.complete_json", fake_complete_json)
    profile = TripProfile(
        profile_id=uuid4(),
        session_id=uuid4(),
        month=10,
        duration_days=5,
        party_size=2,
        interests=["culture"],
        experience_level="first_time",
        travel_purpose="tourism",
        marriage_cert_history=False,
        origin_city="hanoi",
        selected_destinations=["beijing"],
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    sources = [
        {
            "title": "CVASC Ho Chi Minh City - visa procedure",
            "url": "https://bio.visaforchina.cn/SGN3_EN/qianzhengyewu/jichuzhishi/banliliucheng",
            "source_type": "official",
            "risk_level": "high",
            "confidence": "confirmed",
        }
    ]
    sections = {"visa": {"title": "Visa checklist", "content": ["Chuẩn bị hồ sơ."]}}
    toolbox = AgentToolbox(profile, ["Bắc Kinh"], sections, sources)

    result = _run_agent(
        "visa",
        "Return JSON only.",
        {"task": "Enrich visa", "context": {"available_tools": ["read_section"]}},
        source_allowlist=sources,
        toolbox=toolbox,
    )

    assert result.ok is True
    assert len(calls) == 2
    assert result.payload["content"]
    assert result.payload["needs_human_review"] is True
    assert result.payload["_agent_trace"][0]["action"] == "read_section"
    assert result.payload["_agent_trace"][0]["observation"]["section"] == "visa"
