import json
import time as _time_module
from collections import defaultdict, deque
from datetime import date, datetime, timezone
from hmac import compare_digest
from ipaddress import ip_address, ip_network
from time import perf_counter
from threading import Lock
from os import getenv
from uuid import UUID, uuid4

from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response as FastAPIResponse
from fastapi.responses import StreamingResponse

from app.core.env import env_bool, env_int, env_list, load_env_file
load_env_file()

from app.core.pii import redact_pii
from app.core.schemas import (
    ExportRequest,
    FeedbackRequest,
    FeedbackResponse,
    HealthResponse,
    PackGenerateRequest,
    PackGenerateResponse,
    RecommendationResponse,
    ReviewUpdateRequest,
    TripProfileCreate,
)
from app.services.pack import build_pack, render_pdf_bytes, render_text
from app.services.recommendations import build_recommendations
from app.services.metrics import metrics
from app.services.review import review_queue, update_review
from app.services.jobs import generation_jobs
from app.services.source_freshness import source_freshness_report
from app.services.runtime_manifest import runtime_manifest
from app.services.store import hash_share_token, store

VERSION = "0.1.0-mvp"
DEFAULT_ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]
COOKIE_SECURE = env_bool("ABOARD_COOKIE_SECURE", False)
ADMIN_API_TOKEN = env_list("ABOARD_ADMIN_API_TOKENS", [])
TRUST_PROXY_HEADERS = env_bool("ABOARD_TRUST_PROXY_HEADERS", False)
TRUSTED_PROXY_CIDRS = env_list("ABOARD_TRUSTED_PROXY_CIDRS", ["127.0.0.1/32", "::1/128"])
RATE_LIMIT_REQUESTS = env_int("ABOARD_RATE_LIMIT_REQUESTS", 120)
RATE_LIMIT_WINDOW_SECONDS = env_int("ABOARD_RATE_LIMIT_WINDOW_SECONDS", 60)
MAX_BODY_BYTES = env_int("ABOARD_MAX_BODY_BYTES", 1_000_000)
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
rate_limit_hits: dict[str, deque[float]] = defaultdict(deque)
rate_limit_lock = Lock()

app = FastAPI(title="Aboard China Trip Readiness API", version=VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=env_list("ABOARD_ALLOWED_ORIGINS", DEFAULT_ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Session-ID", "X-Share-Token", "X-Admin-Token", "X-Request-ID"],
)


@app.middleware("http")
async def record_request_metrics(request, call_next):
    start = perf_counter()
    request_id = request.headers.get("X-Request-ID") or str(uuid4())
    content_length = request.headers.get("content-length")
    try:
        body_bytes = int(content_length) if content_length else 0
    except ValueError:
        body_bytes = 0
    if body_bytes > MAX_BODY_BYTES:
        return FastAPIResponse(
            content=json.dumps({"detail": "Request body too large"}),
            status_code=413,
            media_type="application/json",
            headers={"X-Request-ID": request_id, **SECURITY_HEADERS},
        )
    client_host = _client_identity(request)
    with rate_limit_lock:
        hits = rate_limit_hits[client_host]
        while hits and start - hits[0] > RATE_LIMIT_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= RATE_LIMIT_REQUESTS:
            return FastAPIResponse(
                content=json.dumps({"detail": "Rate limit exceeded"}),
                status_code=429,
                media_type="application/json",
                headers={"X-Request-ID": request_id, **SECURITY_HEADERS},
            )
        hits.append(start)
    response = await call_next(request)
    latency_ms = round((perf_counter() - start) * 1000, 2)
    metrics.record(
        "http_request",
        {
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "latency_ms": latency_ms,
            "request_id": request_id,
            "cost_vnd": 0,
        },
    )
    response.headers["X-Latency-Ms"] = str(latency_ms)
    response.headers["X-Request-ID"] = request_id
    for key, value in SECURITY_HEADERS.items():
        response.headers.setdefault(key, value)
    return response


def _session(response: Response, session_id: str | None, cookie_session: str | None) -> UUID:
    raw = session_id or cookie_session
    if raw:
        try:
            parsed = UUID(raw)
            if store.has_session(parsed):
                return parsed
        except ValueError:
            pass

    created = store.create_session()
    response.set_cookie(
        key="session_id",
        value=str(created),
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=90 * 24 * 60 * 60,
    )
    return created


def _existing_session(session_id: str | None, cookie_session: str | None) -> UUID:
    raw = session_id or cookie_session
    if not raw:
        raise HTTPException(status_code=401, detail="Session is required")
    try:
        parsed = UUID(raw)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid session")
    if not store.has_session(parsed):
        raise HTTPException(status_code=401, detail="Unknown session")
    return parsed


def _require_profile_owner(profile_id: UUID, session_id: UUID):
    profile = store.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    if profile.session_id != session_id:
        raise HTTPException(status_code=403, detail="Profile does not belong to this session")
    return profile


def _require_pack_owner(pack_id: UUID, session_id: UUID):
    pack = store.get_pack(pack_id)
    if not pack:
        raise HTTPException(status_code=404, detail="Pack not found")
    profile = store.get_profile(pack.profile_id)
    if not profile or profile.session_id != session_id:
        raise HTTPException(status_code=403, detail="Pack does not belong to this session")
    return pack


def _validate_share_token(pack, share_token: str | None) -> bool:
    return bool(
        share_token
        and pack.share_token
        and compare_digest(pack.share_token, hash_share_token(share_token))
        and pack.share_token_expiry
        and pack.share_token_expiry >= datetime.now(timezone.utc)
    )


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    if not ADMIN_API_TOKEN:
        raise HTTPException(status_code=503, detail="Admin API token is not configured")
    if not x_admin_token or not any(compare_digest(x_admin_token, token) for token in ADMIN_API_TOKEN):
        raise HTTPException(status_code=403, detail="Admin token is invalid")


def _client_identity(request: Request) -> str:
    client_host = request.client.host if request.client else "unknown"
    if not TRUST_PROXY_HEADERS or not _is_trusted_proxy(client_host):
        return client_host
    forwarded_for = request.headers.get("x-forwarded-for")
    if not forwarded_for:
        return client_host
    return forwarded_for.split(",", 1)[0].strip() or client_host


def _is_trusted_proxy(host: str) -> bool:
    try:
        address = ip_address(host)
    except ValueError:
        return False
    for cidr in TRUSTED_PROXY_CIDRS:
        try:
            if address in ip_network(cidr, strict=False):
                return True
        except ValueError:
            continue
    return False


@app.post("/api/trip/profile")
def create_profile(
    payload: TripProfileCreate,
    response: Response,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    sid = _session(response, x_session_id, session_id)
    profile = store.create_profile(sid, payload)
    return {"profile_id": profile.profile_id}


@app.post("/api/recommendations", response_model=RecommendationResponse)
def recommendations(
    payload: dict,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    try:
        profile_id = UUID(str(payload["profile_id"]))
    except (KeyError, ValueError):
        raise HTTPException(status_code=422, detail="profile_id is required")
    sid = _existing_session(x_session_id, session_id)
    profile = _require_profile_owner(profile_id, sid)

    recs = build_recommendations(profile)
    store.audit(profile.session_id, "recommendations_viewed", {"count": len(recs), "latency_ms": 0, "source_coverage_pct": 100})
    return {"recommendations": recs}


@app.post(
    "/api/pack/generate",
    response_model=PackGenerateResponse,
    deprecated=True,
    summary="[DEPRECATED] Synchronous pack generation",
    description=(
        "**Deprecated** — use `POST /api/pack/jobs` instead.\n\n"
        "This endpoint still works but blocks the HTTP connection for the full "
        "LLM generation time (10–30 s). It now routes internally through the "
        "job queue (Fix 6) for consistency, waits for completion, then returns.\n\n"
        "Clients should migrate to the async job flow:\n"
        "1. `POST /api/pack/jobs` → get `job_id`\n"
        "2. Poll `GET /api/pack/jobs/{job_id}` until `status == 'succeeded'`\n"
        "3. Read pack via `GET /api/pack/{pack_id}`"
    ),
)
def generate_pack(
    payload: PackGenerateRequest,
    response: Response,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    # Fix 6: always go through the job queue for consistency.
    # Previously there were TWO code paths — direct build_pack() call here, and
    # the async job queue endpoint.  Having two paths created subtle divergence
    # (different error handling, audit events, worker process vs inline).
    # Now: enqueue + run inline + wait → same execution path as the worker.
    sid = _existing_session(x_session_id, session_id)
    profile = _require_profile_owner(payload.profile_id, sid)
    profile.selected_destinations = payload.selected_destination_ids
    store.save_profile(profile)

    job = generation_jobs.create(profile.profile_id, payload.selected_destination_ids)
    job_id = UUID(job["job_id"])
    store.audit(
        profile.session_id,
        "pack_generation_started",
        {"profile_id": str(profile.profile_id), "job_id": job["job_id"], "via": "deprecated_sync_endpoint"},
    )

    # Run synchronously in-process (same as ABOARD_INLINE_JOBS=1) and wait.
    generation_jobs.submit(job_id, build_pack, profile, payload.selected_destination_ids)

    import time
    timeout_s = int(getenv("ABOARD_SYNC_GENERATION_TIMEOUT", "120"))
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        current = generation_jobs.get(job_id)
        if current and current["status"] == "succeeded":
            response.headers["Deprecation"] = "true"
            response.headers["Link"] = '</api/pack/jobs>; rel="successor-version"'
            return {"pack_id": current["pack_id"], "status": "ready"}
        if current and current["status"] == "failed":
            raise HTTPException(status_code=500, detail=f"Pack generation failed: {current.get('error')}")
        time.sleep(0.5)

    raise HTTPException(status_code=504, detail="Pack generation timed out — use /api/pack/jobs for async flow")


@app.post("/api/pack/jobs")
def enqueue_pack_generation(
    payload: PackGenerateRequest,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    sid = _existing_session(x_session_id, session_id)
    profile = _require_profile_owner(payload.profile_id, sid)
    profile.selected_destinations = payload.selected_destination_ids
    store.save_profile(profile)
    job = generation_jobs.create(profile.profile_id, payload.selected_destination_ids)
    store.audit(profile.session_id, "pack_generation_queued", {"job_id": job["job_id"], "profile_id": str(profile.profile_id)})
    if getenv("ABOARD_INLINE_JOBS", "0") == "1":
        generation_jobs.submit(UUID(job["job_id"]), build_pack, profile, payload.selected_destination_ids)
    return job


@app.get("/api/pack/jobs/{job_id}")
def get_pack_job(
    job_id: UUID,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    _existing_session(x_session_id, session_id)
    job = generation_jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/pack/jobs", dependencies=[Depends(require_admin)])
def list_pack_jobs(limit: int = 100):
    return {"items": generation_jobs.list(limit=min(max(limit, 1), 500))}


@app.post("/api/pack/jobs/recover", dependencies=[Depends(require_admin)])
def recover_pack_jobs(stale_after_minutes: int = 30):
    return generation_jobs.recover_stale(stale_after_minutes=min(max(stale_after_minutes, 1), 24 * 60))


@app.get("/api/pack/{pack_id}")
def get_pack(
    pack_id: UUID,
    share_token: str | None = Query(default=None),
    x_share_token: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    pack = store.get_pack(pack_id)
    if not pack:
        raise HTTPException(status_code=404, detail="Pack not found")
    if not _validate_share_token(pack, x_share_token or share_token):
        sid = _existing_session(x_session_id, session_id)
        pack = _require_pack_owner(pack_id, sid)
    return pack


@app.get("/api/pack/{pack_id}/stream")
def stream_pack(
    pack_id: UUID,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    sid = _existing_session(x_session_id, session_id)
    pack = _require_pack_owner(pack_id, sid)

    def events():
        for section_name, content in pack.sections.items():
            payload = json.dumps({"section": section_name, "content": content}, default=str)
            yield f"event: section_ready\ndata: {payload}\n\n"
        yield f"event: done\ndata: {json.dumps({'pack_id': str(pack_id)})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/pack/{pack_id}/export")
def export_pack(
    pack_id: UUID,
    payload: ExportRequest,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    sid = _existing_session(x_session_id, session_id)
    pack = _require_pack_owner(pack_id, sid)
    pack.export_status = "exported"
    store.save_pack(pack)
    profile = store.get_profile(pack.profile_id)
    store.audit(profile.session_id if profile else None, "pack_exported", {"format": payload.format})
    if payload.format == "text":
        return {"text": render_text(pack)}
    return {"download_url": f"/api/pack/{pack_id}/export.pdf?expires_in=3600"}


@app.get("/api/pack/{pack_id}/export.pdf")
def export_pack_pdf(
    pack_id: UUID,
    share_token: str | None = Query(default=None),
    x_share_token: str | None = Header(default=None),
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    pack = store.get_pack(pack_id)
    if not pack:
        raise HTTPException(status_code=404, detail="Pack not found")
    if not _validate_share_token(pack, x_share_token or share_token):
        sid = _existing_session(x_session_id, session_id)
        pack = _require_pack_owner(pack_id, sid)
    return FastAPIResponse(
        content=render_pdf_bytes(pack),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="trip-readiness-pack-{pack_id}.pdf"'},
    )


@app.get("/api/pack/{pack_id}/share")
def share_pack(
    pack_id: UUID,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    sid = _existing_session(x_session_id, session_id)
    _require_pack_owner(pack_id, sid)
    token, expiry = store.create_share_token(pack_id)
    saved_pack = store.get_pack(pack_id)
    profile = store.get_profile(saved_pack.profile_id) if saved_pack else None
    store.audit(profile.session_id if profile else None, "pack_shared", {"expires_in_days": 30})
    return {"share_url": f"/share/{pack_id}#token={token}", "expires_at": expiry}


@app.delete("/api/pack/{pack_id}/share")
def revoke_share(
    pack_id: UUID,
    x_session_id: str | None = Header(default=None),
    session_id: str | None = Cookie(default=None),
):
    sid = _existing_session(x_session_id, session_id)
    _require_pack_owner(pack_id, sid)
    store.revoke_share_token(pack_id)
    saved_pack = store.get_pack(pack_id)
    profile = store.get_profile(saved_pack.profile_id) if saved_pack else None
    store.audit(profile.session_id if profile else None, "share_token_revoked", {})
    return {"status": "revoked"}


@app.post("/api/feedback", response_model=FeedbackResponse)
def feedback(payload: FeedbackRequest, response: Response, x_session_id: str | None = Header(default=None), session_id: str | None = Cookie(default=None)):
    sid = _session(response, x_session_id, session_id)
    comment, had_pii = redact_pii(payload.comment)
    feedback_id = uuid4()
    store.audit(
        sid,
        "feedback_submitted",
        {
            "feedback_id": str(feedback_id),
            "rating": payload.rating,
            "issue_type": payload.issue_type,
            "comment": comment,
            "pii_redacted": had_pii,
        },
    )
    return {"feedback_id": feedback_id}


@app.get("/api/dictionary/lookup")
def dictionary_lookup(q: str = Query(..., min_length=1, max_length=100), limit: int = 20):
    """
    Tra cứu CC-CEDICT — Trung ↔ Anh, offline, dữ liệu thật (125k từ).

    Tự nhận diện input:
      - Chữ Hán (你好)     → khớp hanzi exact + prefix
      - Pinyin (ni hao)    → khớp âm không dấu
      - Tiếng Anh (hello)  → tìm trong định nghĩa

    Không cần auth — đây là tra từ điển công khai.
    """
    from app.services.dictionary import dictionary
    results = dictionary.lookup(q, limit=min(max(limit, 1), 50))
    return {"query": q, "count": len(results), "results": results}


@app.get("/api/dictionary/stats")
def dictionary_stats():
    """Thông tin từ điển: số entry, nguồn, đã load chưa."""
    from app.services.dictionary import dictionary
    return dictionary.stats()


@app.get("/api/flights/search")
def flight_search(
    from_airport: str = Query(..., min_length=3, max_length=3),
    to_airport: str = Query(..., min_length=3, max_length=3),
    departure_date: date = Query(...),
    adults: int = Query(1, ge=1, le=9),
):
    """Search live one-way economy flights through the optional fast-flights adapter."""
    from app.services.flights import search_flights

    try:
        return search_flights(from_airport, to_airport, departure_date, adults)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@app.get("/api/health", response_model=HealthResponse)
def health():
    # Fix 2: query DB directly instead of scanning in-memory audit_log list.
    if hasattr(store, "today_cost_vnd"):
        today_cost = store.today_cost_vnd()
    else:
        today_cost = sum(
            item["cost_vnd"]
            for item in store.audit_log
            if item["created_at"].date() == datetime.now(timezone.utc).date()
        )
    return {"status": "ok", "version": VERSION, "cost_per_pack_today_vnd": today_cost}


@app.get("/api/ready")
def readiness():
    if not store.ping():
        raise HTTPException(status_code=503, detail="Store is not ready")
    return {
        "status": "ready",
        "version": VERSION,
        "store": getattr(store, "backend", "json"),
        **store.counts(),
    }


@app.get("/api/metrics/summary", dependencies=[Depends(require_admin)])
def metrics_summary():
    return metrics.summary()


@app.get("/api/metrics/events", dependencies=[Depends(require_admin)])
def metrics_events(limit: int = 200):
    return {"events": metrics.list_events(limit=min(max(limit, 1), 1000))}


@app.get("/api/review/queue", dependencies=[Depends(require_admin)])
def get_review_queue():
    return {"items": review_queue()}


@app.get("/api/sources/freshness", dependencies=[Depends(require_admin)])
def get_source_freshness():
    return source_freshness_report(list(store.sources.values()))


@app.get("/api/runtime/manifest", dependencies=[Depends(require_admin)])
def get_runtime_manifest():
    return runtime_manifest()


@app.get("/api/admin/eval-history", dependencies=[Depends(require_admin)])
def get_eval_history(limit: int = 30):
    """
    Trả lịch sử các lần chạy eval (mới nhất trước).
    Dùng để hiển thị trend pass rate và judge score trên monitoring dashboard.
    """
    from app.services.evals import list_eval_history
    runs = list_eval_history(limit=min(max(limit, 1), 100))
    return {"runs": runs, "count": len(runs)}


@app.get("/api/admin/eval-history/latest", dependencies=[Depends(require_admin)])
def get_eval_latest():
    """Lấy kết quả lần chạy eval gần nhất — dùng cho status badge trên dashboard."""
    from app.services.evals import list_eval_history
    runs = list_eval_history(limit=1)
    return runs[0] if runs else {"ts": None, "tier1": None, "tier2": None}


@app.post("/api/admin/run-evals", dependencies=[Depends(require_admin)])
def trigger_evals(tier: int = 1):
    """
    Chạy eval trực tiếp từ dashboard — không cần terminal.

    tier=1 (default): chỉ guardrail evals, ~2 giây, không cần LLM.
    tier=2:           guardrail + LLM quality evals, ~90 giây, cần API key.

    Kết quả tự động lưu vào eval_history.jsonl.
    """
    from app.services.evals import run_guardrail_evals, run_llm_evals, save_eval_run

    t1 = run_guardrail_evals()
    t2 = None
    if tier >= 2:
        t2 = run_llm_evals(with_judge=True)

    saved = save_eval_run(t1, t2, trigger="dashboard")
    return {
        "ts": saved["ts"],
        "trigger": "dashboard",
        "tier1": saved["tier1"],
        "tier2": saved.get("tier2"),
        "all_pass": t1["failed"] == 0 and (not t2 or t2.get("skipped") or t2["failed"] == 0),
    }


@app.patch("/api/review/{pack_id}/{section_name}")
def patch_review(
    pack_id: UUID,
    section_name: str,
    payload: ReviewUpdateRequest,
    _: None = Depends(require_admin),
):
    try:
        return update_review(pack_id, section_name, payload.status, payload.reviewer_note)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
