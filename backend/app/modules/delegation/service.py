
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class DelegationResult:
    allowed: bool
    reason_code: str
    reason_detail: str


@dataclass(frozen=True)
class DelegationInput:
    organisation_id: Any
    parent_authority: Any
    parent_permissions: list[Any]
    delegator_agent: Any
    delegatee_agent: Any
    requested_permissions: list[dict[str, Any]]
    requested_expiry: datetime
    root_authority: Any | None = None
    source_amendment: Any | None = None
    now: datetime | None = None


def validate_delegation(data: DelegationInput) -> DelegationResult:
    """
    Validate whether requested child permissions are a safe subset
    of the supplied parent authority permissions.

    Validates:
    - Agent identity and organisation isolation.
    - Parent authority ownership, status and validity.
    - Root authority identity, status, validity and epoch.
    - Approved amendment origin for amendment-derived authority.
    - Explicit permission to delegate.
    - Resource and permission constraint inheritance.

    This function validates only. It does not create database records,
    persist delegations, or write audit events.

    The caller must load the supplied records from a trusted database
    session and enforce transactional consistency.
    """

    now = data.now or datetime.now(timezone.utc)
    parent = data.parent_authority

    # 1. Required records
    if parent is None or data.delegator_agent is None:
        return DelegationResult(
            False,
            "PARENT_OR_DELEGATOR_MISSING",
            "Parent authority or delegator was not found.",
        )

    if data.delegatee_agent is None:
        return DelegationResult(
            False,
            "DELEGATEE_MISSING",
            "Delegatee agent was not found.",
        )

    # 2. Prevent self-delegation
    if data.delegator_agent.id == data.delegatee_agent.id:
        return DelegationResult(
            False,
            "SELF_DELEGATION",
            "An agent cannot delegate authority to itself.",
        )

    # 3. Organisation isolation
    if (
        parent.organisation_id != data.organisation_id
        or data.delegator_agent.organisation_id != data.organisation_id
        or data.delegatee_agent.organisation_id != data.organisation_id
    ):
        return DelegationResult(
            False,
            "ORGANISATION_MISMATCH",
            "All delegation participants must belong to the same organisation.",
        )

    # 4. Agent status
    if data.delegator_agent.status != "ACTIVE":
        return DelegationResult(
            False,
            "DELEGATOR_NOT_ACTIVE",
            "Delegating agent is not active.",
        )

    if data.delegatee_agent.status != "ACTIVE":
        return DelegationResult(
            False,
            "DELEGATEE_NOT_ACTIVE",
            "Receiving agent is not active.",
        )

    # 5. Parent authority ownership
    if parent.granted_to_agent_id != data.delegator_agent.id:
        return DelegationResult(
            False,
            "PARENT_OWNER_MISMATCH",
            "Parent authority is not owned by the delegating agent.",
        )

    # 6. Parent authority status
    if parent.status != "ACTIVE":
        return DelegationResult(
            False,
            "PARENT_NOT_ACTIVE",
            "Parent authority is not active.",
        )

    # 7. Validate timestamps
    if (
        parent.valid_from.tzinfo is None
        or parent.valid_from.utcoffset() is None
        or parent.expires_at.tzinfo is None
        or parent.expires_at.utcoffset() is None
        or now.tzinfo is None
        or now.utcoffset() is None
    ):
        return DelegationResult(
            False,
            "INVALID_AUTHORITY_TIMEZONE",
            "Authority and evaluation timestamps must be timezone-aware.",
        )

    if now < parent.valid_from or now >= parent.expires_at:
        return DelegationResult(
            False,
            "PARENT_OUTSIDE_VALIDITY",
            "Parent authority is outside its validity period.",
        )

    # 8. Validate the root authority chain
    if parent.grant_type == "ROOT":

        if (
            parent.root_authority_id is not None
            or parent.source_amendment_id is not None
        ):
            return DelegationResult(
                False,
                "INVALID_ROOT_REFERENCE",
                "Root authority must not reference another root or amendment.",
            )

        root = parent

    elif parent.grant_type in ("DELEGATED", "AMENDMENT"):

        root = data.root_authority

        if root is None:
            return DelegationResult(
                False,
                "ROOT_AUTHORITY_MISSING",
                "Derived authority requires its root authority record.",
            )

        if (
            root.id != parent.root_authority_id
            or root.organisation_id != data.organisation_id
        ):
            return DelegationResult(
                False,
                "ROOT_AUTHORITY_MISMATCH",
                "Supplied root does not match the parent's root reference.",
            )

    else:
        return DelegationResult(
            False,
            "INVALID_GRANT_TYPE",
            "Parent authority has an unsupported grant type.",
        )

    # 9. Verify that the referenced root is genuinely a root
    if (
        root.grant_type != "ROOT"
        or root.root_authority_id is not None
        or root.source_amendment_id is not None
        or root.organisation_id != data.organisation_id
    ):
        return DelegationResult(
            False,
            "INVALID_ROOT_AUTHORITY",
            "Referenced authority is not a valid root authority.",
        )

    if root.status != "ACTIVE":
        return DelegationResult(
            False,
            "ROOT_AUTHORITY_NOT_ACTIVE",
            "Root authority is not active.",
        )

    if (
        root.valid_from.tzinfo is None
        or root.valid_from.utcoffset() is None
        or root.expires_at.tzinfo is None
        or root.expires_at.utcoffset() is None
    ):
        return DelegationResult(
            False,
            "INVALID_ROOT_TIMEZONE",
            "Root validity timestamps must be timezone-aware.",
        )

    if now < root.valid_from or now >= root.expires_at:
        return DelegationResult(
            False,
            "ROOT_AUTHORITY_OUTSIDE_VALIDITY",
            "Root authority is outside its validity period.",
        )

    # 10. Validate root epoch
    if (
        not isinstance(parent.root_epoch, int)
        or isinstance(parent.root_epoch, bool)
        or not isinstance(root.root_epoch, int)
        or isinstance(root.root_epoch, bool)
        or parent.root_epoch < 0
        or root.root_epoch < 0
        or parent.root_epoch != root.root_epoch
    ):
        return DelegationResult(
            False,
            "STALE_ROOT_EPOCH",
            "Parent authority has an invalid or stale root epoch.",
        )

    # 11. Validate amendment origin
    if parent.grant_type == "AMENDMENT":

        amendment = data.source_amendment

        if amendment is None:
            return DelegationResult(
                False,
                "AMENDMENT_MISSING",
                "Amendment-derived authority requires its amendment record.",
            )

        if (
            amendment.id != parent.source_amendment_id
            or amendment.organisation_id != data.organisation_id
            or amendment.root_authority_id != root.id
            or amendment.status != "APPROVED"
        ):
            return DelegationResult(
                False,
                "AMENDMENT_NOT_VALID",
                "Source amendment is not approved or does not match the root.",
            )

    elif parent.source_amendment_id is not None:
        return DelegationResult(
            False,
            "INVALID_AMENDMENT_REFERENCE",
            "Non-amendment authority cannot reference an amendment.",
        )

    # 12. Validate requested expiry
    if (
        data.requested_expiry.tzinfo is None
        or data.requested_expiry.utcoffset() is None
        or data.requested_expiry <= now
    ):
        return DelegationResult(
            False,
            "INVALID_EXPIRY",
            "Requested expiry must be timezone-aware and in the future.",
        )

    if data.requested_expiry > parent.expires_at:
        return DelegationResult(
            False,
            "EXPIRY_EXCEEDS_PARENT",
            "Child authority cannot outlive its parent.",
        )

    if data.requested_expiry > root.expires_at:
        return DelegationResult(
            False,
            "EXPIRY_EXCEEDS_ROOT",
            "Child authority cannot outlive its root authority.",
        )

    # 13. Require at least one requested permission
    if not data.requested_permissions:
        return DelegationResult(
            False,
            "EMPTY_DELEGATION",
            "At least one permission must be requested.",
        )

    # 14. Validate every requested permission
    for requested in data.requested_permissions:

        if not isinstance(requested, dict):
            return DelegationResult(
                False,
                "INVALID_PERMISSION_FORMAT",
                "Each requested permission must be a dictionary.",
            )

        action = requested.get("action")
        resource_type = requested.get("resource_type")
        resource_id = requested.get("resource_id")
        requested_constraints = requested.get("constraints")

        if requested_constraints is None:
            requested_constraints = {}

        if not isinstance(requested_constraints, dict):
            return DelegationResult(
                False,
                "INVALID_CONSTRAINT_FORMAT",
                "Permission constraints must be a dictionary.",
            )

        # A child cannot automatically receive onward delegation rights.
        if requested_constraints.get("delegable") is True:
            return DelegationResult(
                False,
                "DELEGATION_RIGHT_NOT_INHERITED",
                "Child authority cannot inherit delegation rights automatically.",
            )

        # 15. Find matching parent permissions that explicitly
        # permit delegation.
        delegable_permissions = [
            permission
            for permission in data.parent_permissions
            if (
                permission.authority_id == parent.id
                and permission.organisation_id == data.organisation_id
                and permission.action == action
                and permission.resource_type == resource_type
                and (
                    permission.resource_id is None
                    or permission.resource_id == resource_id
                )
                and isinstance(permission.constraints, dict)
                and permission.constraints.get("delegable") is True
            )
        ]

        if not delegable_permissions:
            return DelegationResult(
                False,
                "DELEGATION_NOT_PERMITTED",
                "Parent permission does not explicitly allow delegation.",
            )

        # 16. Validate resource scope and constraints against
        # the same delegable parent permissions.
        matching_permissions = delegable_permissions

        if not matching_permissions:
            return DelegationResult(
                False,
                "PERMISSION_EXCEEDS_PARENT",
                "Requested permission is outside the parent's scope.",
            )

        parent_resource_scopes = [
            permission.resource_id
            for permission in matching_permissions
        ]

        if (
            resource_id is None
            and not any(scope is None for scope in parent_resource_scopes)
        ):
            return DelegationResult(
                False,
                "RESOURCE_SCOPE_EXCEEDS_PARENT",
                "Child resource scope is wider than the parent's scope.",
            )

        covered_by_parent = False

        for permission in matching_permissions:

            parent_constraints = permission.constraints

            if not isinstance(parent_constraints, dict):
                continue

            constraints_valid = True

            # Delegation capability is not copied to the child.
            inherited_constraints = {
                key: value
                for key, value in parent_constraints.items()
                if key != "delegable"
            }

            # Every actual parent restriction must remain in the child.
            for key, parent_value in inherited_constraints.items():

                if key not in requested_constraints:
                    constraints_valid = False
                    break

                child_value = requested_constraints[key]

                if key == "max_amount_minor":

                    if (
                        not isinstance(parent_value, int)
                        or isinstance(parent_value, bool)
                        or not isinstance(child_value, int)
                        or isinstance(child_value, bool)
                        or parent_value < 0
                        or child_value < 0
                        or child_value > parent_value
                    ):
                        constraints_valid = False
                        break

                elif child_value != parent_value:
                    constraints_valid = False
                    break

            if constraints_valid:
                covered_by_parent = True
                break

        if not covered_by_parent:
            return DelegationResult(
                False,
                "CONSTRAINT_EXCEEDS_PARENT",
                "Requested constraints exceed or omit restrictions from the parent.",
            )

    # 17. All requested permissions passed validation.
    return DelegationResult(
        True,
        "DELEGATION_VALID",
        "Requested child permissions are within the supplied parent permissions.",
    )
