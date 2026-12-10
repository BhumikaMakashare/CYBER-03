
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class Authority(Base):
    __tablename__ = "authorities"

    __table_args__ = (
        CheckConstraint(
            "grant_type IN ('ROOT', 'DELEGATED', 'AMENDMENT')",
            name="valid_grant_type",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'SUSPENDED', 'REVOKED', 'EXPIRED')",
            name="valid_status",
        ),
        CheckConstraint(
            "valid_from < expires_at",
            name="valid_period",
        ),
        CheckConstraint(
            """
            (grant_type = 'ROOT'
                AND root_authority_id IS NULL
                AND source_amendment_id IS NULL)
            OR
            (grant_type = 'DELEGATED'
                AND root_authority_id IS NOT NULL
                AND source_amendment_id IS NULL)
            OR
            (grant_type = 'AMENDMENT'
                AND root_authority_id IS NOT NULL
                AND source_amendment_id IS NOT NULL)
            """,
            name="valid_grant_origin",
        ),
        UniqueConstraint(
            "source_amendment_id",
            name="uq_authorities_source_amendment",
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

    granted_to_agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    root_authority_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("authorities.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    source_amendment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("authority_amendments.id", ondelete="RESTRICT"),
        nullable=True,
    )

    grant_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE",
    )

    valid_from: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    expires_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
