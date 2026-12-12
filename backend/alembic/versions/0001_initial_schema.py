"""Initial schema for users, knowledge_docs, bookings, and ai_cost_logs.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12 00:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False, server_default="viewer"),
        sa.Column("password_hash", sa.String(length=512), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "knowledge_docs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False, server_default="clinic"),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="bilingual"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tags", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.String(length=255), nullable=False, server_default="system"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_knowledge_docs_id", "knowledge_docs", ["id"])
    op.create_index("ix_knowledge_docs_title", "knowledge_docs", ["title"])
    op.create_index("ix_knowledge_docs_category", "knowledge_docs", ["category"])

    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("booking_code", sa.String(length=32), nullable=False),
        sa.Column("customer_name", sa.String(length=255), nullable=False),
        sa.Column("customer_phone", sa.String(length=64), nullable=False),
        sa.Column("service_name", sa.String(length=255), nullable=False),
        sa.Column("preferred_date", sa.String(length=32), nullable=False),
        sa.Column("preferred_time", sa.String(length=32), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False, server_default="whatsapp"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_bookings_id", "bookings", ["id"])
    op.create_index("ix_bookings_booking_code", "bookings", ["booking_code"], unique=True)
    op.create_index("ix_bookings_customer_phone", "bookings", ["customer_phone"])
    op.create_index("ix_bookings_status", "bookings", ["status"])

    op.create_table(
        "ai_cost_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("endpoint", sa.String(length=128), nullable=False),
        sa.Column("model_name", sa.String(length=64), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("faithfulness_score", sa.Float(), nullable=False, server_default="1"),
        sa.Column("grounded", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("user_role", sa.String(length=32), nullable=False, server_default="anonymous"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_cost_logs_id", "ai_cost_logs", ["id"])
    op.create_index("ix_ai_cost_logs_request_id", "ai_cost_logs", ["request_id"])
    op.create_index("ix_ai_cost_logs_model_name", "ai_cost_logs", ["model_name"])


def downgrade() -> None:
    op.drop_index("ix_ai_cost_logs_model_name", table_name="ai_cost_logs")
    op.drop_index("ix_ai_cost_logs_request_id", table_name="ai_cost_logs")
    op.drop_index("ix_ai_cost_logs_id", table_name="ai_cost_logs")
    op.drop_table("ai_cost_logs")

    op.drop_index("ix_bookings_status", table_name="bookings")
    op.drop_index("ix_bookings_customer_phone", table_name="bookings")
    op.drop_index("ix_bookings_booking_code", table_name="bookings")
    op.drop_index("ix_bookings_id", table_name="bookings")
    op.drop_table("bookings")

    op.drop_index("ix_knowledge_docs_category", table_name="knowledge_docs")
    op.drop_index("ix_knowledge_docs_title", table_name="knowledge_docs")
    op.drop_index("ix_knowledge_docs_id", table_name="knowledge_docs")
    op.drop_table("knowledge_docs")

    op.drop_index("ix_users_role", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
