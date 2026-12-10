
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.delegation.service import (
    DelegationInput,
    validate_delegation,
)


@pytest.fixture
def delegation_data():
    organisation_id = uuid4()
    parent_id = uuid4()
    delegator_id = uuid4()
    delegatee_id = uuid4()
    now = datetime.now(timezone.utc)

    parent = SimpleNamespace(
        id=parent_id,
        organisation_id=organisation_id,
        granted_to_agent_id=delegator_id,
        grant_type="ROOT",
        root_authority_id=None,
        source_amendment_id=None,
        root_epoch=0,
        status="ACTIVE",
        valid_from=now - timedelta(hours=1),
        expires_at=now + timedelta(days=5),
    )

    delegator = SimpleNamespace(
        id=delegator_id,
        organisation_id=organisation_id,
        status="ACTIVE",
    )

    delegatee = SimpleNamespace(
        id=delegatee_id,
        organisation_id=organisation_id,
        status="ACTIVE",
    )

    parent_permission = SimpleNamespace(
        authority_id=parent_id,
        organisation_id=organisation_id,
        action="refund:request",
        resource_type="ORDER",
        resource_id="ORD-501",
        constraints={
            "max_amount_minor": 500000,
            "delegable": True,
        },
    )

    return {
        "organisation_id": organisation_id,
        "parent_authority": parent,
        "parent_permissions": [parent_permission],
        "delegator_agent": delegator,
        "delegatee_agent": delegatee,
        "requested_permissions": [
            {
                "action": "refund:request",
                "resource_type": "ORDER",
                "resource_id": "ORD-501",
                "constraints": {
                    "max_amount_minor": 300000,
                },
            }
        ],
        "requested_expiry": now + timedelta(days=2),
        "now": now,
    }


def run_validation(data):
    return validate_delegation(DelegationInput(**data))


def make_derived_authority(delegation_data, grant_type="DELEGATED"):
    """Create a derived parent authority and its separate root."""

    now = delegation_data["now"]
    organisation_id = delegation_data["organisation_id"]
    parent = delegation_data["parent_authority"]

    root = SimpleNamespace(
        id=uuid4(),
        organisation_id=organisation_id,
        grant_type="ROOT",
        root_authority_id=None,
        source_amendment_id=None,
        root_epoch=0,
        status="ACTIVE",
        valid_from=now - timedelta(hours=1),
        expires_at=now + timedelta(days=5),
    )

    parent.grant_type = grant_type
    parent.root_authority_id = root.id
    parent.root_epoch = root.root_epoch

    if grant_type == "AMENDMENT":
        parent.source_amendment_id = uuid4()
    else:
        parent.source_amendment_id = None

    delegation_data["root_authority"] = root

    return root


# --------------------------------------------------
# Basic delegation validation
# --------------------------------------------------


def test_valid_delegation_is_allowed(delegation_data):
    result = run_validation(delegation_data)

    assert result.allowed is True
    assert result.reason_code == "DELEGATION_VALID"


def test_self_delegation_is_rejected(delegation_data):
    delegation_data["delegatee_agent"] = (
        delegation_data["delegator_agent"]
    )

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "SELF_DELEGATION"


def test_organisation_mismatch_is_rejected(delegation_data):
    delegation_data["delegatee_agent"].organisation_id = uuid4()

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "ORGANISATION_MISMATCH"


def test_inactive_parent_is_rejected(delegation_data):
    delegation_data["parent_authority"].status = "REVOKED"

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "PARENT_NOT_ACTIVE"


def test_inactive_delegatee_is_rejected(delegation_data):
    delegation_data["delegatee_agent"].status = "INACTIVE"

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "DELEGATEE_NOT_ACTIVE"


def test_parent_owner_mismatch_is_rejected(delegation_data):
    delegation_data["parent_authority"].granted_to_agent_id = uuid4()

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "PARENT_OWNER_MISMATCH"


def test_child_expiry_beyond_parent_is_rejected(delegation_data):
    delegation_data["requested_expiry"] = (
        delegation_data["parent_authority"].expires_at
        + timedelta(days=1)
    )

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "EXPIRY_EXCEEDS_PARENT"


def test_missing_parent_permission_is_rejected(delegation_data):
    delegation_data["parent_permissions"] = []

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "DELEGATION_NOT_PERMITTED"


def test_excessive_child_amount_is_rejected(delegation_data):
    delegation_data["requested_permissions"][0]["constraints"][
        "max_amount_minor"
    ] = 800000

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "CONSTRAINT_EXCEEDS_PARENT"


def test_omitting_parent_constraint_is_rejected(delegation_data):
    delegation_data["requested_permissions"][0]["constraints"] = {}

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "CONSTRAINT_EXCEEDS_PARENT"


def test_child_cannot_widen_resource_scope(delegation_data):
    delegation_data["requested_permissions"][0]["resource_id"] = None

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "DELEGATION_NOT_PERMITTED"


def test_child_can_receive_narrower_amount_limit(delegation_data):
    delegation_data["requested_permissions"][0]["constraints"][
        "max_amount_minor"
    ] = 200000

    result = run_validation(delegation_data)

    assert result.allowed is True
    assert result.reason_code == "DELEGATION_VALID"


def test_empty_delegation_is_rejected(delegation_data):
    delegation_data["requested_permissions"] = []

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "EMPTY_DELEGATION"


def test_naive_requested_expiry_is_rejected(delegation_data):
    delegation_data["requested_expiry"] = datetime.now()

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "INVALID_EXPIRY"


# --------------------------------------------------
# Explicit delegation permission
# --------------------------------------------------


def test_delegation_without_explicit_permission_is_rejected(
    delegation_data,
):
    delegation_data["parent_permissions"][0].constraints = {
        "max_amount_minor": 500000,
    }

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "DELEGATION_NOT_PERMITTED"


def test_child_cannot_inherit_delegation_right(delegation_data):
    delegation_data["requested_permissions"][0]["constraints"][
        "delegable"
    ] = True

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "DELEGATION_RIGHT_NOT_INHERITED"


def test_invalid_delegable_value_is_rejected(delegation_data):
    delegation_data["parent_permissions"][0].constraints[
        "delegable"
    ] = "true"

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "DELEGATION_NOT_PERMITTED"


# --------------------------------------------------
# Root authority validation
# --------------------------------------------------


def test_derived_authority_without_root_is_rejected(delegation_data):
    parent = delegation_data["parent_authority"]
    parent.grant_type = "DELEGATED"
    parent.root_authority_id = uuid4()

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "ROOT_AUTHORITY_MISSING"


def test_root_organisation_mismatch_is_rejected(delegation_data):
    root = make_derived_authority(delegation_data)
    root.organisation_id = uuid4()

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "ROOT_AUTHORITY_MISMATCH"


def test_revoked_root_is_rejected(delegation_data):
    root = make_derived_authority(delegation_data)
    root.status = "REVOKED"

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "ROOT_AUTHORITY_NOT_ACTIVE"


def test_stale_root_epoch_is_rejected(delegation_data):
    make_derived_authority(delegation_data)
    delegation_data["parent_authority"].root_epoch = 1

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "STALE_ROOT_EPOCH"


def test_invalid_root_grant_type_is_rejected(delegation_data):
    root = make_derived_authority(delegation_data)
    root.grant_type = "DELEGATED"

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "INVALID_ROOT_AUTHORITY"


def test_child_cannot_outlive_root(delegation_data):
    root = make_derived_authority(delegation_data)

    root.expires_at = delegation_data["now"] + timedelta(days=3)
    delegation_data["parent_authority"].expires_at = (
        delegation_data["now"] + timedelta(days=6)
    )
    delegation_data["requested_expiry"] = (
        delegation_data["now"] + timedelta(days=4)
    )

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "EXPIRY_EXCEEDS_ROOT"


# --------------------------------------------------
# Amendment authority validation
# --------------------------------------------------


def test_amendment_authority_requires_amendment_record(
    delegation_data,
):
    make_derived_authority(delegation_data, "AMENDMENT")

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "AMENDMENT_MISSING"


def test_unapproved_amendment_is_rejected(delegation_data):
    root = make_derived_authority(delegation_data, "AMENDMENT")
    parent = delegation_data["parent_authority"]

    amendment = SimpleNamespace(
        id=parent.source_amendment_id,
        organisation_id=delegation_data["organisation_id"],
        root_authority_id=root.id,
        status="PENDING",
    )

    delegation_data["source_amendment"] = amendment

    result = run_validation(delegation_data)

    assert result.allowed is False
    assert result.reason_code == "AMENDMENT_NOT_VALID"


def test_approved_amendment_with_matching_root_is_accepted(
    delegation_data,
):
    root = make_derived_authority(delegation_data, "AMENDMENT")
    parent = delegation_data["parent_authority"]

    amendment = SimpleNamespace(
        id=parent.source_amendment_id,
        organisation_id=delegation_data["organisation_id"],
        root_authority_id=root.id,
        status="APPROVED",
    )

    delegation_data["source_amendment"] = amendment

    result = run_validation(delegation_data)

    assert result.allowed is True
    assert result.reason_code == "DELEGATION_VALID"
