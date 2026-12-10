
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.agents.models import Agent
from app.modules.authority.models import Authority
from app.modules.authority.permissions import AuthorityPermission
from app.modules.authority.amendments import AuthorityAmendment
from app.modules.audit.models import AuditEvent
from app.modules.users.models import User


@dataclass(frozen=True)
class AmendmentResult:
    success: bool
    reason_code: str
    reason_detail: str
    amendment_id: Any = None
    authority_id: Any = None


ALLOWED_PERMISSION_PAIRS = {
    "case:read": "CASE",
    "order:read": "ORDER",
    "refund:request": "ORDER",
    "refund:execute": "ORDER",
}

APPROVAL_ROLES = {
    "ORG_ADMIN",
    "SUPPORT_MANAGER",
}


def _transaction(db: Session):
    if db.in_transaction():
        return db.begin_nested()
    return db.begin()


def _is_aware(value: datetime) -> bool:
    return (
        isinstance(value, datetime)
        and value.tzinfo is not None
        and value.utcoffset() is not None
    )


def _validate_requested_scope(
    permissions: list[dict],
    expires_at: datetime,
    now: datetime,
):
    if not isinstance(permissions, list) or not permissions:
        return "EMPTY_AMENDMENT_SCOPE"

    if (
        not _is_aware(expires_at)
        or not _is_aware(now)
        or expires_at <= now
    ):
        return "INVALID_AMENDMENT_EXPIRY"

    for permission in permissions:
        if not isinstance(permission, dict):
            return "INVALID_PERMISSION_FORMAT"

        action = permission.get("action")
        resource_type = permission.get("resource_type")
        resource_id = permission.get("resource_id")
        constraints = permission.get("constraints", {})

        if ALLOWED_PERMISSION_PAIRS.get(action) != resource_type:
            return "INVALID_PERMISSION_SCOPE"

        if resource_id is not None and (
            not isinstance(resource_id, str)
            or not resource_id.strip()
        ):
            return "INVALID_RESOURCE_ID"

        if not isinstance(constraints, dict):
            return "INVALID_CONSTRAINT_FORMAT"

        if "delegable" in constraints:
            return "DELEGATION_RIGHT_NOT_ALLOWED"

        if "max_amount_minor" in constraints:
            amount = constraints["max_amount_minor"]

            if (
                not isinstance(amount, int)
                or isinstance(amount, bool)
                or amount < 0
            ):
                return "INVALID_AMOUNT_CONSTRAINT"

    return None


def _root_validity_error(root: Authority, now: datetime):
    if (
        not _is_aware(root.valid_from)
        or not _is_aware(root.expires_at)
        or not _is_aware(now)
        or now < root.valid_from
        or now >= root.expires_at
    ):
        return "ROOT_AUTHORITY_OUTSIDE_VALIDITY"

    return None


def request_amendment(
    db: Session,
    organisation_id,
    root_authority_id,
    requesting_agent_id,
    requested_permissions: list[dict],
    requested_expiry: datetime,
    reason: str,
    now: datetime | None = None,
) -> AmendmentResult:
    """
    Create a pending authority amendment request.

    This function does not grant authority.
    """

    now = now or datetime.now(timezone.utc)

    if not _is_aware(now):
        return AmendmentResult(
            False,
            "INVALID_CURRENT_TIME",
            "Current time must include timezone information.",
        )

    if not isinstance(reason, str) or not reason.strip():
        return AmendmentResult(
            False,
            "INVALID_REASON",
            "An amendment request must include a reason.",
        )

    scope_error = _validate_requested_scope(
        requested_permissions,
        requested_expiry,
        now,
    )

    if scope_error:
        return AmendmentResult(
            False,
            scope_error,
            "The requested amendment scope or expiry is invalid.",
        )

    with _transaction(db):
        root = db.execute(
            select(Authority)
            .where(
                Authority.id == root_authority_id,
                Authority.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if root is None:
            return AmendmentResult(
                False,
                "ROOT_AUTHORITY_NOT_FOUND",
                "The root authority was not found.",
            )

        if (
            root.grant_type != "ROOT"
            or root.root_authority_id is not None
            or root.source_amendment_id is not None
        ):
            return AmendmentResult(
                False,
                "INVALID_ROOT_AUTHORITY",
                "Amendment requests must reference a genuine root authority.",
            )

        if root.status != "ACTIVE":
            return AmendmentResult(
                False,
                "ROOT_AUTHORITY_NOT_ACTIVE",
                "The root authority is not active.",
            )

        validity_error = _root_validity_error(root, now)

        if validity_error:
            return AmendmentResult(
                False,
                validity_error,
                "The root authority is outside its validity period.",
            )

        if requested_expiry > root.expires_at:
            return AmendmentResult(
                False,
                "EXPIRY_EXCEEDS_ROOT",
                "An amendment cannot outlive its root authority.",
            )

        requester = db.execute(
            select(Agent)
            .where(
                Agent.id == requesting_agent_id,
                Agent.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if requester is None:
            return AmendmentResult(
                False,
                "REQUESTER_NOT_FOUND",
                "Requesting agent was not found.",
            )

        if requester.status != "ACTIVE":
            return AmendmentResult(
                False,
                "REQUESTER_NOT_ACTIVE",
                "Requesting agent is not active.",
            )

        amendment = AuthorityAmendment(
            id=uuid4(),
            organisation_id=organisation_id,
            root_authority_id=root.id,
            requesting_agent_id=requesting_agent_id,
            requested_scope={
                "permissions": requested_permissions,
                "expires_at": requested_expiry.isoformat(),
            },
            reason=reason.strip(),
            status="PENDING",
            reviewed_by_user_id=None,
            reviewed_at=None,
        )

        db.add(amendment)
        db.flush()

        db.add(
            AuditEvent(
                id=uuid4(),
                organisation_id=organisation_id,
                actor_type="AGENT",
                actor_user_id=None,
                actor_agent_id=requesting_agent_id,
                event_type="AUTHORITY_AMENDMENT_REQUESTED",
                entity_type="AUTHORITY_AMENDMENT",
                entity_id=str(amendment.id),
                details={
                    "root_authority_id": str(root.id),
                    "reason": reason.strip(),
                    "requested_permissions": requested_permissions,
                    "requested_expiry": requested_expiry.isoformat(),
                },
                occurred_at=now,
            )
        )

        db.flush()

        return AmendmentResult(
            True,
            "AMENDMENT_REQUESTED",
            "Amendment request was saved for human review.",
            amendment_id=amendment.id,
        )


def review_amendment(
    db: Session,
    organisation_id,
    amendment_id,
    reviewer_user_id,
    decision: str,
    now: datetime | None = None,
) -> AmendmentResult:
    """
    Approve or reject a pending amendment.

    Only active ORG_ADMIN and SUPPORT_MANAGER users may review.

    Approval creates an AMENDMENT authority and its permissions
    in the same transaction as the review and audit event.
    """

    now = now or datetime.now(timezone.utc)

    if not _is_aware(now):
        return AmendmentResult(
            False,
            "INVALID_CURRENT_TIME",
            "Current time must include timezone information.",
        )

    decision = decision.upper() if isinstance(decision, str) else ""

    if decision not in {"APPROVE", "REJECT"}:
        return AmendmentResult(
            False,
            "INVALID_REVIEW_DECISION",
            "Decision must be APPROVE or REJECT.",
        )

    with _transaction(db):
        amendment = db.execute(
            select(AuthorityAmendment)
            .where(
                AuthorityAmendment.id == amendment_id,
                AuthorityAmendment.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if amendment is None:
            return AmendmentResult(
                False,
                "AMENDMENT_NOT_FOUND",
                "Amendment request was not found.",
            )

        if amendment.status != "PENDING":
            return AmendmentResult(
                False,
                "AMENDMENT_ALREADY_REVIEWED",
                "Only pending amendments can be reviewed.",
            )

        reviewer = db.execute(
            select(User)
            .where(
                User.id == reviewer_user_id,
                User.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if reviewer is None:
            return AmendmentResult(
                False,
                "REVIEWER_NOT_FOUND",
                "Reviewer was not found in this organisation.",
            )

        if reviewer.status != "ACTIVE":
            return AmendmentResult(
                False,
                "REVIEWER_NOT_ACTIVE",
                "Reviewer account is not active.",
            )

        if reviewer.role not in APPROVAL_ROLES:
            return AmendmentResult(
                False,
                "REVIEWER_NOT_AUTHORIZED",
                "This user role cannot approve or reject authority amendments.",
            )

        root = db.execute(
            select(Authority)
            .where(
                Authority.id == amendment.root_authority_id,
                Authority.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if root is None:
            return AmendmentResult(
                False,
                "ROOT_AUTHORITY_NOT_FOUND",
                "Original root authority was not found.",
            )

        if (
            root.grant_type != "ROOT"
            or root.root_authority_id is not None
            or root.source_amendment_id is not None
        ):
            return AmendmentResult(
                False,
                "INVALID_ROOT_AUTHORITY",
                "Amendment does not reference a valid root authority.",
            )

        if root.status != "ACTIVE":
            return AmendmentResult(
                False,
                "ROOT_AUTHORITY_NOT_ACTIVE",
                "Cannot review an amendment against an inactive root.",
            )

        validity_error = _root_validity_error(root, now)

        if validity_error:
            return AmendmentResult(
                False,
                validity_error,
                "Root authority is outside its validity period.",
            )

        permissions = None
        requested_expiry = None

        # Validate everything before changing the amendment's status.
        if decision == "APPROVE":
            scope = amendment.requested_scope

            if not isinstance(scope, dict):
                return AmendmentResult(
                    False,
                    "INVALID_STORED_SCOPE",
                    "Stored amendment scope is invalid.",
                )

            permissions = scope.get("permissions")
            expiry_value = scope.get("expires_at")

            if not isinstance(expiry_value, str):
                return AmendmentResult(
                    False,
                    "INVALID_STORED_EXPIRY",
                    "Stored amendment expiry is invalid.",
                )

            try:
                requested_expiry = datetime.fromisoformat(expiry_value)
            except ValueError:
                return AmendmentResult(
                    False,
                    "INVALID_STORED_EXPIRY",
                    "Stored amendment expiry cannot be parsed.",
                )

            scope_error = _validate_requested_scope(
                permissions,
                requested_expiry,
                now,
            )

            if scope_error:
                return AmendmentResult(
                    False,
                    scope_error,
                    "Stored amendment scope failed validation.",
                )

            if requested_expiry > root.expires_at:
                return AmendmentResult(
                    False,
                    "EXPIRY_EXCEEDS_ROOT",
                    "Amendment authority cannot outlive its root.",
                )

        # All checks have passed. Now mutate the review record.
        amendment.status = (
            "APPROVED" if decision == "APPROVE" else "REJECTED"
        )
        amendment.reviewed_by_user_id = reviewer_user_id
        amendment.reviewed_at = now

        child_authority = None

        if decision == "APPROVE":
            child_authority = Authority(
                id=uuid4(),
                organisation_id=organisation_id,
                granted_to_agent_id=amendment.requesting_agent_id,
                root_authority_id=root.id,
                source_amendment_id=amendment.id,
                grant_type="AMENDMENT",
                status="ACTIVE",
                root_epoch=root.root_epoch,
                valid_from=now,
                expires_at=requested_expiry,
            )

            db.add(child_authority)
            db.flush()

            for requested in permissions:
                db.add(
                    AuthorityPermission(
                        id=uuid4(),
                        authority_id=child_authority.id,
                        organisation_id=organisation_id,
                        action=requested["action"],
                        resource_type=requested["resource_type"],
                        resource_id=requested.get("resource_id"),
                        constraints=dict(
                            requested.get("constraints") or {}
                        ),
                    )
                )

        event_type = (
            "AUTHORITY_AMENDMENT_APPROVED"
            if decision == "APPROVE"
            else "AUTHORITY_AMENDMENT_REJECTED"
        )

        db.add(
            AuditEvent(
                id=uuid4(),
                organisation_id=organisation_id,
                actor_type="HUMAN",
                actor_user_id=reviewer_user_id,
                actor_agent_id=None,
                event_type=event_type,
                entity_type="AUTHORITY_AMENDMENT",
                entity_id=str(amendment.id),
                details={
                    "decision": decision,
                    "reviewer_role": reviewer.role,
                    "root_authority_id": str(root.id),
                    "created_authority_id": (
                        str(child_authority.id)
                        if child_authority is not None
                        else None
                    ),
                },
                occurred_at=now,
            )
        )

        db.flush()

        if decision == "REJECT":
            return AmendmentResult(
                True,
                "AMENDMENT_REJECTED",
                "Amendment request was rejected.",
                amendment_id=amendment.id,
            )

        return AmendmentResult(
            True,
            "AMENDMENT_APPROVED",
            "Amendment approved and restricted authority created.",
            amendment_id=amendment.id,
            authority_id=child_authority.id,
        )
