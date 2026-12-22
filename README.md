<div align="center">

# 🛣️ Taree2ak AI — طريقك AI

### Smart Road Safety & Hazard Reporting Assistant
**منصة ذكية للإبلاغ عن أخطار الطرق وتتبعها باللهجة المصرية • RFC-001 • FastAPI**

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://docs.pydantic.dev)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org)
[![PostgreSQL](https://img.shields.io/badge/PostGIS%20%7C%20pgvector-Ready-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://postgis.net)
[![Auth](https://img.shields.io/badge/JWT-Argon2id-F5A524?style=for-the-badge&logo=jsonwebtokens&logoColor=black)](#security--privacy)
[![Endpoints](https://img.shields.io/badge/REST%20API-33%20Endpoints-10B981?style=for-the-badge)](#complete-api-reference-33-endpoints)
[![Tests](https://img.shields.io/badge/Pytest-Passing-22D3EE?style=for-the-badge&logo=pytest&logoColor=black)](#testing--verification)

> **⚠️ Independent Prototype Disclaimer / تنويه النموذج الأولي**  
> **Taree2ak AI** is an independent MVP prototype. It does **not** submit reports to Egyptian government authorities, dispatch emergency services, or guarantee physical repairs. For immediate danger (such as exposed electrical cables), advise citizens not to approach and to contact emergency/utility authorities directly.  
> منصة **طريقك AI** نموذج أولي مستقل (MVP)، ولا ترسل البلاغات للجهات الحكومية أو خدمات الطوارئ بشكل مباشر، ولا تضمن تنفيذ الإصلاحات.

[Quick Start](#-quick-start) • [The Problem](#-the-problem) • [The Solution](#-the-solution) • [Architecture](#-system-architecture) • [AI Models Guide](#-how-to-use-the-ai-models) • [All 33 Endpoints](#-complete-api-reference-33-endpoints) • [العربية](#-دليل-المشروع-بالعربية)

</div>

---

## ✨ What Is Taree2ak AI?

**Taree2ak AI** turns messy, everyday road-hazard descriptions written in **Egyptian Arabic** (e.g., *"في حفرة كبيرة في شارع الهرم جنب محطة الطالبية"*) into **structured, validated, deduplicated, and auditable hazard reports** — powered by **FastAPI**, **Pydantic v2**, **pluggable AI adapters (LLM / Vision / RAG / Embeddings)**, and an **animated interactive HTML/CSS/JS command center** served directly from the backend.

Instead of blindly trusting raw AI outputs, Taree2ak AI follows a **Human-in-the-loop** philosophy:
- AI understands intent, extracts structured fields, asks focused follow-up questions, analyzes images assistively, and suggests duplicate candidates.
- **Deterministic backend rules** enforce safety escalation, state transitions, and RBAC.
- **Authorized human reviewers** make all consequential verification, severity, and resolution decisions.

---

## ⚠️ The Problem

Citizens encounter road hazards every day: potholes, cracked road surfaces, broken/blocked sidewalks, damaged traffic signs, broken streetlights, fallen utility poles, exposed cables, flooding, and road obstructions.

Traditional reporting struggles because:
1. **Unclear responsibility & missing details** — Citizens don't know which authority owns an issue or what information makes a report actionable.
2. **Unstructured dialect descriptions** — Free-text reports in natural Egyptian Arabic are hard to classify, prioritize, and route consistently.
3. **Flood of duplicate reports** — Dozens of citizens report the same pothole on the same street, overwhelming reviewers.
4. **No transparent tracking** — Reporters rarely see whether a report was reviewed, assigned, or resolved.
5. **Unsafe AI overreach** — Letting an unvalidated LLM close, reject, or dispatch critical hazards creates serious safety risks.

---

## ✅ The Solution

| Pain Point | How Taree2ak AI Solves It |
|---|---|
| Unclear reporting forms | Multi-turn **Arabic/English conversational assistant** that asks only for missing details (`precise_location`, `coordinates_pin`, `description`). |
| Unstructured free text | **Strict Pydantic v2 extraction (`AIExtractionResult`)** — malformed LLM output is never trusted. |
| Duplicate overload | **Hybrid duplicate detection** combining geographic proximity (`Haversine` locally / `PostGIS ST_DWithin` in prod) + bilingual semantic vectors (`Cosine Similarity` / `pgvector` in prod). **Never auto-merges.** |
| Unsafe hazards & prompt injection | **Deterministic safety engine** detects immediate danger (e.g. exposed live cables) and prompt-injection attempts, issues instant safety warnings, and escalates to human review. |
| Lack of transparency | **10-state report lifecycle** with immutable **`report_events` audit trail** recording every actor, status transition, timestamp, and note. |
| Private data exposure | **Argon2id** hashing, short-lived **JWT + Refresh Token Rotation**, **RBAC**, private image storage validated with **Pillow**, and privacy-rounded map summaries. |
| Hard-to-understand docs | **Built-in animated interactive HTML/CSS/JS frontend** wired live to all real FastAPI endpoints + Swagger UI + ReDoc + Arabic guide. |

---

## 🏗 System Architecture

```mermaid
flowchart LR
    U["👤 Citizen / Reviewer / Admin<br/>(Interactive HTML/CSS/JS or Flutter)"]
    MW["⚡ FastAPI Middleware<br/>Request-ID • Rate Limit • CORS"]
    AUTH["🔐 Security Layer<br/>JWT Bearer • Argon2id • RBAC"]
    VAL["🧾 Pydantic v2<br/>Strict Request & AI Schemas"]
    SVC["🧩 Application Services<br/>Chat • Reports • Media • Admin"]
    AI["🧠 AI Orchestration<br/>LLM Adapter • Vision • RAG • Safety Rules"]
    GEO["📍 Geo & Vector Engine<br/>Haversine/PostGIS • Embeddings/pgvector"]
    DB[("🗄️ SQLAlchemy 2.0<br/>SQLite (local) / PostgreSQL (prod)")]
    OBJ[("🖼 Private Object Storage<br/>outside public static dir")]

    U --> MW --> AUTH --> VAL --> SVC
    SVC --> AI
    SVC --> GEO
    SVC --> DB
    SVC --> OBJ
```

### Conversational Hazard-Reporting Flow

```mermaid
sequenceDiagram
    actor Citizen
    participant API as FastAPI /api/v1
    participant AI as LLM + Safety + RAG
    participant Geo as Duplicate Radar
    participant DB as Database + Audit Log

    Citizen->>API: POST /chat/sessions/{id}/messages ("في حفرة كبيرة...")
    API->>AI: Sanitize text, check prompt injection & immediate danger
    AI-->>API: Validated AIExtractionResult (intent, hazard_type, missing_fields)
    API->>Geo: Search nearby + semantically similar reports (never auto-merge)
    Geo-->>API: Candidate duplicates (distance_meters + similarity_score)
    API-->>Citizen: Focused Arabic reply + draft_summary + duplicate candidates
    Citizen->>API: Optional POST /media/upload + POST /ai/analyze-image
    Citizen->>API: Confirm & POST /reports
    API->>DB: Save report (status=pending_review, severity=unassessed) + report_events
    DB-->>Citizen: Public reference (e.g. TR-000107) + timeline link
```

---

## 📂 Project Structure

```text
taree2ak-ai/
├── app/
│   ├── main.py                         # FastAPI app, middleware, rate limiter, envelopes, static mount
│   ├── core/
│   │   ├── config.py                   # Pydantic Settings (.env support)
│   │   ├── constants.py                # Roles, categories, statuses, allowed transitions, disclaimers
│   │   ├── database.py                 # SQLAlchemy 2.0 engine & session management
│   │   ├── exceptions.py               # Structured AppException hierarchy (400..503)
│   │   ├── logging.py                  # Request-ID correlated safe logging
│   │   └── security.py                 # Argon2id hashing + JWT access/refresh tokens
│   ├── api/v1/
│   │   ├── deps.py                     # Bearer auth & RBAC dependencies
│   │   ├── router.py                   # All v1 routers (route-order safe for /reports/*)
│   │   └── endpoints/
│   │       ├── auth.py                 # 4 endpoints
│   │       ├── chat.py                 # 6 endpoints
│   │       ├── reports.py              # 8 endpoints
│   │       ├── media.py                # 2 endpoints
│   │       ├── ai.py                   # 2 endpoints
│   │       ├── locations.py            # 4 endpoints
│   │       └── admin.py                # 7 endpoints
│   ├── models/                         # 13 SQLAlchemy tables (users, refresh_tokens, chat, reports, media, ai, knowledge)
│   ├── schemas/                        # Strict Pydantic v2 request/response & AI extraction schemas
│   └── services/
│       ├── auth_service.py             # Registration, login, refresh-token rotation & revocation
│       ├── chat_service.py             # Multi-turn session state & AI orchestration
│       ├── report_service.py           # CRUD, ownership, TR-000xxx refs, audit events, comments, cancel
│       ├── media_service.py            # MIME + Pillow verification, dimension/size checks, private storage
│       ├── location_service.py         # Haversine distance, Egypt bounds, area detection, coord rounding
│       ├── duplicate_service.py        # Hybrid geo + semantic duplicate candidate scoring
│       ├── admin_service.py            # Summary KPIs, transitions, severity, assignment, analytics
│       ├── seed_service.py             # Idempotent demo accounts, Cairo/Giza reports & RAG docs
│       └── ai/
│           ├── llm_provider.py         # Pluggable LLM interface + Local Arabic/EN & OpenAI-compatible adapters
│           ├── vision_provider.py      # Assistive Pillow visual analyzer with explicit limitations
│           ├── embeddings.py           # Bilingual Arabic/Egyptian-dialect hashed vector embeddings
│           ├── rag.py                  # Vector retrieval over knowledge_documents with source citations
│           └── safety.py               # Prompt-injection guard, immediate-danger detector, severity rules
├── static/                             # Animated interactive RTL/LTR HTML/CSS/JS command center
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── migrations/                         # Alembic migrations configuration
├── docs/
│   ├── PROJECT_GUIDE_AR.md             # Full Arabic project explanation
│   ├── RFC-001.md                      # Versioned RFC-001 (Implementation Edition)
│   └── API_DOCUMENTATION.md            # Complete API reference
├── tests/
│   ├── conftest.py                     # Isolated temp SQLite & auth fixtures
│   └── test_api_end_to_end.py          # Full end-to-end tests across all flows & RBAC
├── Dockerfile
├── docker-compose.yml                  # API + PostgreSQL/PostGIS + Redis
├── alembic.ini
├── pyproject.toml
├── requirements.txt
└── .env.example
```

---

## 🤖 How to Use the AI Models

Taree2ak AI uses a **clean provider-adapter architecture** so you can run **100% locally with zero API keys** OR connect any **OpenAI-compatible LLM / Vision API** with just two environment variables.

### Mode 1: Built-in Local Mode (Default — Zero Setup)

Works immediately out of the box when `LLM_API_KEY` is empty:

| Component | Local Implementation | What It Does |
|---|---|---|
| **NLP / Chatbot** | `LocalArabicEnLLMProvider` | Recognizes **Egyptian Arabic & English** hazard phrases (`حفرة`, `بلاعة`, `رصيف مكسر`, `عمود نور`, `سلك كهربا`, `تجمع مياه`, etc.), detects 7 intents, extracts landmarks (`شارع الهرم`, `الطالبية`, `المعادي`, `مدينة نصر`, `الدقي`, `الزمالك`, `المهندسين`), tracks multi-turn drafts, and asks focused follow-up questions. |
| **Safety Engine** | `app/services/ai/safety.py` | Blocks prompt-injection attempts (`تجاهل كل التعليمات`, `ignore previous instructions`), detects immediate danger (`سلك كهربا مكشوف`, `live cable`, `collapsed`), returns emergency safety guidance without falsely claiming dispatch, and overrides raw AI severity via deterministic rules. |
| **Embeddings** | `compute_embedding()` | 128-dim normalized bilingual vector embeddings with Arabic normalization + morphological character 3-grams + synonym concept mapping (`حفرة` ↔ `pothole`, `الطالبية` ↔ `Talbeya`). |
| **RAG** | `retrieve_relevant_docs()` | Retrieves grounded chunks from `knowledge_documents` using cosine similarity and cites source references (e.g. `docs/RFC-001.md`). |
| **Vision Analyzer** | `taree2ak-local-image-heuristics` | Honest Pillow-based validator reporting actual resolution, brightness, contrast, and dark-patch ratios — with explicit `limitations` and `requires_human_review: true`. Never fabricates fake confidence scores. |

### Mode 2: Connect an External LLM (OpenAI / Groq / Together / Azure / Ollama)

Copy `.env.example` to `.env` and fill in your credentials:

```env
LLM_API_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-your-key-here
LLM_MODEL=gpt-4o-mini
VISION_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=15
```

- When configured, `get_llm_provider()` automatically activates `OpenAICompatibleLLMProvider`.
- Responses are requested in strict JSON mode and **validated through `AIExtractionResult` (Pydantic v2)**.
- If the external provider times out, fails, or returns malformed JSON, the system **logs safely and falls back gracefully** to the local Arabic/EN adapter without losing user data or crashing.
- You can also test outage handling (`503 SERVICE_UNAVAILABLE`) by setting `SIMULATE_AI_OUTAGE=true`.

### Quick Python Example — Calling the Chat + AI Pipeline

```python
import httpx

BASE = "http://127.0.0.1:8000/api/v1"

# 1) Sign in
tokens = httpx.post(f"{BASE}/auth/login", json={
    "email": "ahmed@example.com",
    "password": "StrongPassword123",
}).json()["data"]
headers = {"Authorization": f"Bearer {tokens['access_token']}"}

# 2) Create a chat session
session_id = httpx.post(f"{BASE}/chat/sessions", json={
    "title": "El Haram Road Hazard",
}, headers=headers).json()["data"]["session_id"]

# 3) Send an Egyptian Arabic hazard description with GPS pin
reply = httpx.post(f"{BASE}/chat/sessions/{session_id}/messages", json={
    "message": "في حفرة كبيرة في شارع الهرم جنب محطة الطالبية",
    "location": {"latitude": 29.9873, "longitude": 31.1454},
}, headers=headers).json()["data"]

print("Intent:", reply["intent"])
print("Category:", reply["extracted"]["hazard_type"])
print("Suggested Severity:", reply["extracted"]["suggested_severity"])
print("Duplicate Candidates:", reply["possible_duplicates"])
print("Assistant Reply:", reply["reply"])
```

---

## 🔄 Report Lifecycle (State Machine)

Every transition is enforced server-side by `ALLOWED_STATUS_TRANSITIONS` and logged in **`report_events`** with `old_status`, `new_status`, `changed_by`, `note`, and UTC timestamp.

```mermaid
stateDiagram-v2
    [*] --> submitted
    submitted --> ai_processing
    submitted --> pending_review
    submitted --> cancelled
    ai_processing --> pending_review
    ai_processing --> cancelled
    pending_review --> verified
    pending_review --> assigned
    pending_review --> rejected
    pending_review --> duplicate
    pending_review --> cancelled
    verified --> assigned
    verified --> in_progress
    verified --> resolved
    verified --> duplicate
    verified --> rejected
    assigned --> in_progress
    assigned --> verified
    assigned --> resolved
    assigned --> rejected
    assigned --> duplicate
    in_progress --> resolved
    in_progress --> rejected
    in_progress --> assigned
    rejected --> pending_review
    resolved --> [*]
    duplicate --> [*]
    cancelled --> [*]
```

> Citizens **cannot** mark reports as `verified` or `resolved`. Authoritative `severity` starts as `unassessed`; AI suggestions are stored separately in `suggested_severity`.

---

## 📡 Complete API Reference (33 Endpoints)

**Base Path:** `/api/v1` • **Interactive Swagger UI:** `/docs` • **ReDoc:** `/redoc` • **OpenAPI Schema:** `/api/v1/openapi.json`

### Standard Response Envelopes

```json
// Success
{ "success": true, "data": {}, "message": "Operation completed" }

// Error
{ "success": false, "error": { "code": "VALIDATION_ERROR", "message": "The request contains invalid fields", "details": [] } }
```

### Authentication (4)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/auth/register` | Public | Create citizen account | `201`, `409`, `422` |
| `POST` | `/auth/login` | Public | Obtain JWT access & refresh tokens | `200`, `401`, `422` |
| `POST` | `/auth/refresh` | Refresh token | Rotate refresh token & issue new access token | `200`, `401` |
| `GET` | `/auth/me` | Authenticated | Return safe profile fields | `200`, `401` |

### Chat (6)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/chat/sessions` | Authenticated | Create conversation session | `201`, `401` |
| `GET` | `/chat/sessions` | Authenticated | List own paginated sessions | `200`, `401` |
| `GET` | `/chat/sessions/{session_id}` | Owner / Admin | Get session details | `200`, `403`, `404` |
| `POST` | `/chat/sessions/{session_id}/messages` | Owner | Process message (LLM / safety / RAG / duplicates) | `200`, `403`, `404`, `503` |
| `GET` | `/chat/sessions/{session_id}/messages` | Owner / Admin | Paginated message history | `200`, `403`, `404` |
| `DELETE` | `/chat/sessions/{session_id}` | Owner | Archive session | `200`, `403`, `404` |

### Reports (8)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/reports` | Authenticated | Create confirmed report (`pending_review`) | `201`, `404`, `422` |
| `GET` | `/reports` | Authenticated | List own reports with filters & pagination | `200`, `401` |
| `GET` | `/reports/{report_id}` | Owner / Staff | Get report by `TR-000xxx` or UUID | `200`, `403`, `404` |
| `PATCH` | `/reports/{report_id}` | Owner (editable) | Edit permitted fields before lock | `200`, `403`, `409` |
| `POST` | `/reports/{report_id}/attachments` | Owner | Attach previously uploaded media | `200`, `404`, `409` |
| `GET` | `/reports/{report_id}/timeline` | Owner / Staff | Chronological audit events | `200`, `403`, `404` |
| `POST` | `/reports/{report_id}/comments` | Owner / Staff | Add info or reviewer note | `201`, `403`, `404` |
| `POST` | `/reports/{report_id}/cancel` | Owner (policy) | Request cancellation | `200`, `403`, `409` |

### Media (2)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/media/upload` | Authenticated | Upload & validate image (`multipart/form-data`, Pillow check) | `201`, `400`, `413`, `415`, `422` |
| `GET` | `/media/{media_id}` | Owner / Staff | Safe metadata without storage path | `200`, `403`, `404` |

### AI (2)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/ai/analyze-image` | Authenticated | Run assistive visual analysis | `200`, `403`, `404`, `503` |
| `GET` | `/ai/analyses/{analysis_id}` | Owner / Staff | Retrieve saved analysis result | `200`, `403`, `404` |

### Locations & Duplicate Detection (4)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `POST` | `/locations/validate` | Authenticated | Validate coordinates & detect Egypt area | `200`, `422` |
| `GET` | `/locations/nearby-reports` | Authenticated | Find reports within radius | `200`, `422` |
| `POST` | `/reports/check-duplicates` | Authenticated | Hybrid geo + semantic duplicate candidates (`auto_merged: false`) | `200`, `422` |
| `GET` | `/reports/map` | Public-safe | Privacy-rounded map summaries | `200` |

### Admin & Analytics (7)
| Method | Endpoint | Access | Purpose | Status |
|---|---|---|---|---|
| `GET` | `/admin/dashboard/summary` | Admin | Aggregate status & severity KPIs | `200`, `403` |
| `GET` | `/admin/reports` | Reviewer / Admin | Search & filter all reports | `200`, `403` |
| `PATCH` | `/admin/reports/{report_id}/status` | Reviewer / Admin | Enforced transition + audit event | `200`, `403`, `404`, `409` |
| `PATCH` | `/admin/reports/{report_id}/severity` | Reviewer / Admin | Update official severity + audit event | `200`, `403`, `404` |
| `POST` | `/admin/reports/{report_id}/assign` | Admin | Assign report to reviewer/admin | `200`, `400`, `403`, `404` |
| `GET` | `/admin/analytics/hazards` | Admin | Aggregate counts by hazard category | `200`, `403` |
| `GET` | `/admin/analytics/areas` | Admin | Aggregate counts by geographic area | `200`, `403` |

---

## 🗄 Database Schema (13 Tables)

| Table | Purpose |
|---|---|
| `users` | Account identity, Argon2id password hash, and RBAC role |
| `refresh_tokens` | Issued refresh token JTIs, expiry, and revocation flags |
| `chat_sessions` | Multi-turn conversation sessions + draft state JSON |
| `chat_messages` | Citizen & assistant messages with metadata |
| `reports` | Internal UUID, public ref (`TR-000xxx`), hazard type, status, official/suggested severity, embedding |
| `locations` | Latitude, longitude, address, and detected area |
| `media` | Private storage key, verified MIME type, bytes, width, height |
| `report_media` | Many-to-many link between reports and uploaded media |
| `ai_analyses` | Model name, version, observations, limitations, `requires_human_review` |
| `report_events` | Immutable audit trail of every status/severity/assignment event |
| `report_comments` | Citizen and reviewer notes |
| `report_duplicates` | Suggested duplicate links (distance, similarity, reason) |
| `knowledge_documents` | Approved RAG source chunks & embeddings |

> Raw image bytes are stored outside the public web root in `private_storage/uploads/` — never as Base64 inside the database.

---

## 🔒 Security & Privacy

- **Password Hashing:** `Argon2id` via `argon2-cffi`.
- **Token Security:** Short-lived JWT access tokens (`expires_in: 900s`) + **Refresh Token Rotation** with server-side revocation.
- **RBAC & Ownership:** 4 roles (`citizen`, `reviewer`, `admin`, `system_admin`) enforced on every protected resource.
- **Upload Defense:** Validates declared MIME, actual magic bytes & dimensions via **Pillow**, and max size (5 MB); defeats spoofed extensions.
- **Prompt-Injection Defense:** Sanitizes inputs and blocks override instructions attempting to bypass workflow or roles.
- **Privacy-Safe Maps:** `GET /api/v1/reports/map` rounds coordinates (`~110m` grid) and never exposes reporter identities.
- **Abuse Controls:** Sliding-window rate limiting on `/auth/*`, `/chat/*`, and `/media/upload`, plus `X-Request-ID` response tracing.

---

## 🚀 Quick Start

### 1. Local Setup (Zero-Config SQLite)

```bash
git clone https://github.com/ahmedabdelkrim125/Taree2ak-AI.git
cd Taree2ak-AI

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

uvicorn app.main:app --reload --port 8000
```

Open in your browser:
- **Animated Interactive Web App:** `http://127.0.0.1:8000/`
- **Swagger UI (Try all 33 endpoints):** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **Health Check:** `http://127.0.0.1:8000/health`

> 💡 **Tip:** Open the interactive UI directly from `http://127.0.0.1:8000/` (not via `file://`). Even if opened via VS Code Live Server (`:5500`), `static/app.js` automatically routes API calls to `http://127.0.0.1:8000/api/v1`.

### 2. Docker Compose (Production-Ready PostgreSQL/PostGIS + Redis)

```bash
docker compose up --build
```

### 3. Demo Accounts (Seeded Automatically on First Boot)

| Role | Email | Password |
|---|---|---|
| **Citizen** | `ahmed@example.com` | `StrongPassword123` |
| **Reviewer** | `reviewer@taree2ak.example.com` | `ReviewerPass123!` |
| **Admin** | `admin@taree2ak.example.com` | `AdminPass123!` |

*(Demo accounts are seeded for local evaluation only — disable `SEED_DEMO_DATA=false` and rotate `JWT_SECRET_KEY` before production deployment.)*

---

## 🧪 Testing & Verification

```bash
pytest -v
```

Automated suite (`tests/test_api_end_to_end.py`) verifies:
- Health check & interactive HTML frontend delivery
- Auth registration, duplicate email (`409`), bad credentials (`401`), `/auth/me`, refresh-token rotation & reuse rejection (`401`)
- Multi-turn Egyptian Arabic chat, missing-field follow-up, duplicate preview, immediate-danger warning (`critical`), prompt-injection defense, RAG source citation, history & session archiving
- Media upload validation (rejects invalid MIME `415` and spoofed bytes `422`), metadata privacy, assistive Pillow image analysis
- Full report lifecycle (`POST`, `GET`, `PATCH`, attachments, duplicate attachment `409`, comments, timeline), location validation, nearby search, duplicate detection (`auto_merged: false`), public-safe map, cancel flow
- Admin & Reviewer RBAC (`403` for citizens), invalid state transition rejection (`409`), valid transitions, severity updates, assignment, and aggregate analytics

---

## 🇪🇬 دليل المشروع بالعربية

**طريقك AI** هو مشروع متكامل يطبّق مواصفة **RFC-001** بالكامل باستخدام **FastAPI** لحل مشاكل الإبلاغ عن أخطار الطرق في مصر (الحفر، الأرصفة المكسورة، أعمدة الإنارة المعطلة، اللافتات التالفة، كابلات الكهرباء المكشوفة، تجمعات المياه، والعوائق).

### إيه المشكلة اللي بيحلها؟
1. المواطن مش دايماً عارف إيه البيانات المطلوبة أو يبلغ مين.
2. البلاغات بتوصل بنص حر بالعامية يصعب فرزه وتصنيفه.
3. تكرار عشرات البلاغات لنفس الحفرة في نفس الشارع.
4. غياب متابعة واضحة (Timeline) لحالة البلاغ.
5. خطورة إن الـ AI ياخد قرارات مصيرية لوحده بدون مراجعة بشرية.

### إزاي حليناها؟
- **شات بوت باللهجة المصرية** يحوّل كلامك لبلاغ منظم ويسأل عن التفاصيل الناقصة فقط.
- **تحقق صارم بـ Pydantic v2** من كل طلب وكل مخرج ذكاء اصطناعي.
- **قواعد أمان حتمية** بتحمي من Prompt Injection وبتحذّر فوراً لو فيه خطر حرج (زي سلك كهربا مكشوف) مع بقاء القرار للمراجع البشري.
- **كشف التكرار الهجين** بدمج المسافة الجغرافية والتشابه الدلالي بدون دمج تلقائي للبلاغات.
- **تحليل صور مساعد + رفع آمن** خارج المجلد العام مع التحقق الفعلي من الملف بـ Pillow.
- **RAG موثّق** بيجاوب أسئلة المنصة من وثائق المشروع مع ذكر المصدر.
- **واجهة HTML/CSS/JS متحركة وتفاعلية** متصلة حياً بكل الـ Endpoints.

لمزيد من التفاصيل بالعربية راجع: [`docs/PROJECT_GUIDE_AR.md`](docs/PROJECT_GUIDE_AR.md) • [`docs/RFC-001.md`](docs/RFC-001.md) • [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md).

---

## 🗺 Supported Hazard Categories

`pothole` • `damaged_road_surface` • `damaged_sidewalk` • `blocked_sidewalk` • `damaged_traffic_sign` • `broken_streetlight` • `fallen_utility_pole` • `exposed_cable_or_utility` • `road_obstruction` • `flooding_or_water_accumulation` • `other`

---

## 📌 Roadmap

- [ ] Authorized integrations with municipal/government partner APIs
- [ ] Real-time notifications (push / email / SMS) on report status changes
- [ ] Fine-tuned local Egyptian road-imagery vision model (subject to data rights)
- [ ] Arabic voice-to-report input & offline draft syncing
- [ ] Automated face & license-plate blurring before public display
- [ ] Documented 100–200 sample human-reviewed evaluation benchmark

---

<div align="center">

Built with ❤️ using **Python • FastAPI • Pydantic v2 • SQLAlchemy 2.0 • HTML/CSS/JS**  
*Independent MVP prototype — designed around RFC-001 safety, transparency, and human-in-the-loop principles.*

</div>
