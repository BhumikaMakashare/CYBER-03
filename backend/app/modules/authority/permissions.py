
import uuid

from typing import Any

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class AuthorityPermission(Base):
    __tablename__ = "authority_permissions"

    __table_args__ = (
        CheckConstraint(
            "action IN ('case:read', 'order:read', "
            "'refund:request', 'refund:execute')",
            name="valid_action",
        ),
        CheckConstraint(
            """
            (
                action = 'case:read'
                AND resource_type = 'CASE'
            )
            OR
            (
                action IN ('order:read', 'refund:request', 'refund:execute')
                AND resource_type = 'ORDER'
            )
            """,
            name="valid_action_resource_pair",
        ),
        CheckConstraint(
            "resource_type IN ('CASE', 'ORDER')",
            name="valid_resource_type",
        ),
        ForeignKeyConstraint(
            ["authority_id", "organisation_id"],
            ["authorities.id", "authorities.organisation_id"],
            name="fk_authority_permissions_authority_organisation",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    authority_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    organisation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    action: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    resource_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    resource_id: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    constraints: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
