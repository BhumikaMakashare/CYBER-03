
import uuid

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class AuthorityAmendment(Base):
    __tablename__ = "authority_amendments"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "organisation_id",
            "root_authority_id",
            name="uq_amendments_id_org_root",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="valid_amendment_status",
        ),
        CheckConstraint(
            """
            (
                status IN ('PENDING', 'CANCELLED')
                AND reviewed_by_user_id IS NULL
                AND reviewed_at IS NULL
            )
            OR
            (
                status IN ('APPROVED', 'REJECTED')
                AND reviewed_by_user_id IS NOT NULL
                AND reviewed_at IS NOT NULL
            )
            """,
            name="valid_amendment_review_state",
        ),
        CheckConstraint(
            "length(trim(reason)) > 0",
            name="nonempty_amendment_reason",
        ),
        ForeignKeyConstraint(
            ["root_authority_id", "organisation_id"],
            ["authorities.id", "authorities.organisation_id"],
            name="fk_amendments_root_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["requesting_agent_id", "organisation_id"],
            ["agents.id", "agents.organisation_id"],
            name="fk_amendments_agent_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["reviewed_by_user_id", "organisation_id"],
            ["users.id", "users.organisation_id"],
            name="fk_amendments_reviewer_organisation",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organisations.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    root_authority_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    requesting_agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    requested_scope: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
    )

    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
