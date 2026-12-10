
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, func

from app.modules.organisations.models import Organisation
from app.modules.agents.models import Agent
from app.modules.users.models import User
from app.modules.authority.models import Authority
from app.modules.revocation.models import Revocation
from app.modules.audit.models import AuditEvent

from app.modules.revocation.service import revoke_root_authority


def create_revocation_test_data(db):
    now = datetime.now(timezone.utc)

    organisation = Organisation(
        id=uuid4(),
        name="Revocation Test Organisation",
        slug=f"revoke-test-{uuid4().hex[:12]}",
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
        full_name="Revocation Manager",
        role="SUPPORT_MANAGER",
        status="ACTIVE",
    )
    db.add(manager)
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
        "manager_id": manager.id,
        "root_id": root.id,
    }


def test_root_revocation_updates_authority_and_epoch(db_session):
    data = create_revocation_test_data(db_session)

    result = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Security policy violation.",
    )

    assert result.success is True
    assert result.reason_code == "ROOT_AUTHORITY_REVOKED"
    assert result.new_root_epoch == 1

    root = db_session.get(Authority, data["root_id"])

    assert root.status == "REVOKED"
    assert root.root_epoch == 1


def test_revocation_record_is_persisted(db_session):
    data = create_revocation_test_data(db_session)

    result = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Suspicious agent activity.",
    )

    assert result.success is True

    record = db_session.get(Revocation, result.revocation_id)

    assert record is not None
    assert record.organisation_id == data["organisation_id"]
    assert record.root_authority_id == data["root_id"]
    assert record.revoked_by_user_id == data["manager_id"]
    assert record.revocation_epoch == 1
    assert record.reason == "Suspicious agent activity."


def test_revocation_creates_audit_event(db_session):
    data = create_revocation_test_data(db_session)

    result = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Manager initiated revocation.",
    )

    assert result.success is True

    events = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.organisation_id == data["organisation_id"],
            AuditEvent.entity_id == str(data["root_id"]),
            AuditEvent.event_type == "ROOT_AUTHORITY_REVOKED",
        )
    ).scalars().all()

    assert len(events) == 1
    assert events[0].actor_type == "HUMAN"
    assert events[0].actor_user_id == data["manager_id"]
    assert events[0].actor_agent_id is None
    assert events[0].details["new_epoch"] == 1


def test_already_revoked_root_cannot_be_revoked_again(db_session):
    data = create_revocation_test_data(db_session)

    first = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="First revocation.",
    )

    assert first.success is True

    second = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Second revocation.",
    )

    assert second.success is False
    assert second.reason_code == "ROOT_AUTHORITY_NOT_ACTIVE"

    root = db_session.get(Authority, data["root_id"])
    assert root.root_epoch == 1

    count = db_session.execute(
        select(func.count())
        .select_from(Revocation)
        .where(Revocation.root_authority_id == data["root_id"])
    ).scalar_one()

    assert count == 1


def test_support_reviewer_cannot_revoke_root(db_session):
    data = create_revocation_test_data(db_session)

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

    result = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=reviewer.id,
        reason="Attempted unauthorized revocation.",
    )

    assert result.success is False
    assert result.reason_code == "REVIEWER_NOT_AUTHORIZED"

    root = db_session.get(Authority, data["root_id"])
    assert root.status == "ACTIVE"
    assert root.root_epoch == 0


def test_cross_organisation_root_cannot_be_revoked(db_session):
    data = create_revocation_test_data(db_session)

    other_organisation = Organisation(
        id=uuid4(),
        name="Other Organisation",
        slug=f"other-{uuid4().hex[:12]}",
        status="ACTIVE",
    )
    db_session.add(other_organisation)
    db_session.flush()

    result = revoke_root_authority(
        db=db_session,
        organisation_id=other_organisation.id,
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Cross-organisation attempt.",
    )

    assert result.success is False
    assert result.reason_code == "REVIEWER_NOT_FOUND"

    root = db_session.get(Authority, data["root_id"])
    assert root.status == "ACTIVE"
    assert root.root_epoch == 0


def test_suspended_manager_cannot_revoke_root(db_session):
    data = create_revocation_test_data(db_session)

    manager = db_session.get(User, data["manager_id"])
    manager.status = "SUSPENDED"
    db_session.flush()

    result = revoke_root_authority(
        db=db_session,
        organisation_id=data["organisation_id"],
        root_authority_id=data["root_id"],
        revoked_by_user_id=data["manager_id"],
        reason="Suspended manager attempt.",
    )

    assert result.success is False
    assert result.reason_code == "REVIEWER_NOT_ACTIVE"

    root = db_session.get(Authority, data["root_id"])
    assert root.status == "ACTIVE"
    assert root.root_epoch == 0
