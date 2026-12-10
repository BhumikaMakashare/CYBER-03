
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, func
from app.modules.audit.models import AuditEvent
from app.modules.organisations.models import Organisation
from app.modules.agents.models import Agent
from app.modules.users.models import User
from app.modules.authority.models import Authority
from app.modules.authority.permissions import AuthorityPermission
from app.modules.authority.amendments import AuthorityAmendment

from app.modules.authority.amendment_service import (
    request_amendment,
    review_amendment,
)


def create_amendment_test_data(db):
    now = datetime.now(timezone.utc)

    organisation = Organisation(
        id=uuid4(),
        name="Amendment Test Organisation",
        slug=f"amendment-test-{uuid4().hex[:12]}",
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

    reviewer = User(
        id=uuid4(),
        organisation_id=organisation.id,
        email=f"{uuid4().hex[:10]}@example.test",
        
        full_name="Test Manager",
        role="SUPPORT_MANAGER",
        status="ACTIVE",
    )
    db.add(reviewer)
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

    return {
        "now": now,
        "organisation_id": organisation.id,
        "agent_id": agent.id,
        "reviewer_id": reviewer.id,
        "root_id": root.id,
    }


def requested_scope():
    return [
        {
            "action": "refund:request",
            "resource_type": "ORDER",
            "resource_id": "ORD-501",
            "constraints": {
                "max_amount_minor": 300000,
            },
        }
    ]


def create_pending_amendment(db, data):
    result = request_amendment(
        db=db,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        requesting_agent_id=data["agent_id"],
        requested_permissions=requested_scope(),
        requested_expiry=data["now"] + timedelta(days=3),
        reason="Additional refund authority required for case handling.",
        now=data["now"],
    )

    assert result.success is True
    assert result.reason_code == "AMENDMENT_REQUESTED"

    return result.amendment_id


def test_amendment_request_is_persisted_as_pending(db_session):
    data = create_amendment_test_data(db_session)

    amendment_id = create_pending_amendment(db_session, data)

    amendment = db_session.get(AuthorityAmendment, amendment_id)

    assert amendment is not None
    assert amendment.status == "PENDING"
    assert amendment.reviewed_by_user_id is None
    assert amendment.reviewed_at is None
    assert amendment.root_authority_id == data["root_id"]


def test_approved_amendment_creates_authority_and_permissions(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is True
    assert result.reason_code == "AMENDMENT_APPROVED"
    assert result.authority_id is not None

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    authority = db_session.get(Authority, result.authority_id)

    assert amendment.status == "APPROVED"
    assert amendment.reviewed_by_user_id == data["reviewer_id"]
    assert amendment.reviewed_at is not None

    assert authority is not None
    assert authority.grant_type == "AMENDMENT"
    assert authority.root_authority_id == data["root_id"]
    assert authority.source_amendment_id == amendment_id
    assert authority.granted_to_agent_id == data["agent_id"]
    assert authority.root_epoch == 0

    permissions = db_session.execute(
        select(AuthorityPermission).where(
            AuthorityPermission.authority_id == authority.id
        )
    ).scalars().all()

    assert len(permissions) == 1
    assert permissions[0].action == "refund:request"
    assert permissions[0].constraints == {
        "max_amount_minor": 300000,
    }


def test_rejected_amendment_does_not_create_authority(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="REJECT",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is True
    assert result.reason_code == "AMENDMENT_REJECTED"

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    assert amendment.status == "REJECTED"

    authority_count = db_session.execute(
        select(func.count())
        .select_from(Authority)
        .where(
            Authority.source_amendment_id == amendment_id
        )
    ).scalar_one()

    assert authority_count == 0


def test_duplicate_amendment_review_is_rejected(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    first = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert first.success is True

    second = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=2),
    )

    assert second.success is False
    assert second.reason_code == "AMENDMENT_ALREADY_REVIEWED"


def test_cross_organisation_reviewer_is_rejected(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    other_organisation = Organisation(
        id=uuid4(),
        name="Other Organisation",
        slug=f"other-{uuid4().hex[:12]}",
        status="ACTIVE",
    )
    db_session.add(other_organisation)
    db_session.flush()

    other_reviewer = User(
        id=uuid4(),
        organisation_id=other_organisation.id,
        email=f"{uuid4().hex[:10]}@example.test",
        
        full_name="Other Reviewer",
        role="SUPPORT_MANAGER",
        status="ACTIVE",
    )
    db_session.add(other_reviewer)
    db_session.flush()

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=other_reviewer.id,
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is False
    assert result.reason_code == "REVIEWER_NOT_FOUND"


def test_inactive_root_cannot_be_approved(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    root = db_session.get(Authority, data["root_id"])
    root.status = "REVOKED"
    db_session.flush()

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is False
    assert result.reason_code == "ROOT_AUTHORITY_NOT_ACTIVE"

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    assert amendment.status == "PENDING"

def test_support_reviewer_cannot_approve_amendment(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    reviewer = User(
        id=uuid4(),
        organisation_id=data["organisation_id"],
        email=f"{uuid4().hex[:10]}@example.test",
        full_name="Restricted Reviewer",
        role="SUPPORT_REVIEWER",
        status="ACTIVE",
    )
    db_session.add(reviewer)
    db_session.flush()

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=reviewer.id,
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is False
    assert result.reason_code == "REVIEWER_NOT_AUTHORIZED"

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    assert amendment.status == "PENDING"


def test_suspended_manager_cannot_approve_amendment(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    reviewer = db_session.get(User, data["reviewer_id"])
    reviewer.status = "SUSPENDED"
    db_session.flush()

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is False
    assert result.reason_code == "REVIEWER_NOT_ACTIVE"

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    assert amendment.status == "PENDING"


def test_approval_creates_exactly_one_approval_audit_event(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is True

    events = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.organisation_id == data["organisation_id"],
            AuditEvent.entity_id == str(amendment_id),
            AuditEvent.event_type == "AUTHORITY_AMENDMENT_APPROVED",
        )
    ).scalars().all()

    assert len(events) == 1
    assert events[0].actor_type == "HUMAN"
    assert events[0].actor_user_id == data["reviewer_id"]
    assert events[0].actor_agent_id is None
    assert events[0].details["decision"] == "APPROVE"


def test_rejection_creates_exactly_one_rejection_audit_event(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="REJECT",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is True

    events = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.organisation_id == data["organisation_id"],
            AuditEvent.entity_id == str(amendment_id),
            AuditEvent.event_type == "AUTHORITY_AMENDMENT_REJECTED",
        )
    ).scalars().all()

    assert len(events) == 1
    assert events[0].actor_type == "HUMAN"
    assert events[0].actor_user_id == data["reviewer_id"]
    assert events[0].details["decision"] == "REJECT"


def test_amendment_request_creates_agent_audit_event(db_session):
    data = create_amendment_test_data(db_session)

    amendment_id = create_pending_amendment(db_session, data)

    events = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.organisation_id == data["organisation_id"],
            AuditEvent.entity_id == str(amendment_id),
            AuditEvent.event_type == "AUTHORITY_AMENDMENT_REQUESTED",
        )
    ).scalars().all()

    assert len(events) == 1
    assert events[0].actor_type == "AGENT"
    assert events[0].actor_agent_id == data["agent_id"]
    assert events[0].actor_user_id is None


def test_invalid_stored_scope_does_not_approve_or_create_authority(db_session):
    data = create_amendment_test_data(db_session)
    amendment_id = create_pending_amendment(db_session, data)

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    amendment.requested_scope = {
        "permissions": [],
        "expires_at": (
            data["now"] + timedelta(days=3)
        ).isoformat(),
    }
    db_session.flush()

    result = review_amendment(
        db=db_session,
        organisation_id=data["organisation_id"],
        amendment_id=amendment_id,
        reviewer_user_id=data["reviewer_id"],
        decision="APPROVE",
        now=data["now"] + timedelta(minutes=1),
    )

    assert result.success is False
    assert result.reason_code == "EMPTY_AMENDMENT_SCOPE"

    amendment = db_session.get(AuthorityAmendment, amendment_id)
    assert amendment.status == "PENDING"
    assert amendment.reviewed_by_user_id is None
    assert amendment.reviewed_at is None

    authority_count = db_session.execute(
        select(func.count())
        .select_from(Authority)
        .where(
            Authority.source_amendment_id == amendment_id
        )
    ).scalar_one()

    assert authority_count == 0

    approval_events = db_session.execute(
        select(func.count())
        .select_from(AuditEvent)
        .where(
            AuditEvent.entity_id == str(amendment_id),
            AuditEvent.event_type == "AUTHORITY_AMENDMENT_APPROVED",
        )
    ).scalar_one()

    assert approval_events == 0
