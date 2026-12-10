
import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    JSON,
    String,
)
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
            "resource_type IN ('CASE', 'ORDER')",
            name="valid_resource_type",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    authority_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("authorities.id", ondelete="RESTRICT"),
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

    constraints: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )
