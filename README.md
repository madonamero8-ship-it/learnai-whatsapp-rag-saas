# Learn AI Academy — Smart Clinic & Commerce WhatsApp AI + Grounded RAG + Booking SaaS

[![CI — Pytest, Alembic, RAG Eval & Lint](https://github.com/madonamero8-ship-it/learnai-whatsapp-rag-saas/actions/workflows/ci.yml/badge.svg)](https://github.com/madonamero8-ship-it/learnai-whatsapp-rag-saas/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-1BD979.svg)](LICENSE)
[![Live Demo](https://img.shields.io/badge/Cloudflare%20Workers-LIVE%20DEMO-2FCEEC.svg)](https://rag-whatsapp-saas-demo.madonamero8.workers.dev)

**النظام المرجعي التجاري لبناء مساعد واتساب ذكي للعيادات والمتاجر الإلكترونية بالبحث الموثّق (Grounded RAG)، ومنع الهلوسة، ونظام الصلاحيات (RBAC)، ومراقبة تكاليف الذكاء الاصطناعي (FinOps)، وأتمتة الحجوزات عبر n8n.**

Built by **Learn AI Academy — Eng. Ibrahim Elghazaly**  
🌐 Platform: [tantajobs.com](https://tantajobs.com) | 📱 WhatsApp: [+20 109 803 0332](https://wa.me/201098030332) | 🚀 Live Demo: [rag-whatsapp-saas-demo.madonamero8.workers.dev](https://rag-whatsapp-saas-demo.madonamero8.workers.dev)

---

## System Architecture / معمارية النظام

```mermaid
flowchart LR
    WA["WhatsApp Customer (AR / EN)"] --> N8N["n8n Workflow Orchestrator\n(Retry + Error Handler)"]
    WEB["Interactive SaaS Command Center\n(Cloudflare Workers Edge)"] --> API["FastAPI REST Backend\n(JWT + Strict RBAC)"]
    N8N -->|X-Webhook-Secret / Bearer JWT| API
    API --> RAG["Bilingual Grounded RAG Engine\n(Arabic Normalizer + BM25 + Trigrams)"]
    RAG --> GUARD["Hallucination Guard\n(Faithful Abstention + [doc#id] Citations)"]
    RAG --> FINOPS["AI FinOps Budget Controller\n(Daily USD Cap + Local Ollama Fallback)"]
    API --> DB[("SQLAlchemy 2.x + Alembic\nUsers / KB / Bookings / AICostLogs")]
    N8N -->|Booking Intent Confirmed| CRM["POST /bookings -> Confirmation Code"]
```

---

## Core Engineering Capabilities / المزايا الهندسية الأساسية

1. **Bilingual Arabic & English Grounded RAG (`backend/app/rag_engine.py`)**
   - Arabic orthographic normalization (diacritics/tatweel removal, Alef/Teh-Marbuta/Alef-Maksura unification, light stemming) + BM25 + character 3-gram recall.
   - Explicit `[doc#id]` source citations on every grounded claim.
   - **Hallucination Guard:** Faithfully refuses out-of-scope questions without fabricating citations.
2. **Production Authentication & Strict RBAC (`backend/app/auth.py`)**
   - Salted `PBKDF2-HMAC-SHA256` password hashing + RFC-7519 `HS256` JWT tokens.
   - Role-enforced dependencies (`admin`, `agent`, `viewer`): `viewer` receives `403 Forbidden` on write endpoints; `delete` is restricted to `admin`.
3. **AI FinOps Cost & Daily USD Budget Guard**
   - Tracks per-request prompt/completion tokens, USD cost, latency, and faithfulness score in `ai_cost_logs`.
   - Enforces `DAILY_USD_BUDGET` with automatic zero-cost fallback to `ollama-qwen2.5-local` or strict `429 Too Many Requests`.
4. **Database Migrations (`backend/alembic/`)**
   - Real SQLAlchemy 2.x ORM models (`User`, `KnowledgeDoc`, `Booking`, `AICostLog`) with verified `alembic upgrade head` and `alembic downgrade base` migration (`0001_initial_schema.py`).
5. **Automated RAG Evaluation Harness (`backend/evals/rag_eval.py`)**
   - 8-case bilingual test harness validating Arabic/English retrieval, citation formatting, booking intent detection, and out-of-scope hallucination refusal (**8/8 PASS — 100%**).
6. **Ready-to-Import n8n Workflow & Postman Collection**
   - `n8n/whatsapp_booking_workflow.json`: Credential-safe (no hardcoded secrets), schema validation (`400`), 3x retries, and structured `429`/`502` error responses.
   - `postman/LearnAI_WhatsApp_RAG_SaaS.postman_collection.json`: 11 automated API & RBAC test requests.

---

## API Reference / واجهة البرمجة (FastAPI + OpenAPI)

| Method | Endpoint | Roles / Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/health` | Public | Service health, DB check, active KB count & budget cap |
| `POST` | `/auth/login` | Public | Verify credentials and issue HS256 Bearer JWT |
| `GET` | `/auth/me` | `admin`, `agent`, `viewer` | Inspect authenticated user profile & role |
| `GET` | `/docs-kb` | `admin`, `agent`, `viewer` | List active Knowledge Base documents (optional `category`) |
| `POST` | `/docs-kb` | `admin`, `agent` | Add & immediately index a new KB document (`viewer` -> `403`) |
| `DELETE` | `/docs-kb/{doc_id}` | `admin` | Soft-delete a KB document (`agent`/`viewer` -> `403`) |
| `POST` | `/rag/query` | `admin`, `agent`, `viewer` | Grounded bilingual RAG query with `[doc#id]` citations & FinOps logging |
| `GET` | `/bookings` | `admin`, `agent`, `viewer` | List bookings (filterable by `status`) |
| `POST` | `/bookings` | `admin`, `agent` | Create a new appointment booking (`BKG-XXXXXX`) |
| `PATCH` | `/bookings/{id}` | `admin`, `agent` | Confirm or cancel a booking |
| `GET` | `/metrics/costs` | `admin`, `agent`, `viewer` | Daily USD budget utilization, model cost breakdown & logs |
| `POST` | `/webhooks/n8n/whatsapp` | `X-Webhook-Secret` | Inbound n8n WhatsApp automation with RAG + automatic booking |

---

## Quickstart / التشغيل السريع

### 1. Local Python Backend (FastAPI + Alembic + Pytest)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt

# Apply database migrations
cd backend && alembic upgrade head

# Start FastAPI server (Swagger UI at http://localhost:8000/docs)
uvicorn app.main:app --reload --port 8000
```

**Seeded Demo Accounts (Development Only):**
- **Admin:** `admin@learnai.academy` / `AdminPassword123!`
- **Agent:** `agent@learnai.academy` / `AgentPassword123!`
- **Viewer:** `viewer@learnai.academy` / `ViewerPassword123!`

### 2. Run Automated Tests, Evals & Linter

```bash
# Run full pytest suite (API, Auth, RBAC, RAG, FinOps, n8n, Eval, Alembic)
pytest -v backend/tests/test_api.py

# Run 8-case bilingual RAG evaluation harness
python backend/evals/rag_eval.py

# Lint codebase with Ruff
ruff check backend/
```

### 3. Docker Compose (API + Optional n8n)

```bash
# Backend only
docker compose up --build

# Backend + local n8n orchestrator (http://localhost:5678)
docker compose --profile automation up --build
```

### 4. Deploy Interactive Web Command Center to Cloudflare Workers

```bash
npx wrangler deploy --dry-run
npx wrangler deploy
```

---

## Verification Summary / نتائج الاختبارات

- **Pytest Suite:** `13 / 13 PASSED (100%)` covering Auth/JWT, RBAC (`403 Forbidden`), Live KB CRUD, Arabic & English Grounded RAG, Hallucination Refusal, FinOps Daily Budget Cap (`429` & `$0.00` Local Ollama Fallback), Bookings CRM, n8n Webhook Auto-Booking, 8-Case RAG Eval, and Alembic `upgrade head` / `downgrade base`.
- **RAG Quality Eval Harness:** `8 / 8 PASSED (100.0%)` | `Avg Faithfulness: 0.985`.
- **Code Quality:** `ruff check backend/` — `0 errors`.
- **Cloudflare Workers Edge Live URL:** `https://rag-whatsapp-saas-demo.madonamero8.workers.dev` (with `/api/health` structured observability logs & traces enabled).

---

## Learn AI Academy — Official Links

- **Academy Website:** [https://tantajobs.com](https://tantajobs.com)
- **Lead Instructor / Architect:** Eng. Ibrahim Elghazaly
- **WhatsApp:** [+20 109 803 0332](https://wa.me/201098030332)
- **License:** MIT License ([LICENSE](LICENSE))
