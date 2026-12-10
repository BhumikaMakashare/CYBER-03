
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select, func

from app.modules.organisations.models import Organisation
from app.modules.agents.models import Agent
from app.modules.authority.models import Authority
from app.modules.authority.permissions import AuthorityPermission
from app.modules.delegation.models import Delegation

from app.modules.delegation.database_service import create_delegation


def create_test_data(db):
    now = datetime.now(timezone.utc)

    organisation = Organisation(
        id=uuid4(),
        name="Delegation Test Organisation",
        slug=f"delegation-test-{uuid4().hex[:12]}",
        status="ACTIVE",
    )
    db.add(organisation)
    db.flush()

    delegator = Agent(
        id=uuid4(),
        organisation_id=organisation.id,
        name="Manager Agent",
        agent_key=f"manager-{uuid4().hex[:10]}",
        agent_type="COORDINATOR",
        status="ACTIVE",
    )

    delegatee = Agent(
        id=uuid4(),
        organisation_id=organisation.id,
        name="Refund Agent",
        agent_key=f"refund-{uuid4().hex[:10]}",
        agent_type="SPECIALIST",
        status="ACTIVE",
    )

    db.add_all([delegator, delegatee])
    db.flush()

    root = Authority(
        id=uuid4(),
        organisation_id=organisation.id,
        granted_to_agent_id=delegator.id,
        root_authority_id=None,
        source_amendment_id=None,
        grant_type="ROOT",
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
        resource_id="ORD-501",
        constraints={
            "max_amount_minor": 500000,
            "delegable": True,
        },
    )

    db.add(permission)
    db.flush()

    return {
        "organisation_id": organisation.id,
        "parent_authority_id": root.id,
        "delegator_agent_id": delegator.id,
        "delegatee_agent_id": delegatee.id,
        "now": now,
    }


def test_database_delegation_persists_all_records(db_session):
    data = create_test_data(db_session)

    result = create_delegation(
        db=db_session,
        organisation_id=data["organisation_id"],
        parent_authority_id=data["parent_authority_id"],
        delegator_agent_id=data["delegator_agent_id"],
        delegatee_agent_id=data["delegatee_agent_id"],
        requested_permissions=[
            {
                "action": "refund:request",
                "resource_type": "ORDER",
                "resource_id": "ORD-501",
                "constraints": {
                    "max_amount_minor": 300000,
                },
            }
        ],
        requested_expiry=data["now"] + timedelta(days=2),
        now=data["now"],
    )

    assert result.success is True
    assert result.reason_code == "DELEGATION_CREATED"
    assert result.delegation_id is not None
    assert result.child_authority_id is not None

    child = db_session.get(
        Authority,
        result.child_authority_id,
    )

    assert child is not None
    assert child.grant_type == "DELEGATED"
    assert child.status == "ACTIVE"
    assert child.root_authority_id == data["parent_authority_id"]

    child_permissions = db_session.execute(
        select(AuthorityPermission).where(
            AuthorityPermission.authority_id == child.id
        )
    ).scalars().all()

    assert len(child_permissions) == 1
    assert child_permissions[0].constraints == {
        "max_amount_minor": 300000,
    }
    assert "delegable" not in child_permissions[0].constraints

    delegation = db_session.get(
        Delegation,
        result.delegation_id,
    )

    assert delegation is not None
    assert delegation.parent_authority_id == data["parent_authority_id"]
    assert delegation.child_authority_id == child.id


def test_invalid_delegation_does_not_create_child(db_session):
    data = create_test_data(db_session)

    result = create_delegation(
        db=db_session,
        organisation_id=data["organisation_id"],
        parent_authority_id=data["parent_authority_id"],
        delegator_agent_id=data["delegator_agent_id"],
        delegatee_agent_id=data["delegatee_agent_id"],
        requested_permissions=[
            {
                "action": "refund:request",
                "resource_type": "ORDER",
                "resource_id": "ORD-501",
                "constraints": {
                    "max_amount_minor": 900000,
                },
            }
        ],
        requested_expiry=data["now"] + timedelta(days=2),
        now=data["now"],
    )

    assert result.success is False
    assert result.reason_code == "CONSTRAINT_EXCEEDS_PARENT"

    child_count = db_session.execute(
        select(func.count())
        .select_from(Authority)
        .where(
            Authority.organisation_id == data["organisation_id"],
            Authority.grant_type == "DELEGATED",
        )
    ).scalar_one()

    delegation_count = db_session.execute(
        select(func.count())
        .select_from(Delegation)
        .where(
            Delegation.organisation_id == data["organisation_id"]
        )
    ).scalar_one()

    assert child_count == 0
    assert delegation_count == 0


def test_database_delegation_rejects_inactive_root(db_session):
    data = create_test_data(db_session)

    root = db_session.get(
        Authority,
        data["parent_authority_id"],
    )
    root.status = "REVOKED"
    db_session.flush()

    result = create_delegation(
        db=db_session,
        organisation_id=data["organisation_id"],
        parent_authority_id=data["parent_authority_id"],
        delegator_agent_id=data["delegator_agent_id"],
        delegatee_agent_id=data["delegatee_agent_id"],
        requested_permissions=[
            {
                "action": "refund:request",
                "resource_type": "ORDER",
                "resource_id": "ORD-501",
                "constraints": {
                    "max_amount_minor": 300000,
                },
            }
        ],
        requested_expiry=data["now"] + timedelta(days=2),
        now=data["now"],
    )

    assert result.success is False
    assert result.reason_code == "PARENT_NOT_ACTIVE"
