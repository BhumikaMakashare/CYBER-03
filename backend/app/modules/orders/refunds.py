
import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RefundTransaction(Base):
    __tablename__ = "refund_transactions"

    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "action_request_id",
            name="uq_refund_transactions_org_action_request",
        ),
        ForeignKeyConstraint(
            ["order_id", "organisation_id", "support_case_id"],
            [
                "order_records.id",
                "order_records.organisation_id",
                "order_records.support_case_id",
            ],
            name="fk_refund_transactions_order_case_organisation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            [
                "action_request_id",
                "organisation_id",
                "support_case_id",
            ],
            [
                "action_requests.id",
                "action_requests.organisation_id",
                "action_requests.support_case_id",
            ],
            name="fk_refund_transactions_request_case_organisation",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "amount_minor > 0",
            name="positive_refund_amount",
        ),
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', "
            "'FAILED', 'BLOCKED')",
            name="valid_refund_transaction_status",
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

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    action_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    support_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        index=True,
    )

    amount_minor: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
