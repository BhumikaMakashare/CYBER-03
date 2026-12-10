
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class PolicyResult:
    decision: str
    reason_code: str
    reason_detail: str


@dataclass(frozen=True)
class PolicyInput:
    organisation_id: Any
    agent: Any
    authority: Any
    permissions: list[Any]
    action_type: str
    resource_type: str
    resource_id: str
    amount_minor: int | None = None
    root_authority: Any | None = None
    now: datetime | None = None


def evaluate_policy(data: PolicyInput) -> PolicyResult:
    """
    Pure, deterministic authorization evaluation.

    Assumes records have already been loaded from the database.
    Does not persist decisions or execute business actions.
    """

    now = data.now or datetime.now(timezone.utc)

    if data.agent is None or data.authority is None:
        return PolicyResult(
            "DENY",
            "IDENTITY_OR_AUTHORITY_MISSING",
            "Agent or authority record was not found.",
        )

    if data.agent.organisation_id != data.organisation_id:
        return PolicyResult(
            "DENY",
            "AGENT_ORGANISATION_MISMATCH",
            "Agent does not belong to the requested organisation.",
        )

    if data.authority.organisation_id != data.organisation_id:
        return PolicyResult(
            "DENY",
            "AUTHORITY_ORGANISATION_MISMATCH",
            "Authority does not belong to the requested organisation.",
        )

    if data.agent.status != "ACTIVE":
        return PolicyResult(
            "DENY",
            "AGENT_NOT_ACTIVE",
            "Agent is not active.",
        )

    if data.authority.granted_to_agent_id != data.agent.id:
        return PolicyResult(
            "DENY",
            "AUTHORITY_AGENT_MISMATCH",
            "Authority is not granted to this agent.",
        )

    if data.authority.status != "ACTIVE":
        return PolicyResult(
            "DENY",
            "AUTHORITY_NOT_ACTIVE",
            "Authority is not active.",
        )

    if now < data.authority.valid_from or now >= data.authority.expires_at:
        return PolicyResult(
            "DENY",
            "AUTHORITY_OUTSIDE_VALIDITY",
            "Authority is not currently within its validity period.",
        )

    if data.authority.grant_type == "ROOT":
        if data.authority.root_authority_id is not None:
            return PolicyResult(
                "DENY",
                "INVALID_ROOT_REFERENCE",
                "Root authority contains an unexpected root reference.",
            )
        root = data.authority

    elif data.authority.grant_type in ("DELEGATED", "AMENDMENT"):
        root = data.root_authority

        if root is None:
            return PolicyResult(
                "DENY",
                "ROOT_AUTHORITY_MISSING",
                "Derived authority has no loaded root authority.",
            )

        if root.id != data.authority.root_authority_id:
            return PolicyResult(
                "DENY",
                "ROOT_AUTHORITY_MISMATCH",
                "Loaded root does not match the authority's root reference.",
            )

        if root.organisation_id != data.organisation_id:
            return PolicyResult(
                "DENY",
                "ROOT_ORGANISATION_MISMATCH",
                "Root authority belongs to another organisation.",
            )

    else:
        return PolicyResult(
            "DENY",
            "INVALID_GRANT_TYPE",
            "Unknown authority grant type.",
        )

    if root.status != "ACTIVE":
        return PolicyResult(
            "DENY",
            "ROOT_AUTHORITY_NOT_ACTIVE",
            "Root authority is not active.",
        )

    if now < root.valid_from or now >= root.expires_at:
        return PolicyResult(
            "DENY",
            "ROOT_AUTHORITY_OUTSIDE_VALIDITY",
            "Root authority is outside its validity period.",
        )

    if data.authority.root_epoch != root.root_epoch:
        return PolicyResult(
            "DENY",
            "STALE_ROOT_EPOCH",
            "Derived authority has a stale root epoch.",
        )

    if data.amount_minor is not None and data.amount_minor < 0:
        return PolicyResult(
            "DENY",
            "INVALID_AMOUNT",
            "Requested amount cannot be negative.",
        )

    matching_permissions = [
        permission
        for permission in data.permissions
        if permission.authority_id == data.authority.id
        and permission.organisation_id == data.organisation_id
        and permission.action == data.action_type
        and permission.resource_type == data.resource_type
        and (
            permission.resource_id is None
            or permission.resource_id == data.resource_id
        )
    ]

    if not matching_permissions:
        return PolicyResult(
            "DENY",
            "PERMISSION_NOT_GRANTED",
            "No matching permission was found.",
        )

    if data.amount_minor is not None:
        limits = [
            permission.constraints.get("max_amount_minor")
            for permission in matching_permissions
            if permission.constraints
            and permission.constraints.get("max_amount_minor") is not None
        ]

        if limits and all(
            data.amount_minor > limit for limit in limits
        ):
            return PolicyResult(
                "NEEDS_APPROVAL",
                "AMOUNT_EXCEEDS_AUTHORITY",
                "Requested amount exceeds the permitted amount limit.",
            )

    return PolicyResult(
        "ALLOW",
        "AUTHORITY_VALID",
        "Agent has valid authority for the requested action.",
    )
