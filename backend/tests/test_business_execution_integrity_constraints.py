
from app.modules.support_cases.models import SupportCase
from app.modules.orders.models import OrderRecord
from app.modules.authorization.models import ActionRequest, AuthorizationDecision
from app.modules.enforcement.models import PendingEffect
from app.modules.revocation.models import Revocation
from app.modules.orders.refunds import RefundTransaction
from app.modules.audit.models import AuditEvent


def constraint_columns(model, constraint_name):
    for constraint in model.__table__.constraints:
        if constraint.name == constraint_name:
            return tuple(column.name for column in constraint.columns)

    raise AssertionError(
        f"Constraint {constraint_name} not found on {model.__tablename__}"
    )


def foreign_key_columns(model, constraint_name):
    for constraint in model.__table__.constraints:
        if constraint.name == constraint_name:
            return (
                tuple(element.parent.name for element in constraint.elements),
                tuple(element.target_fullname for element in constraint.elements),
            )

    raise AssertionError(
        f"Foreign key {constraint_name} not found on {model.__tablename__}"
    )


def test_support_case_has_tenant_composite_key():
    assert constraint_columns(
        SupportCase,
        "uq_support_cases_id_organisation",
    ) == ("id", "organisation_id")


def test_order_has_tenant_and_case_composite_keys():
    assert constraint_columns(
        OrderRecord,
        "uq_order_records_id_organisation",
    ) == ("id", "organisation_id")

    assert constraint_columns(
        OrderRecord,
        "uq_order_records_id_org_case",
    ) == ("id", "organisation_id", "support_case_id")


def test_order_case_reference_is_tenant_scoped():
    columns, targets = foreign_key_columns(
        OrderRecord,
        "fk_order_records_case_organisation",
    )

    assert columns == ("support_case_id", "organisation_id")
    assert targets == (
        "support_cases.id",
        "support_cases.organisation_id",
    )


def test_action_request_has_tenant_and_case_composite_keys():
    assert constraint_columns(
        ActionRequest,
        "uq_action_requests_id_organisation",
    ) == ("id", "organisation_id")

    assert constraint_columns(
        ActionRequest,
        "uq_action_requests_id_org_case",
    ) == ("id", "organisation_id", "support_case_id")


def test_action_request_agent_and_case_are_tenant_scoped():
    agent_columns, agent_targets = foreign_key_columns(
        ActionRequest,
        "fk_action_requests_agent_organisation",
    )

    case_columns, case_targets = foreign_key_columns(
        ActionRequest,
        "fk_action_requests_case_organisation",
    )

    assert agent_columns == ("agent_id", "organisation_id")
    assert agent_targets == (
        "agents.id",
        "agents.organisation_id",
    )

    assert case_columns == ("support_case_id", "organisation_id")
    assert case_targets == (
        "support_cases.id",
        "support_cases.organisation_id",
    )


def test_authorization_decision_references_same_tenant():
    request_columns, request_targets = foreign_key_columns(
        AuthorizationDecision,
        "fk_authorization_decisions_request_organisation",
    )

    authority_columns, authority_targets = foreign_key_columns(
        AuthorizationDecision,
        "fk_authorization_decisions_authority_organisation",
    )

    assert request_columns == ("action_request_id", "organisation_id")
    assert request_targets == (
        "action_requests.id",
        "action_requests.organisation_id",
    )

    assert authority_columns == ("authority_id", "organisation_id")
    assert authority_targets == (
        "authorities.id",
        "authorities.organisation_id",
    )


def test_pending_effect_has_one_request_per_organisation():
    assert constraint_columns(
        PendingEffect,
        "uq_pending_effects_org_action_request",
    ) == ("organisation_id", "action_request_id")

    columns, targets = foreign_key_columns(
        PendingEffect,
        "fk_pending_effects_request_organisation",
    )

    assert columns == ("action_request_id", "organisation_id")
    assert targets == (
        "action_requests.id",
        "action_requests.organisation_id",
    )


def test_revocation_references_same_tenant_authority_and_user():
    authority_columns, authority_targets = foreign_key_columns(
        Revocation,
        "fk_revocations_root_organisation",
    )

    user_columns, user_targets = foreign_key_columns(
        Revocation,
        "fk_revocations_user_organisation",
    )

    assert authority_columns == ("root_authority_id", "organisation_id")
    assert authority_targets == (
        "authorities.id",
        "authorities.organisation_id",
    )

    assert user_columns == ("revoked_by_user_id", "organisation_id")
    assert user_targets == (
        "users.id",
        "users.organisation_id",
    )


def test_refund_is_tied_to_same_order_and_request_case():
    order_columns, order_targets = foreign_key_columns(
        RefundTransaction,
        "fk_refund_transactions_order_case_organisation",
    )

    request_columns, request_targets = foreign_key_columns(
        RefundTransaction,
        "fk_refund_transactions_request_case_organisation",
    )

    expected_columns = (
        "order_id",
        "organisation_id",
        "support_case_id",
    )

    expected_targets = (
        "order_records.id",
        "order_records.organisation_id",
        "order_records.support_case_id",
    )

    assert order_columns == expected_columns
    assert order_targets == expected_targets

    assert request_columns == (
        "action_request_id",
        "organisation_id",
        "support_case_id",
    )
    assert request_targets == (
        "action_requests.id",
        "action_requests.organisation_id",
        "action_requests.support_case_id",
    )


def test_audit_actor_references_are_tenant_scoped():
    user_columns, user_targets = foreign_key_columns(
        AuditEvent,
        "fk_audit_events_user_organisation",
    )

    agent_columns, agent_targets = foreign_key_columns(
        AuditEvent,
        "fk_audit_events_agent_organisation",
    )

    assert user_columns == ("actor_user_id", "organisation_id")
    assert user_targets == (
        "users.id",
        "users.organisation_id",
    )

    assert agent_columns == ("actor_agent_id", "organisation_id")
    assert agent_targets == (
        "agents.id",
        "agents.organisation_id",
    )
