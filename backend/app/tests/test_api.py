import os
from unittest.mock import patch

from fastapi.testclient import TestClient

os.environ["ABOARD_LIVE_API"] = "0"
os.environ["ABOARD_AI_ENABLED"] = "0"
os.environ["ABOARD_ADMIN_API_TOKENS"] = ""

from app.main import app
from app.services import store as store_module
from app.services.store import store


client = TestClient(app)


def test_trip_pack_flow_has_high_risk_sources_and_disclaimers():
    profile_response = client.post(
        "/api/trip/profile",
        json={
            "month": 10,
            "duration_days": 5,
            "party_size": 2,
            "interests": ["culture", "food"],
            "experience_level": "first_time",
        },
    )
    assert profile_response.status_code == 200
    profile_id = profile_response.json()["profile_id"]

    rec_response = client.post("/api/recommendations", json={"profile_id": profile_id})
    assert rec_response.status_code == 200
    recommendations = rec_response.json()["recommendations"]
    assert 3 <= len(recommendations) <= 5
    assert any(item["warning"] for item in recommendations)

    pack_response = client.post(
        "/api/pack/generate",
        json={"profile_id": profile_id, "selected_destination_ids": [recommendations[0]["destination_id"]]},
    )
    assert pack_response.status_code == 200
    pack_id = pack_response.json()["pack_id"]

    pack = client.get(f"/api/pack/{pack_id}").json()
    assert pack["sections"]["visa"]["source"]["url"]
    assert pack["sections"]["visa"]["disclaimer"]
    assert pack["sections"]["payment"]["source"]["url"]
    assert pack["sections"]["booking"]["disclaimer"]
    assert pack["sections"]["booking"]["needs_human_review"] is True
    assert pack["sections"]["travel_tools"]["offline_maps"]
    assert pack["sections"]["travel_tools"]["needs_human_review"] is True
    assert pack["sources"]

    stream_response = client.get(f"/api/pack/{pack_id}/stream")
    assert stream_response.status_code == 200
    assert "event: section_ready" in stream_response.text
    assert "event: done" in stream_response.text

    pdf_response = client.get(f"/api/pack/{pack_id}/export.pdf")
    assert pdf_response.status_code == 200
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert pdf_response.content.startswith(b"%PDF")


def test_feedback_redacts_pii_before_audit():
    response = client.post(
        "/api/feedback",
        json={
            "answer_id": "visa",
            "rating": "wrong_source",
            "issue_type": "inaccurate",
            "comment": "Passport B12345678 and card 4111 1111 1111 1111",
        },
    )
    assert response.status_code == 200
    last_event = store.audit_log[-1]
    assert "[REDACTED]" in last_event["payload"]["comment"]
    assert "B12345678" not in last_event["payload"]["comment"]


def test_pack_requires_owner_session_or_share_token():
    owner = TestClient(app)
    profile_response = owner.post(
        "/api/trip/profile",
        json={
            "month": 10,
            "duration_days": 5,
            "party_size": 2,
            "interests": ["culture"],
            "experience_level": "first_time",
        },
    )
    profile_id = profile_response.json()["profile_id"]
    rec_response = owner.post("/api/recommendations", json={"profile_id": profile_id})
    destination_id = rec_response.json()["recommendations"][0]["destination_id"]
    pack_response = owner.post(
        "/api/pack/generate",
        json={"profile_id": profile_id, "selected_destination_ids": [destination_id]},
    )
    pack_id = pack_response.json()["pack_id"]

    anonymous = TestClient(app)
    assert anonymous.get(f"/api/pack/{pack_id}").status_code == 401
    assert anonymous.get(f"/api/pack/{pack_id}/stream").status_code == 401
    assert anonymous.post(f"/api/pack/{pack_id}/export", json={"format": "text"}).status_code == 401

    share_response = owner.get(f"/api/pack/{pack_id}/share")
    token = share_response.json()["share_url"].split("token=", 1)[1]
    assert anonymous.get(f"/api/pack/{pack_id}?share_token={token}").status_code == 200


def test_admin_endpoints_require_configured_token():
    anonymous = TestClient(app)
    assert anonymous.get("/api/metrics/summary").status_code == 503
    assert anonymous.get("/api/review/queue").status_code == 503


def test_security_headers_and_body_size_limit():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"

    large_comment = "x" * 1_000_200
    too_large = client.post(
        "/api/feedback",
        json={
            "answer_id": "visa",
            "rating": "unhelpful",
            "issue_type": "other",
            "comment": large_comment,
        },
    )
    assert too_large.status_code == 413


def test_dictionary_lookup_uses_cedict_data():
    response = client.get("/api/dictionary/lookup", params={"q": "你好", "limit": 2})
    assert response.status_code == 200
    assert response.json()["results"]
    assert response.json()["results"][0]["simplified"] == "你好"


def test_flight_search_has_disabled_fallback_by_default():
    with patch.dict(os.environ, {"ABOARD_LIVE_FLIGHTS": "0"}):
        response = client.get(
            "/api/flights/search",
            params={"from_airport": "HAN", "to_airport": "PVG", "departure_date": "2026-07-01"},
        )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "disabled"
    assert payload["provider"] == "fast-flights (AWeirdDev/flights)"
    assert payload["search_url"].startswith("https://www.google.com/travel/flights")


def test_store_factory_uses_postgres_when_database_url_is_set():
    with patch.dict(os.environ, {"ABOARD_DATABASE_URL": "postgresql://example/db"}):
        with patch.object(store_module, "PostgresStore") as postgres_store:
            selected = store_module.build_store()

    postgres_store.assert_called_once_with("postgresql://example/db")
    assert selected == postgres_store.return_value
