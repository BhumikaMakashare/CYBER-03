
from contextlib import nullcontext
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
from app.modules.delegation.models import Delegation

from app.modules.delegation.service import (
    DelegationInput,
    validate_delegation,
)


@dataclass(frozen=True)
class DatabaseDelegationResult:
    success: bool
    reason_code: str
    reason_detail: str
    delegation_id: Any = None
    child_authority_id: Any = None


def create_delegation(
    db: Session,
    organisation_id,
    parent_authority_id,
    delegator_agent_id,
    delegatee_agent_id,
    requested_permissions: list[dict],
    requested_expiry: datetime,
    now: datetime | None = None,
) -> DatabaseDelegationResult:
    """
    Validate and persist a delegation using trusted database records.

    Creates the child authority, its permissions and the delegation
    relationship atomically.

    If the caller already has an active transaction, changes are
    protected by a savepoint and the caller controls the outer commit.

    If the session has no active transaction, this function manages
    its own transaction.
    """

    now = now or datetime.now(timezone.utc)

    transaction_context = (
        db.begin_nested()
        if db.in_transaction()
        else db.begin()
    )

    with transaction_context:

        # 1. Lock and load the parent authority.
        parent = db.execute(
            select(Authority)
            .where(
                Authority.id == parent_authority_id,
                Authority.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if parent is None:
            return DatabaseDelegationResult(
                False,
                "PARENT_NOT_FOUND",
                "Parent authority was not found.",
            )

        # 2. Lock and load both agents.
        delegator = db.execute(
            select(Agent)
            .where(
                Agent.id == delegator_agent_id,
                Agent.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        delegatee = db.execute(
            select(Agent)
            .where(
                Agent.id == delegatee_agent_id,
                Agent.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if delegator is None:
            return DatabaseDelegationResult(
                False,
                "DELEGATOR_NOT_FOUND",
                "Delegating agent was not found.",
            )

        if delegatee is None:
            return DatabaseDelegationResult(
                False,
                "DELEGATEE_NOT_FOUND",
                "Receiving agent was not found.",
            )

        # 3. Load actual parent permissions.
        parent_permissions = db.execute(
            select(AuthorityPermission)
            .where(
                AuthorityPermission.authority_id == parent.id,
                AuthorityPermission.organisation_id == organisation_id,
            )
        ).scalars().all()

        # 4. Load the original root authority.
        if parent.grant_type == "ROOT":
            root = parent
        else:
            root = db.execute(
                select(Authority)
                .where(
                    Authority.id == parent.root_authority_id,
                    Authority.organisation_id == organisation_id,
                )
                .with_for_update()
            ).scalar_one_or_none()

        # 5. Load source amendment if applicable.
        source_amendment = None

        if parent.grant_type == "AMENDMENT":
            source_amendment = db.execute(
                select(AuthorityAmendment)
                .where(
                    AuthorityAmendment.id == parent.source_amendment_id,
                    AuthorityAmendment.organisation_id == organisation_id,
                )
                .with_for_update()
            ).scalar_one_or_none()

        # 6. Run deterministic validation.
        validation = validate_delegation(
            DelegationInput(
                organisation_id=organisation_id,
                parent_authority=parent,
                parent_permissions=parent_permissions,
                delegator_agent=delegator,
                delegatee_agent=delegatee,
                requested_permissions=requested_permissions,
                requested_expiry=requested_expiry,
                root_authority=root,
                source_amendment=source_amendment,
                now=now,
            )
        )

        if not validation.allowed:
            return DatabaseDelegationResult(
                False,
                validation.reason_code,
                validation.reason_detail,
            )

        # 7. Create child authority.
        child_authority = Authority(
            id=uuid4(),
            organisation_id=organisation_id,
            granted_to_agent_id=delegatee_agent_id,
            root_authority_id=root.id,
            source_amendment_id=None,
            grant_type="DELEGATED",
            status="ACTIVE",
            root_epoch=root.root_epoch,
            valid_from=now,
            expires_at=requested_expiry,
        )

        db.add(child_authority)
        db.flush()

        # 8. Create restricted child permissions.
        for requested in requested_permissions:
            requested_constraints = requested.get("constraints") or {}

            permission = AuthorityPermission(
                id=uuid4(),
                authority_id=child_authority.id,
                organisation_id=organisation_id,
                action=requested["action"],
                resource_type=requested["resource_type"],
                resource_id=requested.get("resource_id"),
                constraints={
                    key: value
                    for key, value in requested_constraints.items()
                    if key != "delegable"
                },
            )

            db.add(permission)

        db.flush()

        # 9. Create delegation relationship.
        delegation = Delegation(
            id=uuid4(),
            organisation_id=organisation_id,
            parent_authority_id=parent.id,
            child_authority_id=child_authority.id,
            delegator_agent_id=delegator_agent_id,
            delegatee_agent_id=delegatee_agent_id,
        )

        db.add(delegation)
        db.flush()

        delegation_id = delegation.id
        child_authority_id = child_authority.id

    return DatabaseDelegationResult(
        True,
        "DELEGATION_CREATED",
        "Delegation was validated and persisted successfully.",
        delegation_id=delegation_id,
        child_authority_id=child_authority_id,
    )
