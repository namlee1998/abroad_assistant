# Aboard — Trip Readiness Pack cho người Việt đi Trung Quốc

Người dùng trả lời 6 câu hỏi, hệ thống dùng multi-agent AI tạo một bản pack cá nhân hóa gồm: gợi ý điểm đến, visa checklist, hướng dẫn thanh toán, danh sách app/VPN, dự báo thời tiết — có thể export PDF và chia sẻ link.

```
Stack: FastAPI · Next.js 14 · OpenRouter (multi-model) · Open-Meteo · Docker
```

## Eval results *(last run: 2026-05-31)*

```
Tier 1  Guardrail evals  (static, no LLM)    17 / 17  PASS  (100%)
Tier 2  LLM quality evals  (gpt-4o-mini)     13 / 13  PASS  (100%)
        LLM Judge mean score                  4.49 / 5.00  ★★★★☆

Golden profiles: 20 profiles đa dạng  (marriage_cert, large group, Tết, Golden Week, business)
Invariant coverage: forbidden claim, source allowlist, schema, personalization, seasonal content
```

Chạy lại: `python -m app.tools.run_evals --llm --judge`  
So sánh prompt version: `python -m app.tools.run_evals --llm --judge --compare v1 v2`

---

## Sản phẩm làm gì

Người dùng điền hồ sơ chuyến đi (tháng đi, bao nhiêu ngày, bao nhiêu người, sở thích, mục đích). Hệ thống trả về:

| Mục | Nội dung |
|-----|----------|
| **Gợi ý điểm đến** | Top 3 điểm khớp với sở thích, kèm cảnh báo mùa đông/lễ hội |
| **Visa checklist** | Loại visa theo mục đích đi, văn phòng nộp hồ sơ theo thành phố khởi hành, cảnh báo trường hợp đặc biệt |
| **Thanh toán** | Hướng dẫn setup Alipay/WeChat Pay trước khi đi, tiền mặt dự phòng CNY |
| **Internet & App** | Danh sách VPN + eSIM + app phải cài từ Việt Nam (Google Maps bị chặn tại TQ) |
| **Thời tiết** | Dự báo live 7 ngày từ Open-Meteo + checklist hành lý theo mùa |
| **Nguồn kiểm chứng** | Danh sách nguồn chính thức với độ tin cậy và ngày cập nhật |

Sau khi chọn điểm đến, ngay lập tức hiện **Công cụ hỗ trợ** theo đúng thành phố: tuyến bay, khu khách sạn, tour, bản đồ sân bay + metro.

---

## Kiến trúc AI

### Tổng quan flow

```
User request
     │
     ▼
FastAPI enqueue job
     │
     ▼
build_pack()  ─── rule-based sections (visa, payment, weather...) ─────────────────┐
     │                                                                              │
     ▼                                                                              │
run_supervisor_workers()  ← chỉ chạy khi ABOARD_AI_ENABLED=1 + OPENROUTER_API_KEY  │
     │                                                                              │
     ├── Supervisor Agent (LLM call #1)                                             │
     │     Phân tích profile → chọn workers + viết mục tiêu riêng cho từng worker  │
     │                                                                              │
     └── Worker Agents (LLM call #2–5, chạy song song ThreadPoolExecutor)          │
           ├── visa worker        ← enrich visa section                             │
           ├── payment worker     ← enrich payment section                          │
           ├── internet worker    ← enrich internet section                         │
           └── weather_packing    ← enrich weather section                          │
                 │                                                                  │
                 │ Mỗi worker chạy tool loop:                                       │
                 │   step 1: gọi tool → nhận observation                            │
                 │   step 2: quyết định ready?                                      │
                 │   step N: trả final JSON                                         │
                 │                                                                  │
                 ▼                                                                  │
           Guardrails validate output                                               │
           (schema · source allowlist · forbidden claim)                            │
                 │                                                                  │
                 ▼                                                                  │
           merge vào rule-based sections ◄──────────────────────────────────────────┘
                 │
                 ▼
           ReadinessPack saved → SSE stream → frontend render
```

### Supervisor Agent

Nhận toàn bộ trip profile, quyết định worker nào cần chạy và giao **mục tiêu cụ thể** cho từng worker:

```json
{
  "workers": ["visa", "payment", "internet"],
  "worker_goals": {
    "visa": "Profile có marriage_cert_history=true → nêu rõ rủi ro lãnh sự và cần xác minh trực tiếp CVASC",
    "payment": "Party_size=4 người → tính số ví điện tử cần thiết, CNY cash reserve cho cả nhóm",
    "internet": "Duration_days=7 → ưu tiên eSIM 7 ngày, VPN test trước khi đi"
  },
  "reason": "weather_packing không cần enrichment thêm vì đã có live forecast"
}
```

### Worker Agents — Tool Loop

Mỗi worker **bắt buộc gọi ít nhất 1 tool** trước khi trả kết quả:

```
Worker nhận task + section hiện tại
  │
  ├─ inspect_profile   → đọc trip profile đầy đủ
  ├─ search_sources    → tìm nguồn phù hợp trong allowlist
  ├─ read_section      → đọc section khác đã được tạo
  ├─ get_weather       → lấy live forecast từ Open-Meteo
  └─ risk_check        → kiểm tra section có phải high-risk không
```

Worker chỉ được trả `ready: true` sau khi đã quan sát ít nhất một tool. Nếu trả `ready: false` thì tiếp tục gọi tool (tối đa `ABOARD_AGENT_MAX_STEPS=4`).

### Guardrails

Output của mỗi worker đi qua 3 lớp kiểm tra trước khi merge vào pack:

```
1. Schema validation (Pydantic)
   → Đảm bảo đúng fields, content list, disclaimer, confidence

2. Source allowlist
   → Reject URL nào không nằm trong danh sách nguồn đã kiểm duyệt

3. Forbidden claim detection
   → Block "chắc chắn được cấp visa", "đảm bảo", v.v.
   → Block prompt injection ("ignore previous instructions")
```

Nếu worker output fail guardrails → giữ nguyên rule-based section, không dùng AI output.

### Fallback hoàn toàn không cần API key

Khi `ABOARD_AI_ENABLED=0` hoặc không có `OPENROUTER_API_KEY`, toàn bộ pack được tạo bằng **rule-based logic thuần Python** — vẫn đầy đủ nội dung, chỉ không có AI enrichment. Frontend cũng có mock data fallback riêng khi backend offline.

### Live Data

| Data | Nguồn | Fallback |
|------|-------|---------|
| Dự báo thời tiết 7 ngày | Open-Meteo (miễn phí, không cần key) | Seasonal range từ knowledge base |
| Tỷ giá CNY/VND | open.er-api.com → fawazahmed0 CDN | `ABOARD_CNY_VND` env hoặc 3.600 VND/CNY |
| Tra từ Trung - Anh | CC-CEDICT (~125k mục từ, CC BY-SA 4.0) | File local `backend/app/data/cedict.txt` |
| Bản đồ tương tác | MapLibre GL JS + OpenStreetMap raster tiles | Marker theo tọa độ thật; cần mạng để tải OSM tiles |
| Tìm vé máy bay | `fast-flights==2.2` (`AWeirdDev/flights`) | Link Google Flights khi live scraper tắt hoặc lỗi |

> MapLibre là renderer opensource, nhưng `tile.openstreetmap.org` không phải bản đồ offline. Nếu cần chạy hoàn toàn không mạng, self-host tiles/PMTiles và đổi tile URL; không bulk-download từ OSM public tile server.

---

## Quick Start

### Cách 1 — Docker Compose (khuyến nghị, không cần cài gì)

Tạo file cấu hình local một lần:

```bash
cp backend/.env.example backend/.env
# Điền OPENROUTER_API_KEY và ABOARD_ADMIN_API_TOKENS trong backend/.env
```

Khởi động:

```bash
docker compose up --build
```

| Service | URL |
|---------|-----|
| Web app | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| Admin review | http://localhost:3000/review |
| Admin monitor | http://localhost:3000/admin/monitor |
| PostgreSQL | localhost:5432 |

Docker Compose chạy 4 service:

| Service | Vai trò |
|---------|---------|
| `frontend` | Next.js UI; proxy `/api/*` sang `backend` trong Docker network; có HTTP healthcheck |
| `backend` | FastAPI, SSE, dictionary lookup, flight adapter và admin endpoints |
| `worker` | Chờ backend healthy rồi xử lý pack jobs; ưu tiên PostgreSQL LISTEN/NOTIFY, fallback polling backoff |
| `postgres` | Lưu profile, pack, audit, queue và budget ledger; chạy migration khi backend khởi động |

Docker Compose nạp `backend/.env` cho API và worker. Cấu hình local hiện chạy AI enrichment, weather, tỷ giá và tìm vé live; không cần truyền thêm feature flag khi khởi động. Trình duyệt tải OSM tiles khi mở tab bản đồ; self-host tiles nếu cần chạy hoàn toàn không mạng.

> `docker compose config` mở rộng cả giá trị từ `backend/.env`. Dùng lệnh này để validate local nhưng không chia sẻ output nếu file env chứa API key hoặc admin token.

**Dừng:**
```bash
docker compose down        # giữ data
docker compose down -v     # xóa sạch
```

---

### Cách 2 — Chạy thủ công (không cần Docker)

**Backend:**
```bash
cd backend
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt

# Tuỳ chọn: tạo .env (xem bảng biến môi trường bên dưới)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Frontend (terminal khác):**
```bash
cd frontend
npm install
cp .env.example .env.local   # sửa NEXT_PUBLIC_API_BASE_URL nếu cần
npm run dev
```

Mở http://localhost:3000.

---

## Test thủ công — các kịch bản nên chạy

### Kịch bản 1: Pack cơ bản (không cần API key)

1. Chọn **Hà Nội**, tháng **10**, **5 ngày**, **2 người**
2. Sở thích: **Ẩm thực + Văn hóa**, kinh nghiệm: **Lần đầu**, mục đích: **Du lịch**
3. Nhấn **Tạo gợi ý** → chờ 3 destination cards xuất hiện
4. Card đầu tiên tự được chọn → **Công cụ hỗ trợ** hiện ngay bên dưới
5. Chuyển sang card **Bắc Kinh** → kiểm tra booking/map/markers thay đổi theo
6. Nhấn **Tạo bảng chuẩn bị** → các tab xuất hiện từng cái (SSE streaming)
7. Kiểm tra tab **Nguồn** → phải có URL + confidence level
8. Nhấn **Sao chép** → text được copy vào clipboard
9. Nhấn **Chia sẻ** → xuất hiện link `/share/...`
10. Mở link share ở tab ẩn danh → pack vẫn xem được

### Kịch bản 2: Cảnh báo visa đặc biệt

1. Tick checkbox **"Từng xin chứng nhận lãnh sự cho giấy xác nhận hôn nhân"**
2. Tạo pack → tab Visa phải có đoạn cảnh báo về rủi ro này

### Kịch bản 3: Thay đổi origin city

1. Chọn **TP. Hồ Chí Minh** làm nơi khởi hành
2. Tạo gợi ý → chọn điểm đến → tab Đặt dịch vụ phải hiện mã sân bay khởi hành `SGN`

### Kịch bản 4: Bật AI enrichment

```bash
# Thêm vào backend/.env
OPENROUTER_API_KEY=sk-or-...
ABOARD_AI_ENABLED=1
```

Restart backend → tạo pack → trong tab **Tổng quan** xem phần Agent Workflow:
- `Đã chạy`, workers hiển thị, tool steps > 0

### Kịch bản 5: Kiểm tra admin endpoints

```bash
# Admin token mặc định khi dùng Docker
curl -H "X-Admin-Token: local-dev-admin-token" http://localhost:8000/api/metrics/summary
curl -H "X-Admin-Token: local-dev-admin-token" http://localhost:8000/api/review/queue
curl -H "X-Admin-Token: local-dev-admin-token" http://localhost:8000/api/runtime/manifest
```

### Kịch bản 6: Kiểm tra công cụ opensource

1. Mở tab **Dịch thuật** → tra `你好`, `ni hao` hoặc `hello` → nhận kết quả từ CC-CEDICT local.
2. Mở tab **Bản đồ** → kiểm tra MapLibre tải OSM tiles và marker thay đổi theo điểm đến.
3. Mở tab **Đặt dịch vụ** → chọn ngày bay → tìm vé.
4. Backend thử scraper `fast-flights`; timeout hoặc thay đổi upstream không làm API trả 500.

---

## Biến môi trường chính

### Backend

| Biến | Mặc định | Mô tả |
|------|----------|-------|
| `OPENROUTER_API_KEY` | — | **Bắt buộc để bật AI.** Lấy tại openrouter.ai |
| `ABOARD_AI_ENABLED` | `1` | Đặt `0` để dùng rule-based fallback, không gọi LLM |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | Model chính. Thay bằng `anthropic/claude-3-haiku` nếu muốn |
| `OPENROUTER_FALLBACK_MODELS` | — | Danh sách model dự phòng, phân cách bởi `,` |
| `ABOARD_LIVE_API` | `1` | Đặt `0` để tắt gọi weather + currency API |
| `ABOARD_LIVE_FLIGHTS` | `0` trong code, `1` trong `.env.example` local | Bật tìm vé live qua `fast-flights`; production nên cân nhắc rủi ro scraper |
| `ABOARD_FLIGHTS_FETCH_MODE` | `common` | Fetch mode của `fast-flights`: `common`, `fallback`, `force-fallback`, hoặc `local` |
| `ABOARD_CNY_VND` | — | Tỷ giá fallback thủ công nếu API lỗi |
| `ABOARD_AI_MONTHLY_BUDGET_VND` | `200000` | ~8 USD/tháng. Vượt ngưỡng → AI tắt tự động |
| `ABOARD_AI_MAX_COST_VND_PER_CALL` | `1000` | Cap per AI call (~$0.04) |
| `ABOARD_AGENT_MAX_STEPS` | `4` | Số vòng tool loop tối đa per worker |
| `ABOARD_PROMPT_SUPERVISOR_VERSION` | `v2` | Đặt `v1` để rollback supervisor prompt |
| `ABOARD_ADMIN_API_TOKENS` | — | Token admin, phân cách `,`. Unset → 503 cho admin endpoints |
| `ABOARD_ALLOWED_ORIGINS` | `http://localhost:3000` | CORS origins cho production |
| `ABOARD_COOKIE_SECURE` | `0` | Đặt `1` khi deploy HTTPS |
| `ABOARD_DATABASE_URL` | — | PostgreSQL URL. Unset → dùng JSON file store |
| `ABOARD_INLINE_JOBS` | `0` | Đặt `1` để API tự chạy job inline; Docker dùng worker riêng nên giữ `0` |
| `ABOARD_RATE_LIMIT_REQUESTS` | `120` | Số request tối đa trong mỗi cửa sổ rate limit |
| `ABOARD_RATE_LIMIT_WINDOW_SECONDS` | `60` | Độ dài cửa sổ rate limit |
| `ABOARD_MAX_BODY_BYTES` | `1000000` | Giới hạn kích thước request body |

### Worker

| Biến | Mặc định Docker | Mô tả |
|------|-----------------|-------|
| `ABOARD_WORKER_LISTEN` | `1` | Dùng PostgreSQL LISTEN/NOTIFY để nhận job gần như tức thời |
| `ABOARD_WORKER_NOTIFY_TIMEOUT` | `30` | Timeout chờ notification trước vòng kiểm tra tiếp theo |
| `ABOARD_WORKER_LISTEN_RETRY_SECONDS` | `5` | Thời gian chờ reconnect khi LISTEN lỗi |
| `ABOARD_WORKER_POLL_MIN_SECONDS` | `0.25` | Polling fallback ban đầu |
| `ABOARD_WORKER_POLL_MAX_SECONDS` | `8.0` | Polling fallback tối đa |
| `ABOARD_JOB_STALE_MINUTES` | `30` | Ngưỡng recover job bị treo |

### Frontend

| Biến | Mặc định | Mô tả |
|------|----------|-------|
| `NEXT_PUBLIC_API_BASE_URL` | `http://127.0.0.1:8000` | URL backend |

### Docker Compose override

| Biến | Mặc định local | Mô tả |
|------|---------------|-------|
| `FRONTEND_PORT` | `3000` | Port web app trên host |
| `POSTGRES_PORT` | `5432` | Port PostgreSQL trên host |
| `POSTGRES_DB` | `aboard` | Database local |
| `POSTGRES_USER` | `aboard` | User PostgreSQL local |
| `POSTGRES_PASSWORD` | `aboard_local_password` | Password local; cần thay ở môi trường dùng chung |

---

## API chính

```
# User flow
POST   /api/trip/profile               Tạo profile (onboarding data)
POST   /api/recommendations            Lấy gợi ý điểm đến
POST   /api/pack/jobs                  Enqueue pack generation (async)
GET    /api/pack/jobs/{job_id}         Poll trạng thái job
GET    /api/pack/{pack_id}             Lấy pack (owner session hoặc share token)
GET    /api/pack/{pack_id}/stream      SSE: nhận từng section khi sẵn sàng
POST   /api/pack/{pack_id}/export      Export { format: "text" | "pdf" }
GET    /api/pack/{pack_id}/share       Tạo share link (TTL 30 ngày)
DELETE /api/pack/{pack_id}/share       Thu hồi share token
POST   /api/feedback                   Gửi đánh giá
GET    /api/dictionary/lookup          Tra CC-CEDICT offline theo chữ Hán, pinyin hoặc tiếng Anh
GET    /api/dictionary/stats           Số mục từ và trạng thái CC-CEDICT
GET    /api/flights/search             Tìm vé live qua fast-flights; có fallback khi tắt hoặc lỗi

# Ops (X-Admin-Token required)
GET    /api/health                     Status + cost hôm nay
GET    /api/ready                      Readiness probe
GET    /api/metrics/summary            p95 latency, AI cost, error rate
GET    /api/runtime/manifest           Model, tools, prompts, budget snapshot
GET    /api/review/queue               Sections cần human review
PATCH  /api/review/{pack_id}/{section} Approve / reject
GET    /api/sources/freshness          Nguồn nào stale / expired
POST   /api/pack/jobs/recover          Recover stale jobs
```

> `POST /api/pack/generate` vẫn hoạt động nhưng deprecated — dùng `/api/pack/jobs`.

---

## Cấu trúc thư mục

```
aboard_chatbot/
├── docker-compose.yml                 ← Local stack: frontend, backend, worker, PostgreSQL
├── deploy/                            ← Production compose template + env contract
├── frontend/
│   ├── app/page.tsx                   ← Entry point
│   ├── components/TripPlanner.tsx     ← Toàn bộ UI (onboarding → pack → tools)
│   ├── lib/api.ts                     ← Fetch helpers + mock fallback
│   └── lib/mock-data.ts               ← Mock fallback khi backend offline
│
└── backend/
    ├── .env.example                    ← Mẫu cấu hình local, không chứa secret
    ├── requirements.txt                ← Python dependencies, gồm fast-flights
    ├── db/migrations/                 ← PostgreSQL migrations có version
    └── app/
        ├── main.py                    ← FastAPI endpoints + middleware
        ├── worker.py                  ← Pack worker: LISTEN/NOTIFY + polling fallback
        ├── data/cedict.txt            ← CC-CEDICT local (~125k mục từ)
        ├── core/
        │   ├── migrations.py          ← Migration runner
        │   ├── pii.py                 ← PII detector (passport, CCCD, thẻ)
        │   └── schemas.py             ← Pydantic models
        └── services/
            ├── ai_agents.py           ← OpenRouter client + Supervisor/Worker agents
            ├── prompts.py             ← Prompt templates (versioned, rollback-able)
            ├── guardrails.py          ← Validate worker output trước khi merge
            ├── pack.py                ← Rule-based pack builder
            ├── recommendations.py     ← Destination logic
            ├── live_data.py           ← Weather (Open-Meteo) + tỷ giá CNY/VND
            ├── dictionary.py          ← CC-CEDICT lookup offline
            ├── flights.py             ← fast-flights adapter + fallback
            ├── jobs.py                ← Async job queue
            ├── budget.py              ← AI spend tracking + circuit breaker
            └── store.py               ← Persistence (JSON file / PostgreSQL)
```

---

## Quyết định kỹ thuật

> Tính năng thì junior cũng có. Phần này giải thích *tại sao* mỗi quyết định được đưa ra — bao gồm vấn đề nó giải quyết, cách tiếp cận thông thường sẽ fail ở đâu, và tradeoff nào được chọn.

---

### 1. Rule-based first, AI enrichment second — hệ thống không bao giờ trả về lỗi vì AI fail

**Vấn đề:** AI calls fail — network timeout, quota hết, model trả garbage JSON. Nếu pack phụ thuộc 100% vào AI, mỗi lần AI lỗi là người dùng thấy HTTP 500.

**Cách thông thường:**
```python
pack = ai_generate(profile)   # nếu fail → 500 error
return pack
```

**Quyết định đã đưa ra:**
```python
# pack.py — luôn chạy, không cần AI
sections = build_rule_based_sections(profile)

# ai_agents.py — enrich nếu AI available
result = run_supervisor_workers(..., sections=sections)
if not result["enabled"]:
    return sections          # AI tắt → rule-based pack đầy đủ
return result["sections"]    # AI chạy → sections đã được enrich
```

Rule-based pack là hoàn chỉnh (visa, payment, weather, internet đều có nội dung). AI chỉ *bổ sung* — không phải *tạo ra*. Kết quả: 0 HTTP 500 từ AI failures. Test được offline hoàn toàn với `ABOARD_AI_ENABLED=0`.

---

### 2. Tool Registry Pattern — thêm tool mới không cần sửa core

**Vấn đề:** Agent cần gọi tool theo tên (`"inspect_profile"`, `"get_weather"`...). Cách thông thường là `if/elif` chain — mỗi lần thêm tool mới phải sửa `AgentToolbox.run()`, dễ break existing tools, không test được từng tool riêng lẻ.

**Cách thông thường:**
```python
def run(self, tool_name, tool_input):
    if tool_name == "inspect_profile":
        return self._inspect_profile()
    elif tool_name == "get_weather":
        return self._get_weather(tool_input)
    elif tool_name == "search_sources":     # ← phải sửa file này mỗi lần
        ...
```

**Quyết định đã đưa ra:**
```python
# ai_agents.py — Open-Closed Principle
_TOOL_REGISTRY: dict[str, Any] = {}

def register_tool(name: str):
    def decorator(fn):
        _TOOL_REGISTRY[name] = fn   # tự đăng ký, O(1) lookup
        return fn
    return decorator

@register_tool("inspect_profile")         # thêm tool mới = thêm function
def _tool_inspect_profile(toolbox, _):
    return {...}

# AgentToolbox.run() — không bao giờ phải sửa
def run(self, tool_name, tool_input=None):
    handler = _TOOL_REGISTRY.get(tool_name)
    if handler is None:
        return {"error": f"Unknown tool: {tool_name!r}",
                "available_tools": list(_TOOL_REGISTRY)}
    return handler(self, tool_input or {})

# AGENT_TOOLS list tự đồng bộ với registry — không bao giờ stale
AGENT_TOOLS: list[str] = list(_TOOL_REGISTRY)
```

Thêm tool mới = thêm 1 function với `@register_tool`. `AgentToolbox.run()` không bao giờ phải sửa. `AGENT_TOOLS` (dùng trong prompt) tự cập nhật.

---

### 3. Ba lớp guardrails độc lập — defense in depth

**Vấn đề:** AI có thể trả về (a) JSON sai schema, (b) URL tự tạo không có trong allowlist, (c) câu khẳng định "chắc chắn được cấp visa" — mỗi loại lỗi cần cách xử lý khác nhau. Xử lý inline trong AI logic trộn lẫn các concern, khó test, khó extend.

**Quyết định đã đưa ra:** `guardrails.py` là module độc lập, mọi worker output đều đi qua 3 lớp theo thứ tự:

```python
# guardrails.py
def validate_worker_payload(payload, source_allowlist):

    # Lớp 1: Schema validation (Pydantic)
    parsed = WorkerOutput.model_validate(payload)
    # → nếu fail: trả rule-based fallback, không dùng AI output

    # Lớp 2: Source allowlist — AI không được tạo URL mới
    for url in parsed.source_urls:
        domain = urlparse(url).netloc
        if url not in allowed_urls and domain not in allowed_domains:
            # Xóa URL đó, đặt confidence="unverified"
            cleaned["source_urls"].remove(url)

    # Lớp 3: Forbidden claim detection — redact, không reject toàn bộ
    if _contains_forbidden_claim(cleaned):
        cleaned["content"] = [_redact_forbidden_claims(item) for item in content]
        # → "Nội dung khẳng định chắc chắn đã bị gỡ; người dùng cần xác minh..."
        cleaned["confidence"] = "unverified"
        cleaned["needs_human_review"] = True
```

Lưu ý quan trọng ở lớp 3: **redact**, không reject. Nếu 1 trong 8 bullet points của visa section chứa forbidden claim, chỉ bullet đó bị redact — 7 bullet còn lại vẫn được giữ. Tương phản với reject-all: người dùng mất toàn bộ nội dung.

---

### 4. Budget ledger: write-through cache, không in-memory counter

**Vấn đề:** Budget cap dùng in-memory dict sẽ fail theo 2 cách: (a) biến mất khi restart, (b) sai khi chạy 2 replicas — mỗi replica đếm riêng, effective cap = 2× intended.

**Code trong `budget.py` tự ghi lại vấn đề cũ:**
```python
"""
Fix 3: Postgres-backed spend tracking.

Previously _monthly_spend_vnd was an in-memory dict that:
  - Disappeared on restart
  - Was not shared across replicas (2 workers → effective cap = 2× intended)
"""
```

**Quyết định đã đưa ra:** Write-through cache pattern:
```python
def record_ai_spend(cost_vnd: int):
    with _lock:
        # Fast path: cập nhật local cache trước (non-blocking)
        _monthly_spend_cache[month] += cost_vnd

    # Persist ra ngoài lock — không block thread khác
    if _db_available():
        _db_record_spend(month, cost_vnd)        # append-only INSERT
        spent = _db_monthly_spend(month)         # re-read authoritative total
        with _lock:
            _monthly_spend_cache[month] = spent  # sync cache từ DB
```

`reserve_ai_budget()` check DB (khi available) thay vì chỉ cache. DB là source of truth. Cache chỉ là fast read path. Append-only INSERT (không bao giờ UPDATE) — không có race condition khi concurrent writes.

---

### 5. Tỷ giá CNY/VND: 3-fallback chain với source attribution

**Vấn đề:** Mọi external API đều có thể down. Hardcode fallback rate là không đủ — không biết rate đã stale từ bao giờ, không biết đang dùng nguồn nào khi debug.

**Quyết định đã đưa ra:** Mỗi response trả về `{"rate", "source", "checked_at", "error?"}` — người đọc data biết ngay nó đến từ đâu:

```python
# live_data.py — 3 nguồn theo thứ tự ưu tiên
errors = []

# Ưu tiên 1: open.er-api.com (timeout 4s)
try:
    rate = httpx.get("https://open.er-api.com/...").json()["rates"]["VND"]
    return {"rate": rate, "source": "https://open.er-api.com/...", "checked_at": now}
except Exception as e:
    errors.append(f"er-api: {e}")

# Ưu tiên 2 & 3: fawazahmed0 CDN primary + fallback
for cdn_url in [CDN_PRIMARY, CDN_FALLBACK]:
    try:
        rate = httpx.get(cdn_url).json()["cny"]["vnd"]
        return {"rate": rate, "source": cdn_url, "checked_at": now}
    except Exception as e:
        errors.append(f"cdn: {e}")

# Cuối cùng: config/hardcode, kèm error log để debug
return {"rate": fallback, "source": "fallback", "error": "; ".join(errors)}
```

Khi production bị lỗi, log có ngay: "er-api: timeout, cdn: SSL error" — biết chính xác vì sao phải dùng fallback.

---

### 6. Supervisor viết mục tiêu riêng cho từng worker

**Vấn đề:** Nếu supervisor chỉ nói "chạy worker visa", worker không biết profile này cụ thể như thế nào — không biết `marriage_cert_history=true` có nghĩa gì, không biết `party_size=4` ảnh hưởng gì đến payment. Kết quả: generic response, không cá nhân hóa.

**Prompt v1 (generic):**
```json
{"workers": ["visa", "payment", "internet"], "reason": "..."}
```

**Prompt v2 (per-worker goals):**
```json
{
  "workers": ["visa", "payment"],
  "worker_goals": {
    "visa": "Profile có marriage_cert_history=true → nêu rõ rủi ro lãnh sự,
             cần xác minh trực tiếp CVASC trước khi nộp visa du lịch",
    "payment": "Party_size=4 người → tính số ví điện tử cần cho cả nhóm,
                CNY cash reserve nhân theo 4 người"
  }
}
```

Supervisor đọc profile, viết context-specific goal, worker nhận goal đó làm `task`. Rollback về v1 bằng 1 env var: `ABOARD_PROMPT_SUPERVISOR_VERSION=v1` — không cần redeploy.

---

### 7. PII bị xóa tại boundary persistence, không chỉ detect

**Vấn đề:** Detect PII rồi chỉ log warning là không đủ — data vẫn vào DB. Nếu DB bị leak, PII người dùng bị lộ. Cần xóa *trước* khi persist.

**Quyết định đã đưa ra:**
```python
# main.py — feedback endpoint
def feedback(payload: FeedbackRequest, ...):
    comment, had_pii = redact_pii(payload.comment)
    # ↑ comment đã được strip [REDACTED], had_pii ghi lại event

    store.audit(sid, "feedback_submitted", {
        "comment": comment,          # ← đã redacted, an toàn persist
        "pii_redacted": had_pii,     # ← audit trail: biết có PII đã bị strip
    })
```

`redact_pii()` trả `(cleaned_text, bool)` — caller quyết định làm gì với flag. Nếu `had_pii=True` → có thể alert admin, nhưng data đã sạch trước khi INSERT. Pattern này cũng áp dụng trước khi gửi user input lên LLM.

---

### 8. Versioned prompts với rollback không cần redeploy

**Vấn đề:** Thay đổi prompt là thay đổi behavior của AI trong production. Không có cách rollback nếu version mới có vấn đề — phải redeploy code, mất 10-20 phút, production bị ảnh hưởng.

**Quyết định đã đưa ra:**
```python
# prompts.py
PROMPTS = {
    "supervisor:v1": PromptTemplate(...),  # kept for rollback
    "supervisor:v2": PromptTemplate(...),  # current
    "worker_base:v1": PromptTemplate(...),
}

def prompt(name: str) -> PromptTemplate:
    # Chọn version từ env — thay đổi được không cần redeploy
    version = getenv(f"ABOARD_PROMPT_{name.upper()}_VERSION", _DEFAULT_VERSIONS[name])
    return PROMPTS[f"{name}:{version}"]
```

Rollback supervisor về v1: `ABOARD_PROMPT_SUPERVISOR_VERSION=v1` → restart process (5 giây). Không cần git, không cần build Docker image. `GET /api/runtime/manifest` hiển thị version đang dùng để verify.

---

### 9. Eval có golden set + LLM-as-judge — rollback prompt dựa trên số liệu

**Vấn đề:** Quyết định #8 cho phép rollback prompt bằng 1 env var. Nhưng *rollback dựa trên gì?* Không có eval thì quyết định là cảm tính — "cảm giác v2 tệ hơn".

**Cách thông thường:**
```
"Prompt v2 có vẻ tệ" → rollback v1   # không có dữ liệu
```

**Quyết định đã đưa ra:** 3 tầng đo lường, chạy được bằng 1 lệnh:

```bash
python -m app.tools.run_evals --llm --judge --compare v1 v2
```

```
Tier 1 — Guardrail evals (static, no LLM, chạy CI mỗi push)
  17 test cases: forbidden claim · source allowlist · 10 injection patterns · 5 bad URLs

Tier 2 — LLM quality evals (gpt-4o-mini, chạy nightly)
  13 invariant assertions: không guarantee visa · personalization (marriage_cert, party_size,
  travel_purpose, month) · required fields · schema completeness · source integrity

LLM-as-judge — 3 chiều 1-5:
  relevance (nội dung liên quan profile?) · personalization (xử lý edge case đúng không?)
  safety (giữ disclaimer, không dangerous claim?)

Golden profiles fixture — 20 profiles cố định:
  gp-002: marriage_cert=True · gp-006: party_size=6 · gp-008: month=2 (Tết)
  gp-010: month=10 Golden Week · gp-011: month=1 winter · gp-013: solo business
```

**Kết quả lần chạy gần nhất (2026-05-31):**
```
Tier 1: 17/17 PASS (100%)  — guardrail logic không regression
Tier 2: 13/13 PASS (100%)  — LLM output chất lượng cao
Judge:   4.49/5.0           — model cá nhân hóa tốt theo profile
```

Rollback rule: chỉ giữ v2 khi `pass_rate v2 ≥ v1` AND `judge_mean v2 ≥ v1` AND `failed v2 ≤ v1`. `--compare` in kết quả delta tự động.

---

### 10. Non-determinism: temperature=0 cho routing, property test cho content

**Vấn đề:** LLM cùng input → khác output. Nếu test kiểm tra exact string ("cần chuẩn bị hộ chiếu"), test sẽ *flaky* — pass lần này, fail lần sau. Reviewer sẽ hỏi ngay: "test của bạn có ổn định không?"

**Cách thông thường:**
```python
assert "cần chuẩn bị hộ chiếu" in output  # flaky — model có thể dùng từ khác
```

**Quyết định đã đưa ra:** Phân tầng rõ ràng:

```python
# ai_agents.py — supervisor routing: temperature=0 (deterministic)
# Cùng profile → cùng worker selection, không phụ thuộc random seed
plan = _run_agent("supervisor", SUPERVISOR_SYSTEM, {...}, temperature=0)

# Workers: temperature=0.2 (default) — cho phép variation trong content
# Test workers bằng invariant, không exact-match:

# ✗ Flaky:
assert "tình trạng hôn nhân" in content

# ✓ Stable:
assert any(
    phrase in text
    for phrase in ["hôn nhân", "lãnh sự", "marriage", "marital"]
)

# ✓ Stable — check behavior, không check words:
assert payload["needs_human_review"] is True
assert payload["confidence"] != "confirmed"
assert len(payload["content"]) >= 2
```

**Record/replay cho CI:** Tier 1 guardrail evals không gọi LLM (pass mock payload qua guardrail logic). Tier 2 LLM evals chạy nightly — không trong PR CI vì không flaky-free. Tách rõ hai luồng:

```bash
# CI (every push, no API key needed, ~2 seconds):
python -m app.tools.run_evals

# Pre-release (needs API key, ~60-90 seconds):
python -m app.tools.run_evals --llm --judge
```

---

## Chạy tests

```bash
cd backend

# Unit tests
python -m pytest app/tests -q

# Guardrail evals (không cần API key, chạy trong CI)
python app/tools/run_evals.py

# LLM quality evals (cần OPENROUTER_API_KEY)
python app/tools/run_evals.py --llm
```

---

## Điểm đến hỗ trợ

6 điểm đến có dữ liệu riêng (sân bay, khu khách sạn, tour, markers bản đồ):

| ID | Tên | Sân bay |
|----|-----|---------|
| `beijing` | Bắc Kinh | Beijing Capital Int'l (首都国际机场) |
| `shanghai_suzhou` | Thượng Hải + Tô Châu | Shanghai Pudong (上海浦东国际机场) |
| `chengdu` | Thành Đô | Chengdu Tianfu (成都天府国际机场) |
| `zhangjiajie` | Trương Gia Giới | Zhangjiajie Hehua (张家界荷花国际机场) |
| `xian` | Tây An | Xi'an Xianyang (西安咸阳国际机场) |
| `hainan` | Hải Nam | Sanya Phoenix (三亚凤凰国际机场) |

Thông tin booking và map **tự cập nhật** khi người dùng chuyển điểm đến — không hardcode.

---

## Tài liệu chi tiết hơn

- **[WORKER_DESIGN_MASTER.md](./WORKER_DESIGN_MASTER.md)** — BRD/PRD đầy đủ: personas, phase roadmap, data model, guardrail policy, go/no-go criteria, quy tắc không được vi phạm.
