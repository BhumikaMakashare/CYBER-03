
import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Revocation(Base):
    __tablename__ = "revocations"

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "root_authority_id",
            name="uq_revocations_org_root_authority",
        ),
        ForeignKeyConstraint(
            ["root_authority_id", "organisation_id"],
            ["authorities.id", "authorities.organisation_id"],
            name="fk_revocations_root_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["revoked_by_user_id", "organisation_id"],
            ["users.id", "users.organisation_id"],
            name="fk_revocations_user_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "revocation_epoch > 0",
            name="positive_revocation_epoch",
        ),
        CheckConstraint(
            "length(trim(reason)) > 0",
            name="nonempty_revocation_reason",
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

    root_authority_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    revoked_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
    )

    reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    revocation_epoch: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
