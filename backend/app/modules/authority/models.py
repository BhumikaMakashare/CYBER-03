
import uuid

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class Authority(Base):
    __tablename__ = "authorities"

    __table_args__ = (
        UniqueConstraint(
            "id",
            "organisation_id",
            name="uq_authorities_id_organisation",
        ),
        UniqueConstraint(
            "id",
            "organisation_id",
            "granted_to_agent_id",
            name="uq_authorities_id_org_agent",
        ),
        UniqueConstraint(
            "id",
            "organisation_id",
            "root_authority_id",
            name="uq_authorities_id_org_root",
        ),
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
            "root_epoch >= 0",
            name="nonnegative_root_epoch",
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
        ForeignKeyConstraint(
            ["granted_to_agent_id", "organisation_id"],
            ["agents.id", "agents.organisation_id"],
            name="fk_authorities_agent_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["root_authority_id", "organisation_id"],
            ["authorities.id", "authorities.organisation_id"],
            name="fk_authorities_root_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            [
                "source_amendment_id",
                "organisation_id",
                "root_authority_id",
            ],
            [
                "authority_amendments.id",
                "authority_amendments.organisation_id",
                "authority_amendments.root_authority_id",
            ],
            name="fk_authorities_amendment_root_organisation",
            ondelete="RESTRICT",
            use_alter=True,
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
        nullable=False,
        index=True,
    )

    root_authority_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        nullable=True,
        index=True,
    )

    source_amendment_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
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

    # Increment this on root-authority revocation or other
    # root-level invalidation events.
    root_epoch: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
        server_default="0",
    )

    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
