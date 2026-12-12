"""Comprehensive pytest suite covering Auth, RBAC, KB CRUD, RAG, FinOps, Bookings, n8n, Evals & Alembic."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth import create_access_token, hash_password, verify_password  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed_database  # noqa: E402
from evals.rag_eval import run_eval_suite  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_rag_saas.db"
    test_db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    monkeypatch.setenv("DAILY_USD_BUDGET", "5.00")
    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "test-n8n-secret")
    monkeypatch.setenv("AUTO_SEED", "false")

    engine = create_engine(test_db_url, connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        seed_database(db)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _login(client: TestClient, email: str, password: str) -> str:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["kb_documents"] >= 6


def test_password_hashing_and_jwt_tamper_rejection():
    hashed = hash_password("SuperSecure#2026")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("SuperSecure#2026", hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    token = create_access_token(
        user_id=1, email="admin@learnai.academy", role="admin", full_name="Admin"
    )
    assert len(token.split(".")) == 3


def test_auth_login_me_and_invalid_credentials(client: TestClient):
    bad = client.post(
        "/auth/login",
        json={"email": "admin@learnai.academy", "password": "WrongPassword999"},
    )
    assert bad.status_code == 401

    token = _login(client, "admin@learnai.academy", "AdminPassword123!")
    me = client.get("/auth/me", headers=_auth_headers(token))
    assert me.status_code == 200
    assert me.json()["role"] == "admin"
    assert me.json()["email"] == "admin@learnai.academy"


def test_unauthenticated_and_tampered_token_rejected(client: TestClient):
    no_auth = client.get("/docs-kb")
    assert no_auth.status_code == 401

    tampered = client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.signature"})
    assert tampered.status_code == 401


def test_rbac_enforcement_across_admin_agent_viewer(client: TestClient):
    viewer_token = _login(client, "viewer@learnai.academy", "ViewerPassword123!")
    agent_token = _login(client, "agent@learnai.academy", "AgentPassword123!")
    admin_token = _login(client, "admin@learnai.academy", "AdminPassword123!")

    # Viewer can read KB
    assert client.get("/docs-kb", headers=_auth_headers(viewer_token)).status_code == 200

    # Viewer CANNOT create KB doc -> 403 Forbidden
    create_payload = {
        "title": "سياسة العروض الموسمية",
        "category": "policy",
        "language": "ar",
        "tags": "عروض,خصم",
        "content": "خصم 20% على باقات تنظيف الأسنان عند الحجز المسبق عبر واتساب.",
    }
    viewer_create = client.post("/docs-kb", json=create_payload, headers=_auth_headers(viewer_token))
    assert viewer_create.status_code == 403
    assert "RBAC denied" in viewer_create.json()["detail"]

    # Agent CAN create KB doc -> 201 Created
    agent_create = client.post("/docs-kb", json=create_payload, headers=_auth_headers(agent_token))
    assert agent_create.status_code == 201
    doc_id = agent_create.json()["id"]

    # Agent CANNOT delete KB doc -> 403 Forbidden (admin-only)
    agent_delete = client.delete(f"/docs-kb/{doc_id}", headers=_auth_headers(agent_token))
    assert agent_delete.status_code == 403

    # Admin CAN delete KB doc -> 200 OK
    admin_delete = client.delete(f"/docs-kb/{doc_id}", headers=_auth_headers(admin_token))
    assert admin_delete.status_code == 200
    assert admin_delete.json()["deleted"] is True


def test_rag_arabic_grounded_citations_and_live_kb_update(client: TestClient):
    admin_token = _login(client, "admin@learnai.academy", "AdminPassword123!")

    # Query seeded Arabic dental pricing
    resp = client.post(
        "/rag/query",
        json={"query": "بكام تنظيف وتبييض الأسنان؟", "model_name": "gpt-4o-mini"},
        headers=_auth_headers(admin_token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["grounded"] is True
    assert data["language"] == "ar"
    assert len(data["citations"]) >= 1
    assert any(c["citation_tag"] in data["answer"] for c in data["citations"])
    assert data["cost_usd"] > 0

    # Add brand new KB doc and immediately retrieve it!
    new_doc = client.post(
        "/docs-kb",
        json={
            "title": "خدمة الزيارة المنزلية للتحاليل | Home Lab Visit",
            "category": "clinic",
            "language": "bilingual",
            "tags": "تحاليل,منزل,سحب عينة,home lab",
            "content": "نوفر خدمة سحب العينات المنزلية للتحاليل الطبية برسوم 90 ريال وتظهر النتائج خلال 12 ساعة عبر واتساب.",
        },
        headers=_auth_headers(admin_token),
    )
    assert new_doc.status_code == 201
    created_id = new_doc.json()["id"]

    live_q = client.post(
        "/rag/query",
        json={"query": "كم رسوم سحب العينات المنزلية للتحاليل؟", "model_name": "gemini-2.5-flash"},
        headers=_auth_headers(admin_token),
    )
    assert live_q.status_code == 200
    live_data = live_q.json()
    assert live_data["grounded"] is True
    assert f"[doc#{created_id}]" in live_data["answer"]


def test_rag_english_query_and_hallucination_guard(client: TestClient):
    viewer_token = _login(client, "viewer@learnai.academy", "ViewerPassword123!")

    en_ok = client.post(
        "/rag/query",
        json={"query": "How fast is express shipping and can I return unopened items?"},
        headers=_auth_headers(viewer_token),
    )
    assert en_ok.status_code == 200
    assert en_ok.json()["grounded"] is True
    assert en_ok.json()["language"] == "en"
    assert len(en_ok.json()["citations"]) >= 1

    # Out-of-scope question MUST be refused cleanly without fabricating citations
    refusal = client.post(
        "/rag/query",
        json={"query": "What will the stock price of quantum spacecraft be in 2040?"},
        headers=_auth_headers(viewer_token),
    )
    assert refusal.status_code == 200
    ref_data = refusal.json()
    assert ref_data["grounded"] is False
    assert ref_data["refusal_reason"] == "insufficient_kb_evidence"
    assert ref_data["citations"] == []


def test_finops_daily_budget_guard_and_local_fallback(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    admin_token = _login(client, "admin@learnai.academy", "AdminPassword123!")
    # Set ultra-tight budget of $0.00001 so the 2nd query triggers budget enforcement
    monkeypatch.setenv("DAILY_USD_BUDGET", "0.00001")

    first = client.post(
        "/rag/query",
        json={"query": "ما هي مواعيد العمل؟", "model_name": "gpt-4o-mini", "allow_local_fallback": False},
        headers=_auth_headers(admin_token),
    )
    assert first.status_code == 200

    # With allow_local_fallback=False -> 429 Too Many Requests
    blocked = client.post(
        "/rag/query",
        json={"query": "ما هي مواعيد العمل؟", "model_name": "gpt-4o-mini", "allow_local_fallback": False},
        headers=_auth_headers(admin_token),
    )
    assert blocked.status_code == 429

    # With allow_local_fallback=True -> seamlessly routes to $0.00 Ollama local model!
    fallback = client.post(
        "/rag/query",
        json={"query": "ما هي مواعيد العمل؟", "model_name": "gpt-4o-mini", "allow_local_fallback": True},
        headers=_auth_headers(admin_token),
    )
    assert fallback.status_code == 200
    fb_data = fallback.json()
    assert fb_data["fallback_triggered"] is True
    assert fb_data["model_used"] == "ollama-qwen2.5-local"
    assert fb_data["cost_usd"] == 0.0


def test_bookings_crud_and_rbac(client: TestClient):
    viewer_token = _login(client, "viewer@learnai.academy", "ViewerPassword123!")
    agent_token = _login(client, "agent@learnai.academy", "AgentPassword123!")

    booking_payload = {
        "customer_name": "Demo Customer A",
        "customer_phone": "+966555000111",
        "service_name": "تنظيف وتلميع الأسنان",
        "preferred_date": "2026-12-20",
        "preferred_time": "18:00",
        "channel": "whatsapp",
        "notes": "Booked via API test",
    }
    assert client.post("/bookings", json=booking_payload, headers=_auth_headers(viewer_token)).status_code == 403

    created = client.post("/bookings", json=booking_payload, headers=_auth_headers(agent_token))
    assert created.status_code == 201
    bkg = created.json()
    assert bkg["booking_code"].startswith("BKG-")
    assert bkg["status"] == "pending"

    updated = client.patch(
        f"/bookings/{bkg['id']}",
        json={"status": "confirmed", "notes": "Confirmed by support agent"},
        headers=_auth_headers(agent_token),
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "confirmed"

    listed = client.get("/bookings?status=confirmed", headers=_auth_headers(viewer_token))
    assert listed.status_code == 200
    assert any(item["booking_code"] == bkg["booking_code"] for item in listed.json())


def test_metrics_costs_endpoint(client: TestClient):
    admin_token = _login(client, "admin@learnai.academy", "AdminPassword123!")
    client.post(
        "/rag/query",
        json={"query": "هل تقبلون تأمين بوبا؟", "model_name": "gpt-4o-mini"},
        headers=_auth_headers(admin_token),
    )
    client.post(
        "/rag/query",
        json={"query": "ما هي سياسة الشحن؟", "model_name": "gemini-2.5-flash"},
        headers=_auth_headers(admin_token),
    )

    metrics = client.get("/metrics/costs", headers=_auth_headers(admin_token))
    assert metrics.status_code == 200
    data = metrics.json()
    assert data["total_requests"] == 2
    assert data["today_spend_usd"] > 0
    assert len(data["by_model"]) == 2
    assert len(data["recent_logs"]) == 2


def test_n8n_whatsapp_webhook_auth_and_auto_booking(client: TestClient):
    # Missing or wrong secret -> 401
    bad = client.post(
        "/webhooks/n8n/whatsapp",
        json={"from_phone": "+966501112222", "message": "أبي أحجز موعد تنظيف أسنان"},
        headers={"X-Webhook-Secret": "wrong-secret"},
    )
    assert bad.status_code == 401

    # Valid secret + booking intent + date/time -> grounded reply + auto-created confirmed booking
    ok = client.post(
        "/webhooks/n8n/whatsapp",
        json={
            "from_phone": "+966501112222",
            "sender_name": "WhatsApp Lead #99",
            "message": "أبي أحجز موعد تنظيف أسنان، كم السعر؟",
            "preferred_date": "2026-12-22",
            "preferred_time": "16:30",
        },
        headers={"X-Webhook-Secret": "test-n8n-secret"},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["status"] == "ok"
    assert data["grounded"] is True
    assert data["booking_intent"] is True
    assert data["booking_created"] is not None
    assert data["booking_created"]["booking_code"].startswith("BKG-")
    assert data["booking_created"]["booking_code"] in data["reply_text"]


def test_eight_case_bilingual_rag_eval_harness():
    report = run_eval_suite()
    assert report["total_cases"] == 8
    assert report["passed_cases"] == 8, f"Eval failures: {report}"
    assert report["pass_rate_pct"] == 100.0
    assert report["avg_faithfulness"] >= 0.85


def test_alembic_upgrade_and_downgrade_migration(tmp_path: Path):
    mig_db = tmp_path / "alembic_check.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{mig_db}"
    alembic_bin = Path(sys.executable).parent / "alembic"

    up = subprocess.run(
        [str(alembic_bin), "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert up.returncode == 0, f"alembic upgrade failed: {up.stderr}\n{up.stdout}"

    down = subprocess.run(
        [str(alembic_bin), "downgrade", "base"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert down.returncode == 0, f"alembic downgrade failed: {down.stderr}\n{down.stdout}"
