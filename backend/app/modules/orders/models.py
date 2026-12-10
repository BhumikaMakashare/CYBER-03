
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class OrderRecord(Base):
    __tablename__ = "order_records"

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "order_reference",
            name="uq_order_records_org_reference",
        ),
        UniqueConstraint(
            "id",
            "organisation_id",
            name="uq_order_records_id_organisation",
        ),
        UniqueConstraint(
            "id",
            "organisation_id",
            "support_case_id",
            name="uq_order_records_id_org_case",
        ),
        ForeignKeyConstraint(
            ["support_case_id", "organisation_id"],
            ["support_cases.id", "support_cases.organisation_id"],
            name="fk_order_records_case_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "amount_minor >= 0",
            name="valid_amount",
        ),
        CheckConstraint(
            "length(currency) = 3 AND currency = upper(currency)",
            name="valid_currency",
        ),
        CheckConstraint(
            "status IN ('PLACED', 'PAID', 'FULFILLED', 'CANCELLED', 'REFUNDED')",
            name="valid_status",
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

    support_case_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    order_reference: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    amount_minor: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PAID",
        server_default="PAID",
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
