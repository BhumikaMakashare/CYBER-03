
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.authorization.policy_engine import (
    PolicyInput,
    evaluate_policy,
)


@pytest.fixture
def policy_data():
    organisation_id = uuid4()
    agent_id = uuid4()
    authority_id = uuid4()

    now = datetime.now(timezone.utc)

    agent = SimpleNamespace(
        id=agent_id,
        organisation_id=organisation_id,
        status="ACTIVE",
    )

    authority = SimpleNamespace(
        id=authority_id,
        organisation_id=organisation_id,
        granted_to_agent_id=agent_id,
        grant_type="ROOT",
        root_authority_id=None,
        status="ACTIVE",
        root_epoch=0,
        valid_from=now - timedelta(days=1),
        expires_at=now + timedelta(days=1),
    )

    permission = SimpleNamespace(
        authority_id=authority_id,
        organisation_id=organisation_id,
        action="refund:request",
        resource_type="ORDER",
        resource_id=None,
        constraints={"max_amount_minor": 500000},
    )

    return PolicyInput(
        organisation_id=organisation_id,
        agent=agent,
        authority=authority,
        permissions=[permission],
        action_type="refund:request",
        resource_type="ORDER",
        resource_id="ORDER-501",
        amount_minor=300000,
        now=now,
    )


def test_valid_refund_is_allowed(policy_data):
    result = evaluate_policy(policy_data)

    assert result.decision == "ALLOW"


def test_refund_exceeding_limit_needs_approval(policy_data):
    policy_data = PolicyInput(
        **{
            **policy_data.__dict__,
            "amount_minor": 1200000,
        }
    )

    result = evaluate_policy(policy_data)

    assert result.decision == "NEEDS_APPROVAL"
    assert result.reason_code == "AMOUNT_EXCEEDS_AUTHORITY"


def test_inactive_agent_is_denied(policy_data):
    policy_data.agent.status = "SUSPENDED"

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "AGENT_NOT_ACTIVE"


def test_missing_permission_is_denied(policy_data):
    policy_data = PolicyInput(
        **{
            **policy_data.__dict__,
            "permissions": [],
        }
    )

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "PERMISSION_NOT_GRANTED"


def test_expired_authority_is_denied(policy_data):
    policy_data.authority.expires_at = (
        policy_data.now - timedelta(seconds=1)
    )

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "AUTHORITY_OUTSIDE_VALIDITY"


def test_cross_organisation_agent_is_denied(policy_data):
    policy_data.agent.organisation_id = uuid4()

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "AGENT_ORGANISATION_MISMATCH"


def test_revoked_root_authority_is_denied(policy_data):
    policy_data.authority.status = "REVOKED"

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "AUTHORITY_NOT_ACTIVE"


def test_wrong_resource_is_denied(policy_data):
    policy_data.permissions[0].resource_id = "ORDER-999"

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "PERMISSION_NOT_GRANTED"


def test_amount_exactly_at_limit_is_allowed(policy_data):
    policy_data = PolicyInput(
        **{
            **policy_data.__dict__,
            "amount_minor": 500000,
        }
    )

    result = evaluate_policy(policy_data)

    assert result.decision == "ALLOW"


def test_negative_amount_is_denied(policy_data):
    policy_data = PolicyInput(
        **{
            **policy_data.__dict__,
            "amount_minor": -100,
        }
    )

    result = evaluate_policy(policy_data)

    assert result.decision == "DENY"
    assert result.reason_code == "INVALID_AMOUNT"
