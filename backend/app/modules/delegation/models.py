
import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.base import Base


class Delegation(Base):
    __tablename__ = "delegations"

    __table_args__ = (
        UniqueConstraint(
            "child_authority_id",
            name="uq_delegations_child_authority_id",
        ),
        CheckConstraint(
            "delegator_agent_id != delegatee_agent_id",
            name="different_delegator_and_delegatee",
        ),
        ForeignKeyConstraint(
            [
                "parent_authority_id",
                "organisation_id",
                "delegator_agent_id",
            ],
            [
                "authorities.id",
                "authorities.organisation_id",
                "authorities.granted_to_agent_id",
            ],
            name="fk_delegations_parent_owner",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            [
                "child_authority_id",
                "organisation_id",
                "delegatee_agent_id",
            ],
            [
                "authorities.id",
                "authorities.organisation_id",
                "authorities.granted_to_agent_id",
            ],
            name="fk_delegations_child_owner",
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

    parent_authority_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    child_authority_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    delegator_agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )

    delegatee_agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
        index=True,
    )
