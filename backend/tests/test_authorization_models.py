
from app.db.base import Base
from app.modules.authorization.models import (
    ActionRequest,
    AuthorizationDecision,
)


def test_action_request_table_registered():
    assert "action_requests" in Base.metadata.tables


def test_action_request_primary_key():
    table = Base.metadata.tables["action_requests"]

    assert table.primary_key.columns.keys() == ["id"]


def test_action_request_required_columns():
    table = Base.metadata.tables["action_requests"]

    required = {
        "organisation_id",
        "agent_id",
        "support_case_id",
        "action_type",
        "amount_minor",
        "payload",
        "idempotency_key",
        "created_at",
    }

    assert required.issubset(set(table.columns.keys()))


def test_action_request_idempotency_constraint():
    table = Base.metadata.tables["action_requests"]

    constraints = {
        constraint.name
        for constraint in table.constraints
    }

    assert "uq_action_requests_org_idempotency" in constraints


def test_action_request_has_jsonb_payload():
    table = Base.metadata.tables["action_requests"]

    assert table.columns["payload"].type.__class__.__name__ == "JSONB"


def test_action_request_foreign_keys():
    table = Base.metadata.tables["action_requests"]

    foreign_keys = {
        foreign_key.column.table.name
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert {
        "organisations",
        "agents",
        "support_cases",
    }.issubset(foreign_keys)


def test_authorization_decision_table_registered():
    assert "authorization_decisions" in Base.metadata.tables


def test_authorization_decision_primary_key():
    table = Base.metadata.tables["authorization_decisions"]

    assert table.primary_key.columns.keys() == ["id"]


def test_authorization_decision_required_columns():
    table = Base.metadata.tables["authorization_decisions"]

    required = {
        "organisation_id",
        "action_request_id",
        "authority_id",
        "decision",
        "reason_code",
        "reason_detail",
        "root_epoch",
        "created_at",
    }

    assert required.issubset(set(table.columns.keys()))


def test_authorization_decision_foreign_keys():
    table = Base.metadata.tables["authorization_decisions"]

    foreign_keys = {
        foreign_key.column.table.name
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert {
        "organisations",
        "action_requests",
        "authorities",
    }.issubset(foreign_keys)


def test_authorization_decision_authority_is_optional():
    table = Base.metadata.tables["authorization_decisions"]

    assert table.columns["authority_id"].nullable is True


def test_authorization_decision_has_root_epoch():
    table = Base.metadata.tables["authorization_decisions"]

    assert table.columns["root_epoch"].type.__class__.__name__ == "Integer"
