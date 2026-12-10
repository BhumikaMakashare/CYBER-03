
import uuid

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ActionRequest(Base):
    __tablename__ = "action_requests"

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "idempotency_key",
            name="uq_action_requests_org_idempotency",
        ),
        UniqueConstraint(
            "id",
            "organisation_id",
            name="uq_action_requests_id_organisation",
        ),
        UniqueConstraint(
            "id",
            "organisation_id",
            "support_case_id",
            name="uq_action_requests_id_org_case",
        ),
        ForeignKeyConstraint(
            ["agent_id", "organisation_id"],
            ["agents.id", "agents.organisation_id"],
            name="fk_action_requests_agent_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["support_case_id", "organisation_id"],
            ["support_cases.id", "support_cases.organisation_id"],
            name="fk_action_requests_case_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "action_type IN ('case:read', 'order:read', "
            "'refund:request', 'refund:execute')",
            name="valid_action_type",
        ),
        CheckConstraint(
            "amount_minor IS NULL OR amount_minor >= 0",
            name="nonnegative_action_amount",
        ),
        CheckConstraint(
            "length(trim(idempotency_key)) > 0",
            name="nonempty_idempotency_key",
        ),
        Index(
            "ix_action_requests_org_created",
            "organisation_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organisations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    support_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    action_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    amount_minor: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    idempotency_key: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class AuthorizationDecision(Base):
    __tablename__ = "authorization_decisions"

    __table_args__ = (
        ForeignKeyConstraint(
            ["action_request_id", "organisation_id"],
            ["action_requests.id", "action_requests.organisation_id"],
            name="fk_authorization_decisions_request_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["authority_id", "organisation_id"],
            ["authorities.id", "authorities.organisation_id"],
            name="fk_authorization_decisions_authority_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "decision IN ('ALLOW', 'DENY', 'NEEDS_APPROVAL')",
            name="valid_authorization_decision",
        ),
        CheckConstraint(
            "root_epoch >= 0",
            name="nonnegative_root_epoch",
        ),
        Index(
            "ix_authorization_decisions_request_created",
            "action_request_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organisations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    action_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    authority_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        index=True,
    )

    decision: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    reason_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    reason_detail: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    root_epoch: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
