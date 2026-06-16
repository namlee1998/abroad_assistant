# Chatbot du lịch Trung Quốc — bản thiết kế chính thức cho worker

> **Đây là tài liệu duy nhất worker cần đọc trước khi code bất cứ thứ gì.**
> Tổng hợp từ: BRD v2.0 + PRD v2.0 + kiến trúc mermaid đã review + quyết định kỹ thuật cuối cùng.
> Phiên bản: 1.0 — Tháng 6/2026

---

## Mục lục

1. [Sản phẩm là gì — định nghĩa dứt khoát](#1-sản-phẩm-là-gì)
2. [Đối tượng người dùng](#2-đối-tượng-người-dùng)
3. [Phạm vi build — chốt cứng](#3-phạm-vi-build)
4. [Luồng người dùng MVP](#4-luồng-người-dùng-mvp)
5. [Kiến trúc hệ thống](#5-kiến-trúc-hệ-thống)
6. [Data model](#6-data-model)
7. [API contracts](#7-api-contracts)
8. [Tính năng chi tiết theo phase](#8-tính-năng-chi-tiết-theo-phase)
9. [Guardrail & content policy](#9-guardrail--content-policy)
10. [Analytics events](#10-analytics-events)
11. [Non-functional requirements](#11-non-functional-requirements)
12. [Milestone & go/no-go](#12-milestone--gonogo)
13. [Quy tắc không được vi phạm](#13-quy-tắc-không-được-vi-phạm)

---

## 1. Sản phẩm là gì

**Không phải** "chatbot du lịch Trung Quốc nói chung".

**Là:** một **Trip Readiness Pack generator** — người dùng trả lời 5–6 câu hỏi onboarding, nhận lại 1 bản pack cá nhân hóa gồm:

- Gợi ý điểm đến + mùa đi tối ưu
- Cảnh báo sự kiện/lễ hội ảnh hưởng chuyến đi
- Dự báo thời tiết + checklist trang phục/hành lý
- Visa checklist theo hồ sơ cụ thể
- Hướng dẫn setup Alipay/WeChat Pay
- Danh sách app/VPN/SIM cần chuẩn bị
- Export PDF / share link

**North Star Metric:** Tỷ lệ user tạo được Trip Readiness Pack và quay lại chỉnh sửa trong 7 ngày.

**Job to be done:** _"Tôi muốn biết mình nên đi đâu, cần chuẩn bị gì, và có bỏ sót rủi ro nào không."_

---

## 2. Đối tượng người dùng

| Persona | Mô tả | Nhu cầu chính | Nỗi sợ lớn nhất |
|---------|-------|---------------|------------------|
| A — First-time solo | 22–35 tuổi, lần đầu đi TQ | Checklist đầy đủ, tránh sai sót | Không thanh toán được, visa bị từ chối |
| B — Repeat traveler | 28–45 tuổi, đã đi 1–2 lần | Khám phá điểm mới, tối ưu lịch | Lãng phí thời gian, lịch không thực tế |
| C — Nhóm bạn/cặp đôi | Cần chia sẻ kế hoạch | Share link, export, checklist nhóm | Mỗi người nắm 1 phần thông tin |
| D — Lữ hành nhỏ (Horizon 2) | Horizon 2, không build ngay | Dashboard/API | Thông tin lỗi thời |

**Ưu tiên MVP:** Persona A trước, rồi B, C. Persona D chỉ sau khi consumer product ổn định.

---

## 3. Phạm vi build

### 3.1. MVP — 8 tuần (Phase 0 + Phase 1 lõi)

| Tính năng | Must/Should | Tuần |
|-----------|-------------|------|
| Onboarding 5–6 câu hỏi | Must | 2–3 |
| Gợi ý điểm đến 3–5 nơi | Must | 2–3 |
| Cảnh báo mùa/lễ hội có nguồn | Must | 2–3 |
| Thời tiết theo tháng/vùng | Must | 3 |
| Checklist trang phục/hành lý | Must | 3 |
| Visa checklist + disclaimer + source | Must | 4–5 |
| Alipay/WeChat Pay setup guide | Must | 4–5 |
| Internet/VPN/SIM/app checklist | Must | 5–6 |
| Export PDF + share link (30 ngày) | Must | 7 |
| Feedback loop (rate answer) | Must | 7 |
| Analytics funnel tracking | Must | toàn bộ |

### 3.2. V1 — sau khi MVP đạt retention gate (D7 >= 20%)

- Lịch trình 3–7 ngày tối ưu tuyến đường (Phase 2)
- Deep link khách sạn nhận người nước ngoài
- Hướng dẫn đặt vé tàu 12306

### 3.3. V2 — sau khi có NPS thực >= 55

- Dịch ảnh menu/biển hiệu (Phase 3, multimodal)
- On-trip assistant, emergency near me
- Payment troubleshooting thực địa

### 3.4. Horizon 2 — sau khi có 3 design partners

- B2B dashboard, white-label, API

### 3.5. Không bao giờ làm trong bất kỳ giai đoạn nào

- Lưu số hộ chiếu, số thẻ ngân hàng, ảnh giấy tờ
- Tự đặt phòng/vé thay người dùng
- Khẳng định chắc chắn user sẽ được cấp visa
- Google Maps on-trip tại TQ (bị chặn, chưa có fallback đã test)

---

## 4. Luồng người dùng MVP

```
1. User mở web app trên điện thoại
   └─ "Tạo kế hoạch đi Trung Quốc" CTA

2. Onboarding (chat/form hybrid, tối đa 6 câu)
   ├─ Tháng dự định đi
   ├─ Số ngày
   ├─ Số người
   ├─ Sở thích (thiên nhiên / đô thị / ẩm thực / văn hoá)
   └─ Mức kinh nghiệm đi TQ (lần đầu / đã đi)

3. Chatbot trả về 3–5 gợi ý điểm đến
   ├─ Lý do phù hợp theo sở thích
   ├─ Mùa tốt nhất
   ├─ Cảnh báo nếu tháng chọn trùng sự kiện đông/lễ
   └─ Mức dễ đi cho người mới

4. User chọn 1+ điểm đến

5. Hệ thống tạo Trip Readiness Pack (async job)
   ├─ Tab Tổng quan
   ├─ Tab Thời tiết & Trang phục
   ├─ Tab Visa
   ├─ Tab Thanh toán
   ├─ Tab Internet & App
   └─ Tab Nguồn cần xác minh

6. User export PDF / copy text / share link

7. User có thể quay lại chỉnh sửa trong 30 ngày
```

---

## 5. Kiến trúc hệ thống

### 5.1. Sơ đồ tổng quan

```
User (mobile web)
      │
      ▼
Next.js + Tailwind  ──streaming──►  hiển thị response
      │
      ▼
FastAPI backend
      ├── Auth / session (anonymous, no login in MVP)
      └── AI Orchestrator (LangGraph)
              ├── Intent Router → Phase 0 agent
              │                → Phase 1 agent
              │                → (Phase 2/3 placeholder, not built)
              ├── Trip State Memory (PostgreSQL session)
              ├── RAG Retriever (curated KB Markdown → Qdrant later)
              ├── Web Search (Tavily, on-demand + cached 24h)
              ├── Tool layer
              │     ├── Weather API (OpenWeatherMap)
              │     └── PDF Export (server-side generation)
              └── Guardrail + Source Check
                        │
                        ▼
                  Final Response → stream về frontend

PostgreSQL
  ├── UserSession
  ├── TripProfile
  ├── Recommendation
  ├── ReadinessPack
  ├── SourceRecord
  ├── FeedbackEvent
  └── AuditLog

Audit Log → PostgreSQL (cùng instance, schema tách)
```

### 5.2. Tech stack — quyết định chốt

| Layer | Lựa chọn | Lý do |
|-------|----------|-------|
| Frontend | Next.js 14 + Tailwind CSS | Nhanh dựng, SSR cho SEO, built-in streaming |
| Backend | FastAPI (Python) | Async, dễ tích hợp LangGraph, 1 codebase |
| LLM | `claude-sonnet-4` cho synthesis + `claude-haiku` cho FAQ | Kiểm soát cost: haiku ~10x rẻ hơn |
| Orchestration | LangGraph | Stateful agent, retry, tool call loop |
| RAG | Curated Markdown + simple semantic search (MVP) → Qdrant khi KB > 500 entries | Tránh over-engineer |
| Web search | Tavily Search API, cache 24h | Ít hallucination hơn, có source URL |
| Database | PostgreSQL | Concurrent writes, audit trail, JSON support |
| Queue | `asyncio.create_task` (MVP) → Celery chỉ khi PDF queue gây bottleneck | Solo dev, đừng thêm dependency sớm |
| PDF export | WeasyPrint hoặc Puppeteer server-side | Không dùng browser-side jsPDF — layout phức tạp |
| Hosting | Railway hoặc Render (MVP) → migrate sau | Nhanh deploy, không cần DevOps riêng |
| Observability | Structured JSON logs + cost-per-request event + Sentry | Phục vụ go/no-go decision |

### 5.3. Quyết định đã điều chỉnh từ mermaid gốc

**Điều chỉnh 1 — Maps API:** Google Maps bị chặn tại Trung Quốc. Loại khỏi MVP hoàn toàn. Khi làm V1 itinerary: đánh giá Amap/Baidu Maps trước khi commit.

**Điều chỉnh 2 — OCR/Vision:** Bỏ khỏi MVP. Thuộc Phase 3. Cần kiểm thử latency thực tế trên mobile network TQ trước khi build.

**Điều chỉnh 3 — Trip State Memory:** Phải là session-scoped PostgreSQL, không in-memory. Người dùng cần quay lại chỉnh pack sau nhiều ngày.

**Điều chỉnh 4 — Auth:** MVP dùng anonymous session (không cần đăng ký). Session ID lưu localStorage + server. Tài khoản tùy chọn chỉ nếu user muốn sync nhiều thiết bị.

---

## 6. Data model

### 6.1. Entities

```python
# UserSession
session_id: UUID          # PK
created_at: timestamp
device_type: str          # mobile | desktop
locale: str               # vi | en
consent_flags: JSON       # analytics consent
# KHÔNG lưu email, IP, hoặc bất kỳ PII nào

# TripProfile
profile_id: UUID          # PK
session_id: UUID          # FK
month: int                # 1-12
duration_days: int
party_size: int
interests: str[]          # ["nature", "food", "city", "culture"]
experience_level: str     # first_time | returning
selected_destinations: str[]
created_at: timestamp
updated_at: timestamp

# Recommendation
rec_id: UUID              # PK
profile_id: UUID          # FK
destination_id: str
reasons: str[]
source_ids: UUID[]
confidence: str           # confirmed | likely | unverified
generated_at: timestamp

# ReadinessPack
pack_id: UUID             # PK
profile_id: UUID          # FK
sections: JSON            # { overview, visa, payment, internet, packing }
export_status: str        # draft | ready | exported
share_token: str          # random 32-char, expires in 30 days
share_token_expiry: timestamp
created_at: timestamp

# SourceRecord
source_id: UUID           # PK
title: str
url: str
source_type: str          # official | service | community
last_checked_at: timestamp
risk_level: str           # high | medium | low
# high = visa/payment/emergency — bắt buộc hiển thị cho user

# FeedbackEvent
feedback_id: UUID         # PK
session_id: UUID          # FK (không gắn với user PII)
answer_id: str
rating: str               # helpful | unhelpful | wrong_source
issue_type: str           # outdated | inaccurate | missing | other
free_text: str            # PII-redacted trước khi lưu
created_at: timestamp

# AuditLog
log_id: UUID              # PK
session_id: UUID
event_type: str
payload: JSON             # không chứa PII
cost_vnd: int             # ước tính cost LLM/API cho event này
created_at: timestamp
```

### 6.2. Quy tắc data

- `free_text` trong FeedbackEvent: chạy qua PII detector trước khi INSERT, strip nếu có số hộ chiếu/thẻ
- Session data: TTL 90 ngày, sau đó anonymize (xóa device_type, locale)
- Share token: expire 30 ngày, có endpoint revoke
- Conversation log (raw chat): không lưu sau 24h

---

## 7. API contracts

### 7.1. Endpoints MVP

```
POST   /api/trip/profile
  body:  { month, duration_days, party_size, interests[], experience_level }
  return: { profile_id }
  note: validate range, no PII fields

POST   /api/recommendations
  body:  { profile_id }
  return: { recommendations: [ { destination_id, name, reasons[], season_best,
             warning?, difficulty, source_ids[] } ] }
  note: streaming optional (SSE)

POST   /api/pack/generate
  body:  { profile_id, selected_destination_ids[] }
  return: { pack_id, status: "generating" }
  note: async job, poll /api/pack/{id} hoặc SSE progress

GET    /api/pack/{pack_id}
  auth: session_id header hoặc share_token query param
  return: { pack_id, sections: { overview, visa, payment, internet, packing },
             sources: SourceRecord[], generated_at }

POST   /api/pack/{pack_id}/export
  body:  { format: "pdf" | "text" }
  return: { download_url } hoặc { text }
  note: PDF URL expire 1h

GET    /api/pack/{pack_id}/share
  return: { share_url, expires_at }

DELETE /api/pack/{pack_id}/share
  note: revoke share token

POST   /api/feedback
  body:  { answer_id, rating, issue_type, comment? }
  return: { feedback_id }
  note: PII scrub trước khi persist

GET    /api/health
  return: { status, version, cost_per_pack_today_vnd }
```

### 7.2. Streaming pattern

Pack generation dùng Server-Sent Events:

```
POST /api/pack/generate  →  { pack_id, status: "generating" }

SSE  /api/pack/{pack_id}/stream
  event: section_ready   data: { section: "visa", content: {...} }
  event: section_ready   data: { section: "payment", content: {...} }
  event: done            data: { pack_id }
  event: error           data: { message }
```

Frontend render section ngay khi nhận, không chờ toàn bộ.

---

## 8. Tính năng chi tiết theo phase

### Phase 0 — Khám phá & Gợi ý

#### FR-P0-01: Gợi ý điểm đến

```
Input:  sở thích, số ngày, tháng đi, kinh nghiệm
Output: 3–5 điểm đến, mỗi nơi gồm:
          - Tên + vùng (Bắc / Đông Nam / Tây Nam / Tây Bắc / Hải Nam)
          - Lý do phù hợp với sở thích đã chọn
          - Mùa tốt nhất (xanh), mùa chấp nhận (vàng), không khuyến khích (đỏ)
          - Mức dễ đi cho người mới: dễ / trung bình / khó
          - Budget band ước tính (VND/ngày/người)

Tools:  RAG (knowledge base 20+ curated destinations)
        web_search chỉ khi query cần cập nhật mới (sự kiện, mở cửa)
Latency: < 5s TTFT
```

#### FR-P0-02: Cảnh báo sự kiện & lễ hội

Logic kích hoạt cảnh báo khi tháng chọn trùng ±7 ngày:

| Sự kiện | Tháng | Ảnh hưởng |
|---------|-------|-----------|
| Tết Nguyên Đán | 1–2 (thay đổi theo năm) | Giá tăng 2–3x, giao thông tắc nghẽn toàn quốc |
| Thanh Minh | 4 | Nghĩa địa và điểm tham quan đông, một số đóng cửa |
| Tuần Vàng tháng 5 | 5/1–7 | Đông nhất trong năm, booking khó, giá cao |
| Quốc Khánh — Tuần Vàng tháng 10 | 10/1–7 | Tương tự tháng 5, toàn quốc di chuyển |
| Mùa hoa anh đào | 3–4 (tùy vùng) | Tích cực: đẹp, nhưng đông tại Vũ Hán, Bắc Kinh |

Nội dung cảnh báo: tên sự kiện + tác động cụ thể + khuyến nghị (đặt sớm / chọn điểm khác / tránh hoàn toàn).

#### FR-P0-03: Thời tiết theo tháng/vùng

```
Nguồn: OpenWeatherMap historical + knowledge base local
Output per region:
  - Nhiệt độ trung bình min/max (°C)
  - Khả năng mưa: thấp / trung bình / cao
  - Đánh giá tổng: rất tốt / tốt / chấp nhận / không khuyến khích
  - Ghi chú đặc biệt (mùa lũ, bão, sương mù...)

Không gọi là "forecast" — dùng "thường gặp theo mùa" hoặc "historical average"
```

#### FR-P0-04: Gợi ý trang phục & hành lý

Kết hợp: thời tiết + loại địa điểm + số ngày.

Quy tắc đặc biệt:
- Chùa / đền / cung điện → nhắc mặc kín, tránh áo hở vai/cắt ngắn
- Leo núi / trekking → nhắc giày chống trượt, áo mưa nhẹ
- Mùa đông vùng Bắc TQ → nhắc layering (3 lớp), khăn cổ, mũ
- Hải Nam quanh năm → kem chống nắng SPF50+, đồ biển

---

### Phase 1 — Chuẩn bị trước chuyến đi

#### FR-P1-01: Visa checklist

```
Input:  mục đích (du lịch / thăm thân / công việc),
        lịch sử đặc biệt (từng xin chứng nhận hôn nhân với công dân TQ?)
Output: loại visa phù hợp (L, F, Q, S)
        danh sách hồ sơ đầy đủ theo loại
        timeline nộp khuyến nghị (15–20 ngày trước)
        chi phí ước tính (lệ phí ĐSQ + phí CVASC)
        cảnh báo đặc biệt nếu có
        source links: visana.vn, website CVASC chính thức
        disclaimer bắt buộc:
          "Thông tin tham khảo, cập nhật [date]. Xác minh với đại sứ quán
           trước khi nộp hồ sơ. Chatbot không chịu trách nhiệm pháp lý."

Không được: khẳng định user sẽ được cấp visa
Phải có:    last_checked_at, confidence level
```

**Cảnh báo quan trọng (quy định mới từ 22/04/2025):** Người từng xin chứng nhận lãnh sự cho giấy xác nhận hôn nhân với công dân TQ có thể bị từ chối visa du lịch — chatbot phải hỏi và cảnh báo điều này.

#### FR-P1-02: Hướng dẫn setup Alipay/WeChat Pay

**Nguyên tắc bắt buộc: hướng dẫn phải thực hiện trước khi sang TQ, không phải tại TQ.**

```
Bước 1: Tải app và đăng ký bằng số điện thoại VN
        → phải có SIM VN để nhận SMS xác minh
        → làm từ Việt Nam, không phải tại sân bay TQ

Bước 2: Liên kết thẻ Visa/Mastercard quốc tế
        → Alipay ưu tiên (ổn định hơn với foreigners năm 2026)
        → WeChat Pay là backup

Bước 3: Test giao dịch nhỏ trước chuyến đi

Cảnh báo phải hiển thị rõ:
  ⚠ Tắt VPN TRƯỚC KHI thanh toán — IP không khớp GPS sẽ bị block
  ⚠ Giao dịch giới hạn $5,000 USD/lần với tài khoản foreigner
  ⚠ Không thể chuyển tiền cho người khác — chỉ dùng mua hàng/dịch vụ
```

Danh sách 10 lỗi phổ biến và cách xử lý (FR-P1-02-errors):
1. VPN bật → tắt VPN, mở lại app
2. Ngân hàng VN block → gọi hotline ngân hàng, mở "giao dịch quốc tế"
3. Lỗi "Risk Control" → thử lại sau 10 phút, hoặc dùng app kia
4. Không nhận được SMS xác minh → đổi SIM khác / dùng email backup
5. App crash khi mở camera QR → cập nhật app, restart điện thoại
6. Vượt giới hạn giao dịch → chia nhỏ hoặc dùng cả 2 app
7. Không thanh toán được ở địa điểm cụ thể → merchant không hỗ trợ foreigner card, tìm ATM
8. App yêu cầu face recognition → làm trong vùng có wifi tốt, ánh sáng đủ
9. Bị tạm khóa tài khoản → unlock qua app settings > security
10. Không scan được QR → tăng độ sáng màn hình merchant, dùng "pay code" thay vì scan

#### FR-P1-03: Internet & App checklist

```
VPN:
  - Khuyến nghị: ExpressVPN hoặc NordVPN (cập nhật 6 tháng/lần)
  - Cài từ Việt Nam — không tải được từ TQ
  - Test trước khi đi: mở Google.com trong khi kết nối VPN
  - Lưu ý: TẮT VPN khi dùng Alipay/WeChat Pay

SIM data tại TQ:
  - Mua tại VN: China Unicom traveler SIM (~200–300k/7 ngày)
  - Mua tại sân bay TQ: đắt hơn ~30%, nhưng tiện nếu cần
  - eSIM: Airalo hoặc Holafly — dễ dùng nhưng đắt hơn SIM vật lý
  - Lưu ý: SIM TQ không dùng Google được nếu không có VPN

App PHẢI cài từ Việt Nam (trước khi sang):
  - Alipay (thanh toán)
  - WeChat (thanh toán + liên lạc)
  - Didi (gọi xe, có dịch tự động với tài xế)
  - 12306 (vé tàu cao tốc — giao diện TQ)
  - Amap / Gaode Maps (bản đồ hoạt động tại TQ)
  - Baidu Translate (dịch offline, quan trọng khi không có mạng)
  - Meituan (đồ ăn delivery nếu cần)

App BỊ CHẶN tại TQ — cần VPN:
  - Google Maps, Google Translate, Gmail, Chrome search
  - Facebook, Instagram, YouTube, Twitter/X
  - WhatsApp (có thể chập chờn)
  - Các app VPN phải cài TRƯỚC khi vào TQ
```

---

## 9. Guardrail & content policy

### 9.1. Bắt buộc với mọi high-risk answer

High-risk = visa, thanh toán, pháp lý, khẩn cấp.

Mỗi response high-risk **bắt buộc** có cấu trúc:

```json
{
  "content": "...",
  "source": {
    "title": "Trung tâm dịch vụ visa Trung Quốc",
    "url": "https://...",
    "last_checked_at": "2026-05-01",
    "confidence": "confirmed"  // confirmed | likely | unverified
  },
  "disclaimer": "Thông tin tham khảo. Xác minh trước khi thực hiện.",
  "needs_human_review": false  // true = gắn badge "cần xác minh"
}
```

### 9.2. PII detector

Chạy trên toàn bộ input người dùng trước khi gửi lên LLM:

```python
# Patterns cần detect và redact
PATTERNS = [
    r'\b[A-Z]{1,2}\d{7,8}\b',          # hộ chiếu VN
    r'\b\d{12}\b',                        # CCCD 12 số
    r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b',  # số thẻ
    r'\b\d{3}[\s-]?\d{3}[\s-]?\d{3}\b', # số điện thoại dạng đặc biệt
]
# Nếu detect → redact thành [REDACTED], log warning, không lưu
```

### 9.3. Fallback khi không có thông tin chắc chắn

Chatbot không được đoán khi không có nguồn xác minh. Template fallback:

> "Tôi không có thông tin cập nhật về [topic] để trả lời chính xác. Vui lòng kiểm tra trực tiếp tại [nguồn chính thức] trước khi quyết định."

### 9.4. Content review schedule

| Loại nội dung | Tần suất review | Trigger review ngay |
|---------------|-----------------|---------------------|
| Visa/pháp lý | Hàng tháng | Khi có feedback "wrong_source" >= 3 lần |
| Thanh toán/app | Hàng tháng | Khi Alipay/WeChat update major version |
| Thời tiết/mùa | 6 tháng/lần | Không trigger |
| Địa điểm/văn hoá | Hàng quý | Khi có feedback nghiêm trọng |

---

## 10. Analytics events

Tất cả events gửi về `AuditLog`. Không lưu PII trong payload.

```
session_started          { device_type, referrer }
onboarding_completed     { duration_days, month, interests_count, skipped_fields }
recommendations_viewed   { count, latency_ms, source_coverage_pct }
destination_selected     { destination_id, rank }
pack_generation_started  { profile_id }
pack_section_ready       { section_name, latency_ms, cost_vnd }
pack_completed           { total_latency_ms, total_cost_vnd, sections_count }
section_expanded         { section_name }
source_clicked           { source_id, risk_level }
pack_exported            { format }
pack_shared              { expires_in_days }
feedback_submitted       { rating, issue_type }
share_token_revoked      { }
```

**Funnel tracking bắt buộc:**

```
session_started
  → onboarding_completed      (activation)
    → recommendations_viewed
      → destination_selected
        → pack_completed       (North Star)
          → pack_exported       (retention signal)
            → session_started (return)  (D7 retention)
```

---

## 11. Non-functional requirements

### 11.1. Performance targets

| Metric | Target | Minimum |
|--------|--------|---------|
| TTFT (first token) | < 2.5s | < 5s |
| Full answer (normal) | < 10s | < 20s |
| Pack generation | < 30s async | < 60s |
| PDF export | < 15s | < 30s |
| Uptime (beta) | 99% | 98% |
| Mobile viewport | 375px full | No horizontal scroll |
| Cost per completed pack | <= 5.000 VND | <= 10.000 VND |

### 11.2. Security

- HTTPS everywhere, không có endpoint HTTP thuần
- Session token: httpOnly cookie + CSRF token
- Rate limiting: 100 requests/hour per session
- No PII storage (xem mục 9.2)
- Share token: random 32 chars, TTL 30 ngày, có endpoint revoke
- CORS: chỉ chấp nhận từ domain production

### 11.3. Mobile-first checklist

- [ ] Tất cả buttons >= 44px tap target
- [ ] Text >= 16px để tránh zoom trên iOS
- [ ] Không có horizontal scroll ở 375px
- [ ] Streaming response không làm layout shift
- [ ] PDF export readable trên màn hình 5 inch (font >= 12pt)
- [ ] Export/share flow hoạt động với 1 tay

---

## 12. Milestone & go/no-go

### 12.1. Lịch milestone

| Milestone | Tuần | Deliverable | Exit criteria |
|-----------|------|-------------|---------------|
| M0 — Content skeleton | 1 | KB taxonomy, source schema, 20 curated destinations, checklist templates | Content policy approved |
| M1 — Alpha | 2–4 | Onboarding + destination + weather/packing | 10 internal sessions, no critical bugs |
| M2 — Readiness Pack beta | 5–6 | Visa/payment/internet checklist + source UX | 30 beta users, activation >= 35% |
| M3 — Export/share | 7 | PDF/text/share link + revoke | Export success >= 95% in tests |
| M4 — Public MVP | 8 | Monitoring, analytics, feedback, landing page | Go criteria met |
| M5 — V1 spike | 9–12 | Prototype itinerary | Chỉ proceed nếu M4 retention gate met |

### 12.2. Go/no-go criteria

| Mốc | Go khi | No-go/pivot khi |
|-----|--------|-----------------|
| Beta (tuần 8) | Activation >= 35%, no safety incident | Activation < 20% sau 2 tuần |
| Public launch | 300 packs completed, D7 >= 20%, NPS >= 45 | D7 < 10% không có use case lặp lại |
| Mở Premium | Paid intent >= 8%, 20 users sẵn sàng trả | Paid intent < 3% sau 4 tuần |
| Mở V1 (itinerary) | D7 retention >= 20% từ MVP | Không đạt retention gate |
| Mở B2B | 3 design partners có nhu cầu thật | Không có buyer rõ ràng |

### 12.3. Definition of Done cho từng tính năng

- [ ] Unit test coverage >= 80% cho business logic
- [ ] Integration test với mocked provider failures (search fail, LLM timeout, DB down)
- [ ] Golden-answer test cho 20 scenarios — high-risk answers phải có source + disclaimer
- [ ] Mobile visual QA tại 375px và 390px
- [ ] Cost và latency dashboard active
- [ ] Manual review content visa/payment trước beta
- [ ] PII redaction test pass

---

## 13. Quy tắc không được vi phạm

Worker phải in và dán danh sách này cạnh màn hình:

### Không được build

1. Lưu số hộ chiếu, CCCD, số thẻ ngân hàng, ảnh giấy tờ
2. Tự đặt phòng/vé thay user (MVP và V1)
3. Khẳng định chắc chắn user sẽ được cấp visa
4. Dùng Google Maps on-trip tại TQ (bị chặn)
5. Build Phase 2/3 trước khi MVP đạt retention gate
6. Thêm Celery/Redis/Qdrant trước khi cần thiết thực sự

### Không được bỏ qua

1. Source URL + timestamp cho mọi high-risk answer
2. PII detector chạy trước khi gửi input lên LLM
3. Disclaimer trên visa/payment/legal content
4. Streaming response (không để user chờ full answer)
5. Analytics funnel tracking từ ngày đầu
6. Cost tracking per request (không để LLM cost vượt 5.000 VND/pack)

### Khi không chắc chắn

Ưu tiên theo thứ tự:
1. An toàn người dùng > tính năng
2. Thông tin có nguồn > thông tin không nguồn
3. MVP hoạt động tốt > nhiều tính năng hoạt động kém
4. Hỏi lại owner > tự quyết định và build sai hướng

---

## Phụ lục A — Nguồn tham chiếu đã xác minh

| Nguồn | URL | Loại | Review |
|-------|-----|------|--------|
| CVASC chính thức | https://chn.visaforchina.cn | Official | Hàng tháng |
| Visana visa guide | https://visana.vn/xin-visa-trung-quoc | Service | Hàng tháng |
| 12306 tàu cao tốc | https://www.12306.cn | Official | Khi có update |
| Trip.com (tàu EN) | https://www.trip.com/trains | Service | Quý/lần |
| Alipay for foreigners | https://intl.alipay.com | Official | Khi có update |
| WeChat Pay | https://pay.weixin.qq.com | Official | Khi có update |
| OpenWeatherMap | https://openweathermap.org | Data | Auto |

---

## Phụ lục B — Open questions (cần owner quyết định trước launch)

1. Dùng tài khoản bắt buộc hay anonymous session trong MVP?
2. Nguồn chính thức nào được whitelist cho visa và khẩn cấp?
3. Affiliate/deep link khách sạn/tàu có được dùng không? Chính sách disclosure?
4. Ngân sách tối đa cho LLM/search/API mỗi user mỗi tháng?
5. Ai chịu trách nhiệm review content high-risk trước beta?
6. Retention policy cụ thể: conversation log giữ bao lâu?

---

_Tài liệu này được tổng hợp từ BRD v2.0 + PRD v2.0 + kiến trúc mermaid reviewed._
_Cập nhật lần cuối: Tháng 6/2026 — version 1.0_
_Mọi thay đổi phải qua owner review trước khi áp dụng._
