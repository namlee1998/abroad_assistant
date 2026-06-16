import time
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.services.jobs import generation_jobs
from app.worker import run_once


def test_async_pack_job_flow():
    generation_jobs.jobs.clear()
    client = TestClient(app)
    profile_response = client.post(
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
    recs = client.post("/api/recommendations", json={"profile_id": profile_id}).json()["recommendations"]

    job_response = client.post(
        "/api/pack/jobs",
        json={"profile_id": profile_id, "selected_destination_ids": [recs[0]["destination_id"]]},
    )

    assert job_response.status_code == 200
    job_id = job_response.json()["job_id"]
    for _ in range(20):
        run_once()
        job = client.get(f"/api/pack/jobs/{job_id}").json()
        if job["status"] == "succeeded":
            break
        time.sleep(0.05)

    assert job["status"] == "succeeded"
    assert job["pack_id"]


def test_admin_can_list_pack_jobs():
    client = TestClient(app)

    response = client.get("/api/pack/jobs", headers={"X-Admin-Token": "local-dev-admin-token"})

    assert response.status_code in {200, 503}


def test_job_claim_next_marks_running():
    generation_jobs.jobs.clear()
    job = generation_jobs.create(profile_id=uuid4(), selected_destination_ids=["chengdu"])

    claimed = generation_jobs.claim_next()

    assert claimed
    assert claimed["job_id"] == job["job_id"]
    assert claimed["status"] == "running"


def test_worker_run_once_processes_queued_job():
    generation_jobs.jobs.clear()
    client = TestClient(app)
    profile_response = client.post(
        "/api/trip/profile",
        json={
            "month": 10,
            "duration_days": 5,
            "party_size": 2,
            "interests": ["food"],
            "experience_level": "first_time",
        },
    )
    profile_id = profile_response.json()["profile_id"]
    recs = client.post("/api/recommendations", json={"profile_id": profile_id}).json()["recommendations"]
    job = generation_jobs.create(profile_id=profile_id, selected_destination_ids=[recs[0]["destination_id"]])

    assert run_once() is True
    completed = generation_jobs.get(job["job_id"])

    assert completed["status"] == "succeeded"
    assert completed["pack_id"]
