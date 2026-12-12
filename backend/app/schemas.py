"""Pydantic v2 request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RoleType = Literal["admin", "agent", "viewer"]
CategoryType = Literal["clinic", "commerce", "policy", "booking"]
BookingStatusType = Literal["pending", "confirmed", "cancelled"]
ModelNameType = Literal[
    "gpt-4o-mini",
    "gemini-2.5-flash",
    "claude-3.5-haiku",
    "ollama-qwen2.5-local",
]


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    database: str
    kb_documents: int
    daily_budget_usd: float


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: RoleType
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserResponse


class KnowledgeDocCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    category: CategoryType = "clinic"
    language: Literal["ar", "en", "bilingual"] = "bilingual"
    content: str = Field(..., min_length=10, max_length=8000)
    tags: str = Field(default="", max_length=255)


class KnowledgeDocResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    language: str
    content: str
    tags: str
    is_active: bool
    created_by: str
    created_at: datetime


class CitationItem(BaseModel):
    doc_id: int
    citation_tag: str
    title: str
    category: str
    score: float
    excerpt: str


class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1500)
    top_k: int = Field(default=3, ge=1, le=8)
    model_name: ModelNameType = "gpt-4o-mini"
    allow_local_fallback: bool = True
    channel: Literal["whatsapp", "web", "n8n"] = "whatsapp"


class RAGQueryResponse(BaseModel):
    request_id: str
    query: str
    language: Literal["ar", "en"]
    answer: str
    grounded: bool
    refusal_reason: str | None = None
    faithfulness_score: float
    booking_intent: bool
    suggested_service: str | None = None
    citations: list[CitationItem]
    model_used: str
    fallback_triggered: bool = False
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_usd: float
    latency_ms: float


class BookingCreate(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=255)
    customer_phone: str = Field(..., min_length=6, max_length=64)
    service_name: str = Field(..., min_length=2, max_length=255)
    preferred_date: str = Field(..., min_length=4, max_length=32)
    preferred_time: str = Field(..., min_length=2, max_length=32)
    channel: Literal["whatsapp", "web", "n8n"] = "whatsapp"
    notes: str = Field(default="", max_length=1000)


class BookingStatusUpdate(BaseModel):
    status: BookingStatusType
    notes: str | None = None


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_code: str
    customer_name: str
    customer_phone: str
    service_name: str
    preferred_date: str
    preferred_time: str
    channel: str
    status: str
    notes: str
    created_at: datetime


class ModelCostSummary(BaseModel):
    model_name: str
    requests: int
    total_tokens: int
    total_cost_usd: float
    avg_latency_ms: float


class CostMetricsResponse(BaseModel):
    daily_budget_usd: float
    today_spend_usd: float
    remaining_budget_usd: float
    budget_utilization_pct: float
    total_requests: int
    grounded_rate_pct: float
    avg_faithfulness_score: float
    by_model: list[ModelCostSummary]
    recent_logs: list[dict]


class WhatsAppWebhookRequest(BaseModel):
    from_phone: str = Field(..., min_length=6, max_length=64)
    sender_name: str = Field(default="WhatsApp Customer", max_length=255)
    message: str = Field(..., min_length=1, max_length=2000)
    preferred_date: str | None = None
    preferred_time: str | None = None
    model_name: ModelNameType = "gpt-4o-mini"


class WhatsAppWebhookResponse(BaseModel):
    status: str
    reply_text: str
    grounded: bool
    booking_intent: bool
    booking_created: BookingResponse | None = None
    citations: list[CitationItem]
    cost_usd: float
    request_id: str
