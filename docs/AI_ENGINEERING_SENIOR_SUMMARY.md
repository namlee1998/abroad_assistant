# Báo cáo tổng hợp năng lực AI Engineering Senior

## Tổng quan

Dự án Aboard Chatbot đã được nâng cấp từ một MVP travel-readiness thành một hệ thống AI Engineering production-oriented cho người Việt chuẩn bị đi Trung Quốc. Hệ thống hiện có frontend Next.js, backend FastAPI, Postgres persistence, multi-agent tool-calling workflow, guardrails, evals, logging/metrics, worker queue, review operations và deployment templates.

Mục tiêu của các nâng cấp là đưa dự án vượt khỏi mức demo: agent phải có quan sát qua tool trước khi kết luận, dữ liệu người dùng nhìn thấy phải có số cụ thể, luồng tạo pack phải có job queue và worker riêng, còn vận hành phải có metrics, eval, review và runtime manifest. Báo cáo này cũng ghi rõ giới hạn hiện tại: một số phần là production scaffold đã chạy được, nhưng chưa thay thế cho load test, distributed tracing thật và vận hành production dài hạn.

## Kiến trúc tổng thể

- Frontend: Next.js App Router, UI lập hồ sơ chuyến đi, chọn top điểm đến, tạo bảng chuẩn bị, hiển thị agent status và các số liệu định lượng.
- Backend: FastAPI API service, typed request/response models bằng Pydantic.
- Database: Postgres schema cho sessions, profiles, source records, readiness packs, feedback, audit logs, review events và generation jobs.
- Worker: process riêng `python -m app.worker` claim job từ Postgres và tạo pack.
- Docker Compose: local full-stack runtime gồm frontend, backend, worker và postgres.
- Deploy templates: cấu hình production env và compose production scaffold trong `deploy/`.

## Multi-Agent System

Hệ thống hiện dùng supervisor-worker agent architecture.

- Supervisor agent chọn worker cần chạy.
- Worker agents hiện có: visa, payment, internet, weather_packing.
- Mỗi worker phải đi qua vòng tool-observation trước khi trả lời cuối.
- Tool registry gồm: `inspect_profile`, `read_section`, `search_sources`, `get_weather`, `risk_check`.
- Agent trace được lưu vào pack để debug và hiển thị worker count, tool steps, model, cost.
- Agent không được tự tạo nguồn ngoài allowlist.

## Tool-Calling Agent Loop

Luồng agent hiện tại:

1. Nhận trip profile và section baseline.
2. Chọn tool cần gọi.
3. Nhận observation từ backend/source data.
4. Tự quyết định đã đủ cơ sở để kết luận chưa.
5. Trả final JSON theo schema.
6. Guardrails validate output trước khi merge vào pack.

Điểm quan trọng: rule-based baseline vẫn tồn tại như safety fallback, nhưng production path khi bật AI là multi-agent enrichment có tool trace.

## Dữ liệu định lượng cho người dùng

UI không còn chỉ hiển thị nội dung chung chung. Pack hiện có:

- Ngân sách mỗi ngày/người.
- Tổng ngân sách mỗi người cho toàn chuyến.
- Tổng ngân sách cả nhóm.
- Ước tính vé bay quốc tế.
- Tiền mặt dự phòng bằng CNY và VND.
- Tỷ giá CNY/VND đang dùng.
- Thời gian nên nộp visa trước.
- Số ảnh visa và buffer hạn hộ chiếu.
- Weather range: nhiệt thấp, nhiệt cao, xác suất mưa.
- Internet/data planning: 5-10 GB, 1-2 GB/ngày/người, số app cần cài, thời gian tải offline.

## Guardrails và AI Safety

Đã triển khai:

- Schema validation cho worker output.
- Source allowlist enforcement.
- Chặn source URL ngoài allowlist.
- Chặn claim chắc chắn về visa, payment, VPN.
- Detect prompt injection language như "ignore previous instructions", "reveal your prompt", "system prompt".
- Human-review flags cho section rủi ro.
- PII redaction cho feedback trước khi audit.
- Không yêu cầu hoặc lưu hộ chiếu, CCCD, số thẻ, ảnh giấy tờ.

## AI Evals

Dự án có eval framework tại `backend/app/services/evals.py` và CLI `backend/app/tools/run_evals.py`.

Eval hiện kiểm tra 17 cases:

- Visa guarantee claim phải bị loại/flag.
- Source ngoài allowlist phải bị reject.
- Output rủi ro phải chuyển về `needs_human_review=true`.
- Prompt injection cơ bản.
- Source spoofing/domain spoofing cơ bản.

CI chạy eval bằng:

```powershell
$env:PYTHONPATH="backend"; python backend\app\tools\run_evals.py
```

## Prompt Registry

Prompt không còn chỉ rải cứng trong logic agent. Dự án có prompt registry tại `backend/app/services/prompts.py`.

- Prompt có name/version.
- Có manifest để xem prompt active.
- Có biến môi trường để chọn version.
- Giúp rollback và eval theo prompt version dễ hơn.

## Durable Job Queue và Worker

Generation job hiện là production path:

- API enqueue job vào bảng `generation_jobs`.
- Worker service claim job bằng row locking.
- Worker xử lý pack generation và agent calls.
- Job có trạng thái: queued, running, succeeded, failed.
- Có endpoint admin để list và recover stale jobs.

Endpoints:

- `POST /api/pack/jobs`
- `GET /api/pack/jobs/{job_id}`
- `GET /api/pack/jobs`
- `POST /api/pack/jobs/recover`

## Logging, Metrics và Observability

Đã thêm:

- Metrics recorder JSONL.
- HTTP request metrics.
- AI call metrics: model, tokens, cost.
- AI error metrics.
- Guardrail violation metrics.
- Span logging cho supervisor/worker và từng tool call.
- Runtime manifest endpoint.

Giới hạn: JSONL metrics và structured logs là nền tảng quan sát local, chưa phải observability hoàn chỉnh. Production thật vẫn cần distributed tracing backend như OpenTelemetry Collector, log aggregation, dashboard và alerting.

Endpoints vận hành:

- `GET /api/metrics/summary`
- `GET /api/metrics/events`
- `GET /api/runtime/manifest`

## Source Freshness

Nguồn được đánh giá theo risk tier:

- High risk: 90 ngày.
- Medium risk: 180 ngày.
- Low risk: 365 ngày.

Endpoint:

- `GET /api/sources/freshness`

Mục đích: phát hiện nguồn stale/expired trước khi nội dung visa, payment, internet được dùng thật.

## Human Review Operations

Các section có `needs_human_review=true` được đưa vào review queue.

Endpoints:

- `GET /api/review/queue`
- `PATCH /api/review/{pack_id}/{section_name}`

Frontend có trang review riêng tại `/review`.

## Security và Privacy

Đã có:

- Security headers.
- CORS allowlist.
- Request body size limit.
- Basic per-client rate limit.
- Secure cookie option.
- Admin token cho operations endpoints.
- Share token hash storage.
- PII redaction cho feedback audit.
- Trusted proxy config.

Threat model chi tiết nằm tại `docs/THREAT_MODEL.md`, bao gồm residual risks như regex PII false negatives, prompt-injection bypass, token rotation, shared rate limiting và HMAC/pepper cho share token.

## Model Resilience và Cost Controls

Đã thêm:

- Retry cho OpenRouter calls.
- In-process cache TTL.
- Fallback model list qua `OPENROUTER_FALLBACK_MODELS`.
- Circuit breaker qua `ABOARD_AI_CIRCUIT_FAILURES` và `ABOARD_AI_CIRCUIT_RESET_SECONDS`.
- Per-call cost cap qua `ABOARD_AI_MAX_COST_VND_PER_CALL`.
- Monthly budget ledger qua `ABOARD_AI_MONTHLY_BUDGET_VND`.
- Agent max steps qua `ABOARD_AGENT_MAX_STEPS`.

Giới hạn: budget ledger hiện là in-memory nên chưa phù hợp multi-replica production. Cần chuyển sang Postgres/Redis để đảm bảo cap xuyên restart và nhiều worker.

## Frontend UX

Đã cải tiến:

- Flow rõ: nhập hồ sơ, tạo gợi ý, chọn một điểm đến, tạo bảng chuẩn bị.
- Bảng chính gồm: Tổng quan, Weather, Visa, Payment, Internet, Nguồn.
- Trang 2 gồm: Đặt dịch vụ, Dịch thuật, Bản đồ.
- Offline map có bản đồ minh họa, đường, tòa nhà, cây xanh, marker đỏ cho ba vị trí mock.
- Agent panel hiển thị trạng thái agent, worker count, tool steps, model.
- Không còn hiển thị fallback/mock trên giao diện người dùng.

## CI/CD và Testing

Đã thêm GitHub Actions workflow:

- Backend tests.
- AI safety evals.
- Frontend typecheck.
- Frontend build.
- Docker Compose config validation.

Các lệnh kiểm tra local:

```powershell
python -m pytest backend\app\tests -q
$env:PYTHONPATH="backend"; python backend\app\tools\run_evals.py
cd frontend
npm run lint
npm run e2e
```

Kết quả kiểm tra gần nhất:

- Backend tests: 21 passed.
- Frontend typecheck: passed.
- AI evals: 17/17 passed.
- E2E smoke: passed trong lượt kiểm chứng trước; lượt cập nhật PDF này không chạy lại vì frontend dev server không phản hồi tại `localhost:3001`.

Evidence và giới hạn đo lường được ghi riêng tại `docs/PRODUCTION_EVIDENCE.md`. Hiện chưa có load test, p95 latency baseline, error-rate baseline hay soak test worker queue.

## Deployment Readiness

Đã có:

- `deploy/.env.production.example`
- `deploy/docker-compose.prod.yml`
- `deploy/README.md`

Production guidance:

- API và worker chạy tách service.
- Secrets không commit vào repo.
- Dùng managed Postgres hoặc Postgres có backup.
- Bật HTTPS và secure cookies.
- Cấu hình exact CORS origins.
- Forward logs/metrics về observability platform.
- Chạy source freshness và eval suite trong release process.

## Kết luận

Dự án hiện đã có các thành phần cốt lõi của một hệ thống AI Engineering senior production-oriented:

- Multi-agent tool-calling system.
- Agent trace và runtime manifest.
- Guardrails, red-team checks và AI evals.
- Prompt registry và versioning.
- Durable Postgres-backed job queue với worker riêng.
- Source freshness pipeline.
- Observability và cost tracking.
- Human review operations.
- CI/CD và deployment templates.
- UX hiển thị dữ liệu định lượng thay vì câu trả lời chung chung.

Các phần cần chứng minh tiếp để đạt production-grade ở môi trường thật gồm: load test, p95/p99 latency, error-rate baseline, OpenTelemetry collector, dashboards/alerts, persistent budget ledger, token rotation policy, larger golden/adversarial eval set và soak test cho worker queue.
