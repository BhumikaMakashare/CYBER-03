
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, func

from app.modules.organisations.models import Organisation
from app.modules.agents.models import Agent
from app.modules.users.models import User
from app.modules.support_cases.models import SupportCase
from app.modules.orders.models import OrderRecord
from app.modules.orders.refunds import RefundTransaction
from app.modules.authority.models import Authority
from app.modules.authority.permissions import AuthorityPermission
from app.modules.authorization.models import (
    ActionRequest,
    AuthorizationDecision,
)
from app.modules.enforcement.models import PendingEffect
from app.modules.audit.models import AuditEvent

from app.modules.enforcement.service import execute_pending_effect
from app.modules.revocation.service import revoke_root_authority


def create_enforcement_test_data(db):
    now = datetime.now(timezone.utc)

    organisation = Organisation(
        id=uuid4(),
        name="Enforcement Test Organisation",
        slug=f"enforce-{uuid4().hex[:12]}",
        status="ACTIVE",
    )
    db.add(organisation)
    db.flush()

    agent = Agent(
        id=uuid4(),
        organisation_id=organisation.id,
        name="Refund Agent",
        agent_key=f"refund-{uuid4().hex[:10]}",
        agent_type="SPECIALIST",
        status="ACTIVE",
    )
    db.add(agent)

    manager = User(
        id=uuid4(),
        organisation_id=organisation.id,
        email=f"{uuid4().hex[:10]}@example.test",
        full_name="Enforcement Manager",
        role="SUPPORT_MANAGER",
        status="ACTIVE",
    )
    db.add(manager)

    case = SupportCase(
        id=uuid4(),
        organisation_id=organisation.id,
        case_reference=f"CASE-{uuid4().hex[:8]}",
        customer_reference=f"CUST-{uuid4().hex[:8]}",
        subject="Refund request",
        status="OPEN",
    )
    db.add(case)
    db.flush()

    order = OrderRecord(
        id=uuid4(),
        organisation_id=organisation.id,
        support_case_id=case.id,
        order_reference=f"ORDER-{uuid4().hex[:8]}",
        amount_minor=2000000,
        currency="INR",
        status="PAID",
    )
    db.add(order)
    db.flush()

    root = Authority(
        id=uuid4(),
        organisation_id=organisation.id,
        granted_to_agent_id=agent.id,
        grant_type="ROOT",
        root_authority_id=None,
        source_amendment_id=None,
        status="ACTIVE",
        root_epoch=0,
        valid_from=now - timedelta(hours=1),
        expires_at=now + timedelta(days=10),
    )
    db.add(root)
    db.flush()

    permission = AuthorityPermission(
        id=uuid4(),
        authority_id=root.id,
        organisation_id=organisation.id,
        action="refund:request",
        resource_type="ORDER",
        resource_id=str(order.id),
        constraints={"max_amount_minor": 1500000},
    )
    db.add(permission)

    request = ActionRequest(
        id=uuid4(),
        organisation_id=organisation.id,
        agent_id=agent.id,
        support_case_id=case.id,
        action_type="refund:request",
        amount_minor=1200000,
        payload={"order_id": str(order.id)},
        idempotency_key=f"refund-{uuid4().hex}",
    )
    db.add(request)
    db.flush()

    original_decision = AuthorizationDecision(
        id=uuid4(),
        organisation_id=organisation.id,
        action_request_id=request.id,
        authority_id=root.id,
        decision="ALLOW",
        reason_code="AUTHORITY_VALID",
        reason_detail="Initial authorization succeeded.",
        root_epoch=0,
    )
    db.add(original_decision)

    effect = PendingEffect(
        id=uuid4(),
        organisation_id=organisation.id,
        action_request_id=request.id,
        status="QUEUED",
    )
    db.add(effect)
    db.flush()

    return {
        "organisation_id": organisation.id,
        "agent_id": agent.id,
        "manager_id": manager.id,
        "case_id": case.id,
        "order_id": order.id,
        "root_id": root.id,
        "request_id": request.id,
        "effect_id": effect.id,
    }


def test_valid_authority_executes_queued_refund(db_session):
    data = create_enforcement_test_data(db_session)

    result = execute_pending_effect(
        db=db_session,
        organisation_id=data["organisation_id"],
        pending_effect_id=data["effect_id"],
    )

    assert result.success is True
    assert result.decision == "ALLOW"
    assert result.reason_code == "AUTHORITY_VALID_AT_EXECUTION"
    assert result.refund_transaction_id is not None

    effect = db_session.get(PendingEffect, data["effect_id"])
    assert effect.status == "COMPLETED"
    assert effect.executed_at is not None

    refund = db_session.get(
        RefundTransaction,
        result.refund_transaction_id,
    )
    assert refund is not None
    assert refund.status == "COMPLETED"
    assert refund.amount_minor == 1200000
    assert refund.order_id == data["order_id"]
    assert refund.action_request_id == data["request_id"]


def test_revoked_root_blocks_queued_refund(db_session):
    data = create_enforcement_test_data(db_session)

    revocation_result = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Revoked before pending effect execution.",
    )

    assert revocation_result.success is True

    result = execute_pending_effect(
        db=db_session,
        organisation_id=data["organisation_id"],
        pending_effect_id=data["effect_id"],
    )

    assert result.success is False
    assert result.decision == "BLOCKED"
    assert result.reason_code == "AUTHORITY_NOT_ACTIVE"

    effect = db_session.get(PendingEffect, data["effect_id"])
    assert effect.status == "BLOCKED"
    assert effect.executed_at is None

    refund_count = db_session.execute(
        select(func.count())
        .select_from(RefundTransaction)
        .where(
            RefundTransaction.action_request_id == data["request_id"]
        )
    ).scalar_one()

    assert refund_count == 0


def test_completed_pending_effect_cannot_execute_twice(db_session):
    data = create_enforcement_test_data(db_session)

    first = execute_pending_effect(
        db=db_session,
        organisation_id=data["organisation_id"],
        pending_effect_id=data["effect_id"],
    )

    assert first.success is True

    second = execute_pending_effect(
        db=db_session,
        organisation_id=data["organisation_id"],
        pending_effect_id=data["effect_id"],
    )

    assert second.success is False
    assert second.reason_code == "PENDING_EFFECT_NOT_QUEUED"

    refund_count = db_session.execute(
        select(func.count())
        .select_from(RefundTransaction)
        .where(
            RefundTransaction.action_request_id == data["request_id"]
        )
    ).scalar_one()

    assert refund_count == 1


def test_blocked_effect_creates_audit_event(db_session):
    data = create_enforcement_test_data(db_session)

    revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Security revocation.",
    )

    result = execute_pending_effect(
        db=db_session,
        organisation_id=data["organisation_id"],
        pending_effect_id=data["effect_id"],
    )

    assert result.success is False

    events = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.organisation_id == data["organisation_id"],
            AuditEvent.entity_type == "PENDING_EFFECT",
            AuditEvent.entity_id == str(data["effect_id"]),
            AuditEvent.event_type == "PENDING_EFFECT_BLOCKED",
        )
    ).scalars().all()

    assert len(events) == 1
    assert events[0].actor_type == "SYSTEM"
    assert events[0].details["reason_code"] == "AUTHORITY_NOT_ACTIVE"
