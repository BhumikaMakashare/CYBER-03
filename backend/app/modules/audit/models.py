
import uuid

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

    __table_args__ = (
        ForeignKeyConstraint(
            ["actor_user_id", "organisation_id"],
            ["users.id", "users.organisation_id"],
            name="fk_audit_events_user_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["actor_agent_id", "organisation_id"],
            ["agents.id", "agents.organisation_id"],
            name="fk_audit_events_agent_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "actor_type IN ('HUMAN', 'AGENT', 'SYSTEM')",
            name="valid_audit_actor_type",
        ),
        CheckConstraint(
            """
            (
                actor_type = 'HUMAN'
                AND actor_user_id IS NOT NULL
                AND actor_agent_id IS NULL
            )
            OR
            (
                actor_type = 'AGENT'
                AND actor_agent_id IS NOT NULL
                AND actor_user_id IS NULL
            )
            OR
            (
                actor_type = 'SYSTEM'
                AND actor_user_id IS NULL
                AND actor_agent_id IS NULL
            )
            """,
            name="valid_audit_actor_reference",
        ),
        Index(
            "ix_audit_events_org_occurred",
            "organisation_id",
            "occurred_at",
        ),
        Index(
            "ix_audit_events_entity",
            "organisation_id",
            "entity_type",
            "entity_id",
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

    actor_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    actor_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    entity_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    entity_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
