
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.authority.models import Authority
from app.modules.audit.models import AuditEvent
from app.modules.revocation.models import Revocation
from app.modules.users.models import User


APPROVAL_ROLES = {
    "ORG_ADMIN",
    "SUPPORT_MANAGER",
}


@dataclass(frozen=True)
class RevocationResult:
    success: bool
    reason_code: str
    reason_detail: str
    revocation_id: Any = None
    new_root_epoch: int | None = None


def _transaction(db: Session):
    if db.in_transaction():
        return db.begin_nested()
    return db.begin()


def revoke_root_authority(
    db: Session,
    organisation_id,
    root_authority_id,
    revoked_by_user_id,
    reason: str,
) -> RevocationResult:
    """
    Revoke a root authority.

    Incrementing root_epoch invalidates all derived authorities
    whose stored epoch no longer matches the root.
    """

    if not isinstance(reason, str) or not reason.strip():
        return RevocationResult(
            False,
            "INVALID_REASON",
            "A non-empty revocation reason is required.",
        )

    with _transaction(db):
        reviewer = db.execute(
            select(User)
            .where(
                User.id == revoked_by_user_id,
                User.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if reviewer is None:
            return RevocationResult(
                False,
                "REVIEWER_NOT_FOUND",
                "User was not found in this organisation.",
            )

        if reviewer.status != "ACTIVE":
            return RevocationResult(
                False,
                "REVIEWER_NOT_ACTIVE",
                "Only active users can revoke authority.",
            )

        if reviewer.role not in APPROVAL_ROLES:
            return RevocationResult(
                False,
                "REVIEWER_NOT_AUTHORIZED",
                "This user role cannot revoke authority.",
            )

        root = db.execute(
            select(Authority)
            .where(
                Authority.id == root_authority_id,
                Authority.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if root is None:
            return RevocationResult(
                False,
                "ROOT_AUTHORITY_NOT_FOUND",
                "Root authority was not found.",
            )

        if (
            root.grant_type != "ROOT"
            or root.root_authority_id is not None
            or root.source_amendment_id is not None
        ):
            return RevocationResult(
                False,
                "INVALID_ROOT_AUTHORITY",
                "Only a genuine root authority can be revoked.",
            )

        if root.status != "ACTIVE":
            return RevocationResult(
                False,
                "ROOT_AUTHORITY_NOT_ACTIVE",
                "Root authority is not active.",
            )

        # Increment the epoch while holding the root row lock.
        root.root_epoch += 1
        root.status = "REVOKED"

        revocation = Revocation(
            id=uuid4(),
            organisation_id=organisation_id,
            root_authority_id=root.id,
            revoked_by_user_id=revoked_by_user_id,
            reason=reason.strip(),
            revocation_epoch=root.root_epoch,
        )

        db.add(revocation)

        db.add(
            AuditEvent(
                id=uuid4(),
                organisation_id=organisation_id,
                actor_type="HUMAN",
                actor_user_id=revoked_by_user_id,
                actor_agent_id=None,
                event_type="ROOT_AUTHORITY_REVOKED",
                entity_type="AUTHORITY",
                entity_id=str(root.id),
                details={
                    "reason": reason.strip(),
                    "revocation_id": str(revocation.id),
                    "previous_epoch": root.root_epoch - 1,
                    "new_epoch": root.root_epoch,
                },
            )
        )

        db.flush()

        return RevocationResult(
            True,
            "ROOT_AUTHORITY_REVOKED",
            "Root authority successfully revoked.",
            revocation_id=revocation.id,
            new_root_epoch=root.root_epoch,
        )
