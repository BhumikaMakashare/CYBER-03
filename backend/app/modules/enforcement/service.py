
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4, UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.agents.models import Agent
from app.modules.audit.models import AuditEvent
from app.modules.authority.models import Authority
from app.modules.authority.permissions import AuthorityPermission
from app.modules.authorization.models import (
    ActionRequest,
    AuthorizationDecision,
)
from app.modules.authorization.policy_engine import (
    PolicyInput,
    evaluate_policy,
)
from app.modules.enforcement.models import PendingEffect
from app.modules.orders.models import OrderRecord
from app.modules.orders.refunds import RefundTransaction


@dataclass(frozen=True)
class EnforcementResult:
    success: bool
    decision: str
    reason_code: str
    reason_detail: str
    pending_effect_id: Any = None
    refund_transaction_id: Any = None


def _transaction(db: Session):
    if db.in_transaction():
        return db.begin_nested()
    return db.begin()


def _block_effect(
    db: Session,
    effect: PendingEffect,
    organisation_id,
    reason_code: str,
    reason_detail: str,
    authority_id=None,
    root_epoch: int = 0,
) -> EnforcementResult:
    effect.status = "BLOCKED"

    db.add(
        AuthorizationDecision(
            id=uuid4(),
            organisation_id=organisation_id,
            action_request_id=effect.action_request_id,
            authority_id=authority_id,
            decision="DENY",
            reason_code=reason_code,
            reason_detail=reason_detail,
            root_epoch=root_epoch,
        )
    )

    db.add(
        AuditEvent(
            id=uuid4(),
            organisation_id=organisation_id,
            actor_type="SYSTEM",
            actor_user_id=None,
            actor_agent_id=None,
            event_type="PENDING_EFFECT_BLOCKED",
            entity_type="PENDING_EFFECT",
            entity_id=str(effect.id),
            details={
                "action_request_id": str(effect.action_request_id),
                "reason_code": reason_code,
                "reason_detail": reason_detail,
            },
        )
    )

    db.flush()

    return EnforcementResult(
        False,
        "BLOCKED",
        reason_code,
        reason_detail,
        pending_effect_id=effect.id,
    )


def execute_pending_effect(
    db: Session,
    organisation_id,
    pending_effect_id,
) -> EnforcementResult:
    """
    Revalidate authority immediately before creating a simulated refund.

    The pending-effect row and root-authority row are locked during
    validation and effect creation. The caller must commit the
    surrounding transaction to make the operation durable.
    """

    with _transaction(db):
        effect = db.execute(
            select(PendingEffect)
            .where(
                PendingEffect.id == pending_effect_id,
                PendingEffect.organisation_id == organisation_id,
            )
            .with_for_update()
        ).scalar_one_or_none()

        if effect is None:
            return EnforcementResult(
                False,
                "BLOCKED",
                "PENDING_EFFECT_NOT_FOUND",
                "Pending effect was not found in this organisation.",
                pending_effect_id=pending_effect_id,
            )

        if effect.status != "QUEUED":
            return EnforcementResult(
                False,
                "BLOCKED",
                "PENDING_EFFECT_NOT_QUEUED",
                "Only queued pending effects can be executed.",
                pending_effect_id=effect.id,
            )

        request = db.execute(
            select(ActionRequest).where(
                ActionRequest.id == effect.action_request_id,
                ActionRequest.organisation_id == organisation_id,
            )
        ).scalar_one_or_none()

        if request is None:
            return _block_effect(
                db, effect, organisation_id,
                "ACTION_REQUEST_NOT_FOUND",
                "The associated action request was not found.",
            )

        if request.action_type != "refund:request":
            return _block_effect(
                db, effect, organisation_id,
                "UNSUPPORTED_PROTECTED_ACTION",
                "This enforcement operation only supports refund requests.",
            )

        # Require a historical ALLOW decision before execution.
        original_decision = db.execute(
            select(AuthorizationDecision)
            .where(
                AuthorizationDecision.action_request_id == request.id,
                AuthorizationDecision.organisation_id == organisation_id,
            )
            .order_by(
                AuthorizationDecision.created_at.desc(),
                AuthorizationDecision.id.desc(),
            )
            .limit(1)
            .with_for_update()
        ).scalar_one_or_none()

        if (
            original_decision is None
            or original_decision.decision != "ALLOW"
            or original_decision.authority_id is None
        ):
            return _block_effect(
                db, effect, organisation_id,
                "ORIGINAL_ALLOW_DECISION_MISSING",
                "The action request has no valid original ALLOW decision.",
                authority_id=(
                    original_decision.authority_id
                    if original_decision else None
                ),
            )

        authority = db.execute(
            select(Authority)
            .where(
                Authority.id == original_decision.authority_id,
                Authority.organisation_id == organisation_id,
            )
        ).scalar_one_or_none()

        if authority is None:
            return _block_effect(
                db, effect, organisation_id,
                "AUTHORITY_NOT_FOUND",
                "The authority associated with the original decision was not found.",
            )

        agent = db.execute(
            select(Agent).where(
                Agent.id == request.agent_id,
                Agent.organisation_id == organisation_id,
            )
        ).scalar_one_or_none()

        if agent is None:
            return _block_effect(
                db, effect, organisation_id,
                "AGENT_NOT_FOUND",
                "The requesting agent was not found.",
                authority_id=authority.id,
            )

        # Lock the root row. Revocation uses this same lock.
        if authority.grant_type == "ROOT":
            root_authority = db.execute(
                select(Authority)
                .where(
                    Authority.id == authority.id,
                    Authority.organisation_id == organisation_id,
                )
                .with_for_update()
            ).scalar_one_or_none()
        else:
            root_authority = db.execute(
                select(Authority)
                .where(
                    Authority.id == authority.root_authority_id,
                    Authority.organisation_id == organisation_id,
                )
                .with_for_update()
            ).scalar_one_or_none()

        permissions = db.execute(
            select(AuthorityPermission).where(
                AuthorityPermission.authority_id == authority.id,
                AuthorityPermission.organisation_id == organisation_id,
            )
        ).scalars().all()

        order_id_value = (request.payload or {}).get("order_id")

        try:
            order_id = UUID(str(order_id_value))
        except (ValueError, TypeError, AttributeError):
            return _block_effect(
                db, effect, organisation_id,
                "INVALID_ORDER_REFERENCE",
                "The action request does not contain a valid order_id.",
                authority_id=authority.id,
                root_epoch=(
                    root_authority.root_epoch if root_authority else 0
                ),
            )

        order = db.execute(
            select(OrderRecord).where(
                OrderRecord.id == order_id,
                OrderRecord.organisation_id == organisation_id,
                OrderRecord.support_case_id == request.support_case_id,
            )
        ).scalar_one_or_none()

        if order is None:
            return _block_effect(
                db, effect, organisation_id,
                "ORDER_NOT_FOUND_OR_CASE_MISMATCH",
                "The order was not found or does not belong to the action request's support case.",
                authority_id=authority.id,
                root_epoch=(
                    root_authority.root_epoch if root_authority else 0
                ),
            )

        if request.amount_minor is None or request.amount_minor <= 0:
            return _block_effect(
                db, effect, organisation_id,
                "INVALID_REFUND_AMOUNT",
                "A refund amount greater than zero is required.",
                authority_id=authority.id,
                root_epoch=(
                    root_authority.root_epoch if root_authority else 0
                ),
            )

        policy_result = evaluate_policy(
            PolicyInput(
                organisation_id=organisation_id,
                agent=agent,
                authority=authority,
                permissions=permissions,
                action_type=request.action_type,
                resource_type="ORDER",
                resource_id=str(order.id),
                amount_minor=request.amount_minor,
                root_authority=root_authority,
                now=datetime.now(timezone.utc),
            )
        )

        if policy_result.decision != "ALLOW":
            return _block_effect(
                db,
                effect,
                organisation_id,
                policy_result.reason_code,
                policy_result.reason_detail,
                authority_id=authority.id,
                root_epoch=(
                    root_authority.root_epoch if root_authority else 0
                ),
            )

        # The root lock is still held here. Create the protected
        # simulated effect before releasing the transaction.
        refund = RefundTransaction(
            id=uuid4(),
            organisation_id=organisation_id,
            order_id=order.id,
            action_request_id=request.id,
            support_case_id=request.support_case_id,
            amount_minor=request.amount_minor,
            status="COMPLETED",
        )

        effect.status = "COMPLETED"
        effect.executed_at = datetime.now(timezone.utc)

        db.add(refund)

        db.add(
            AuthorizationDecision(
                id=uuid4(),
                organisation_id=organisation_id,
                action_request_id=request.id,
                authority_id=authority.id,
                decision="ALLOW",
                reason_code="AUTHORITY_VALID_AT_EXECUTION",
                reason_detail=(
                    "Authority was revalidated successfully immediately "
                    "before the simulated protected effect."
                ),
                root_epoch=(
                    root_authority.root_epoch if root_authority else 0
                ),
            )
        )

        db.add(
            AuditEvent(
                id=uuid4(),
                organisation_id=organisation_id,
                actor_type="SYSTEM",
                actor_user_id=None,
                actor_agent_id=None,
                event_type="PENDING_EFFECT_EXECUTED",
                entity_type="PENDING_EFFECT",
                entity_id=str(effect.id),
                details={
                    "action_request_id": str(request.id),
                    "refund_transaction_id": str(refund.id),
                    "amount_minor": request.amount_minor,
                    "authority_id": str(authority.id),
                },
            )
        )

        db.flush()

        return EnforcementResult(
            True,
            "ALLOW",
            "AUTHORITY_VALID_AT_EXECUTION",
            "The simulated refund effect was executed successfully.",
            pending_effect_id=effect.id,
            refund_transaction_id=refund.id,
        )
