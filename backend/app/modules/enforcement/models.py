
import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PendingEffect(Base):
    __tablename__ = "pending_effects"

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "action_request_id",
            name="uq_pending_effects_org_action_request",
        ),
        ForeignKeyConstraint(
            ["action_request_id", "organisation_id"],
            ["action_requests.id", "action_requests.organisation_id"],
            name="fk_pending_effects_request_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('QUEUED', 'EXECUTING', 'COMPLETED', "
            "'BLOCKED', 'FAILED', 'UNKNOWN')",
            name="valid_pending_effect_status",
        ),
        CheckConstraint(
            """
            (status = 'COMPLETED' AND executed_at IS NOT NULL)
            OR
            (status != 'COMPLETED' AND executed_at IS NULL)
            """,
            name="valid_pending_effect_execution_time",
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

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="QUEUED",
        server_default="QUEUED",
    )

    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    executed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
