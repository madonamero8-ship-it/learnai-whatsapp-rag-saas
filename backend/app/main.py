"""FastAPI application entrypoint for Learn AI Academy WhatsApp RAG & Booking SaaS."""

from __future__ import annotations

import hmac
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, require_roles, verify_password
from app.config import get_settings
from app.database import Base, SessionLocal, engine, get_db
from app.models import AICostLog, Booking, KnowledgeDoc, User
from app.rag_engine import BudgetExceededError, DocRecord, run_grounded_rag
from app.schemas import (
    BookingCreate,
    BookingResponse,
    BookingStatusUpdate,
    CostMetricsResponse,
    HealthResponse,
    KnowledgeDocCreate,
    KnowledgeDocResponse,
    LoginRequest,
    ModelCostSummary,
    RAGQueryRequest,
    RAGQueryResponse,
    TokenResponse,
    UserResponse,
    WhatsAppWebhookRequest,
    WhatsAppWebhookResponse,
)
from app.seed import seed_database


def _today_spend_usd(db: Session) -> float:
    start_of_day = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    total = db.execute(
        select(func.coalesce(func.sum(AICostLog.cost_usd), 0.0)).where(
            AICostLog.created_at >= start_of_day
        )
    ).scalar_one()
    return float(total or 0.0)


def _generate_booking_code() -> str:
    return f"BKG-{uuid.uuid4().hex[:6].upper()}"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    if settings.auto_seed:
        with SessionLocal() as db:
            seed_database(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Production reference SaaS architecture by Learn AI Academy (Eng. Ibrahim Elghazaly): "
            "Bilingual Arabic/English Grounded RAG, Hallucination Guard, RBAC, AI Cost FinOps, "
            "Booking CRM, and n8n WhatsApp Webhook Integration."
        ),
        lifespan=lifespan,
    )

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    def health_check(db: Session = Depends(get_db)) -> HealthResponse:
        cfg = get_settings()
        doc_count = db.execute(
            select(func.count(KnowledgeDoc.id)).where(KnowledgeDoc.is_active.is_(True))
        ).scalar_one()
        return HealthResponse(
            status="ok",
            service=cfg.app_name,
            version=cfg.app_version,
            database="connected",
            kb_documents=int(doc_count or 0),
            daily_budget_usd=cfg.daily_usd_budget,
        )

    @app.post("/auth/login", response_model=TokenResponse, tags=["Auth & RBAC"])
    def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
        cfg = get_settings()
        user = db.execute(
            select(User).where(User.email == payload.email.strip().lower())
        ).scalar_one_or_none()
        if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        token = create_access_token(
            user_id=user.id,
            email=user.email,
            role=user.role,
            full_name=user.full_name,
        )
        return TokenResponse(
            access_token=token,
            expires_in_minutes=cfg.jwt_expire_minutes,
            user=UserResponse.model_validate(user),
        )

    @app.get("/auth/me", response_model=UserResponse, tags=["Auth & RBAC"])
    def auth_me(current_user: User = Depends(get_current_user)) -> UserResponse:
        return UserResponse.model_validate(current_user)

    @app.get("/docs-kb", response_model=list[KnowledgeDocResponse], tags=["Knowledge Base"])
    def list_kb_docs(
        category: str | None = Query(default=None),
        _current_user: User = Depends(require_roles("admin", "agent", "viewer")),
        db: Session = Depends(get_db),
    ) -> list[KnowledgeDocResponse]:
        stmt = select(KnowledgeDoc).where(KnowledgeDoc.is_active.is_(True)).order_by(KnowledgeDoc.id.asc())
        if category:
            stmt = stmt.where(KnowledgeDoc.category == category)
        docs = db.execute(stmt).scalars().all()
        return [KnowledgeDocResponse.model_validate(d) for d in docs]

    @app.post(
        "/docs-kb",
        response_model=KnowledgeDocResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Knowledge Base"],
    )
    def create_kb_doc(
        payload: KnowledgeDocCreate,
        current_user: User = Depends(require_roles("admin", "agent")),
        db: Session = Depends(get_db),
    ) -> KnowledgeDocResponse:
        doc = KnowledgeDoc(
            title=payload.title.strip(),
            category=payload.category,
            language=payload.language,
            content=payload.content.strip(),
            tags=payload.tags.strip(),
            is_active=True,
            created_by=current_user.email,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return KnowledgeDocResponse.model_validate(doc)

    @app.delete("/docs-kb/{doc_id}", status_code=status.HTTP_200_OK, tags=["Knowledge Base"])
    def delete_kb_doc(
        doc_id: int,
        _current_user: User = Depends(require_roles("admin")),
        db: Session = Depends(get_db),
    ) -> dict:
        doc = db.get(KnowledgeDoc, doc_id)
        if doc is None or not doc.is_active:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
        doc.is_active = False
        db.commit()
        return {"deleted": True, "doc_id": doc_id}

    @app.post("/rag/query", response_model=RAGQueryResponse, tags=["RAG Engine"])
    def rag_query(
        payload: RAGQueryRequest,
        current_user: User = Depends(require_roles("admin", "agent", "viewer")),
        db: Session = Depends(get_db),
    ) -> RAGQueryResponse:
        cfg = get_settings()
        active_docs = db.execute(
            select(KnowledgeDoc).where(KnowledgeDoc.is_active.is_(True)).order_by(KnowledgeDoc.id.asc())
        ).scalars().all()
        doc_records = [
            DocRecord(
                id=d.id,
                title=d.title,
                category=d.category,
                language=d.language,
                content=d.content,
                tags=d.tags,
            )
            for d in active_docs
        ]

        today_spend = _today_spend_usd(db)
        try:
            result = run_grounded_rag(
                query=payload.query,
                documents=doc_records,
                model_name=payload.model_name,
                top_k=payload.top_k,
                today_spend_usd=today_spend,
                daily_budget_usd=cfg.daily_usd_budget,
                allow_local_fallback=payload.allow_local_fallback,
            )
        except BudgetExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(exc),
            ) from exc

        db.add(
            AICostLog(
                request_id=result.request_id,
                endpoint="/rag/query",
                model_name=result.model_used,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                cost_usd=result.cost_usd,
                latency_ms=result.latency_ms,
                faithfulness_score=result.faithfulness_score,
                grounded=result.grounded,
                user_role=current_user.role,
            )
        )
        db.commit()

        return RAGQueryResponse(**result.__dict__)

    @app.get("/bookings", response_model=list[BookingResponse], tags=["Bookings CRM"])
    def list_bookings(
        status_filter: str | None = Query(default=None, alias="status"),
        _current_user: User = Depends(require_roles("admin", "agent", "viewer")),
        db: Session = Depends(get_db),
    ) -> list[BookingResponse]:
        stmt = select(Booking).order_by(Booking.id.desc())
        if status_filter:
            stmt = stmt.where(Booking.status == status_filter)
        rows = db.execute(stmt).scalars().all()
        return [BookingResponse.model_validate(r) for r in rows]

    @app.post(
        "/bookings",
        response_model=BookingResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Bookings CRM"],
    )
    def create_booking(
        payload: BookingCreate,
        _current_user: User = Depends(require_roles("admin", "agent")),
        db: Session = Depends(get_db),
    ) -> BookingResponse:
        booking = Booking(
            booking_code=_generate_booking_code(),
            customer_name=payload.customer_name.strip(),
            customer_phone=payload.customer_phone.strip(),
            service_name=payload.service_name.strip(),
            preferred_date=payload.preferred_date.strip(),
            preferred_time=payload.preferred_time.strip(),
            channel=payload.channel,
            status="pending",
            notes=payload.notes.strip(),
        )
        db.add(booking)
        db.commit()
        db.refresh(booking)
        return BookingResponse.model_validate(booking)

    @app.patch("/bookings/{booking_id}", response_model=BookingResponse, tags=["Bookings CRM"])
    def update_booking_status(
        booking_id: int,
        payload: BookingStatusUpdate,
        _current_user: User = Depends(require_roles("admin", "agent")),
        db: Session = Depends(get_db),
    ) -> BookingResponse:
        booking = db.get(Booking, booking_id)
        if booking is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        booking.status = payload.status
        if payload.notes is not None:
            booking.notes = payload.notes.strip()
        db.commit()
        db.refresh(booking)
        return BookingResponse.model_validate(booking)

    @app.get("/metrics/costs", response_model=CostMetricsResponse, tags=["FinOps & Observability"])
    def get_cost_metrics(
        _current_user: User = Depends(require_roles("admin", "agent", "viewer")),
        db: Session = Depends(get_db),
    ) -> CostMetricsResponse:
        cfg = get_settings()
        logs = db.execute(select(AICostLog).order_by(AICostLog.id.desc())).scalars().all()
        today_spend = _today_spend_usd(db)
        remaining = max(0.0, round(cfg.daily_usd_budget - today_spend, 6))
        utilization = round((today_spend / cfg.daily_usd_budget) * 100.0, 2) if cfg.daily_usd_budget > 0 else 0.0

        total_requests = len(logs)
        grounded_count = sum(1 for log in logs if log.grounded)
        grounded_rate = round((grounded_count / total_requests) * 100.0, 2) if total_requests else 100.0
        avg_faith = (
            round(sum(log.faithfulness_score for log in logs) / total_requests, 3)
            if total_requests
            else 1.0
        )

        grouped: dict[str, dict] = {}
        for log in logs:
            bucket = grouped.setdefault(
                log.model_name,
                {"requests": 0, "tokens": 0, "cost": 0.0, "latency_sum": 0.0},
            )
            bucket["requests"] += 1
            bucket["tokens"] += log.total_tokens
            bucket["cost"] += log.cost_usd
            bucket["latency_sum"] += log.latency_ms

        by_model = [
            ModelCostSummary(
                model_name=model,
                requests=vals["requests"],
                total_tokens=vals["tokens"],
                total_cost_usd=round(vals["cost"], 6),
                avg_latency_ms=round(vals["latency_sum"] / vals["requests"], 2),
            )
            for model, vals in sorted(grouped.items())
        ]

        recent_logs = [
            {
                "request_id": log.request_id,
                "endpoint": log.endpoint,
                "model_name": log.model_name,
                "total_tokens": log.total_tokens,
                "cost_usd": log.cost_usd,
                "latency_ms": log.latency_ms,
                "faithfulness_score": log.faithfulness_score,
                "grounded": log.grounded,
                "user_role": log.user_role,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs[:15]
        ]

        return CostMetricsResponse(
            daily_budget_usd=cfg.daily_usd_budget,
            today_spend_usd=round(today_spend, 6),
            remaining_budget_usd=remaining,
            budget_utilization_pct=utilization,
            total_requests=total_requests,
            grounded_rate_pct=grounded_rate,
            avg_faithfulness_score=avg_faith,
            by_model=by_model,
            recent_logs=recent_logs,
        )

    @app.post(
        "/webhooks/n8n/whatsapp",
        response_model=WhatsAppWebhookResponse,
        tags=["n8n WhatsApp Automation"],
    )
    def n8n_whatsapp_webhook(
        payload: WhatsAppWebhookRequest,
        x_webhook_secret: str | None = Header(default=None, alias="X-Webhook-Secret"),
        db: Session = Depends(get_db),
    ) -> WhatsAppWebhookResponse:
        cfg = get_settings()
        if not x_webhook_secret or not hmac.compare_digest(x_webhook_secret, cfg.n8n_webhook_secret):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing X-Webhook-Secret header.",
            )

        active_docs = db.execute(
            select(KnowledgeDoc).where(KnowledgeDoc.is_active.is_(True)).order_by(KnowledgeDoc.id.asc())
        ).scalars().all()
        doc_records = [
            DocRecord(
                id=d.id,
                title=d.title,
                category=d.category,
                language=d.language,
                content=d.content,
                tags=d.tags,
            )
            for d in active_docs
        ]

        today_spend = _today_spend_usd(db)
        result = run_grounded_rag(
            query=payload.message,
            documents=doc_records,
            model_name=payload.model_name,
            top_k=3,
            today_spend_usd=today_spend,
            daily_budget_usd=cfg.daily_usd_budget,
            allow_local_fallback=True,
        )

        db.add(
            AICostLog(
                request_id=result.request_id,
                endpoint="/webhooks/n8n/whatsapp",
                model_name=result.model_used,
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                total_tokens=result.total_tokens,
                cost_usd=result.cost_usd,
                latency_ms=result.latency_ms,
                faithfulness_score=result.faithfulness_score,
                grounded=result.grounded,
                user_role="n8n_webhook",
            )
        )

        booking_resp: BookingResponse | None = None
        reply_text = result.answer

        if result.booking_intent and payload.preferred_date and payload.preferred_time:
            booking = Booking(
                booking_code=_generate_booking_code(),
                customer_name=payload.sender_name.strip() or "WhatsApp Customer",
                customer_phone=payload.from_phone.strip(),
                service_name=result.suggested_service or "General Consultation",
                preferred_date=payload.preferred_date.strip(),
                preferred_time=payload.preferred_time.strip(),
                channel="n8n",
                status="confirmed",
                notes=f"Auto-booked via n8n WhatsApp webhook ({result.request_id})",
            )
            db.add(booking)
            db.flush()
            booking_resp = BookingResponse.model_validate(booking)
            if result.language == "ar":
                reply_text = (
                    f"{result.answer}\n\n"
                    f"✅ تم تسجيل حجزك بنجاح!\n"
                    f"كود الحجز: {booking.booking_code} | الخدمة: {booking.service_name} | "
                    f"الموعد: {booking.preferred_date} الساعة {booking.preferred_time}"
                )
            else:
                reply_text = (
                    f"{result.answer}\n\n"
                    f"✅ Your appointment is confirmed!\n"
                    f"Code: {booking.booking_code} | Service: {booking.service_name} | "
                    f"Slot: {booking.preferred_date} at {booking.preferred_time}"
                )

        db.commit()

        return WhatsAppWebhookResponse(
            status="ok",
            reply_text=reply_text,
            grounded=result.grounded,
            booking_intent=result.booking_intent,
            booking_created=booking_resp,
            citations=result.citations,
            cost_usd=result.cost_usd,
            request_id=result.request_id,
        )

    return app


app = create_app()
