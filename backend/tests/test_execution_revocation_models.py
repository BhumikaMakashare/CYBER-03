
from app.db.base import Base
from app.modules.enforcement.models import PendingEffect
from app.modules.revocation.models import Revocation
from app.modules.orders.refunds import RefundTransaction


def test_pending_effect_table_registered():
    assert "pending_effects" in Base.metadata.tables


def test_pending_effect_has_required_columns():
    table = Base.metadata.tables["pending_effects"]

    required = {
        "organisation_id",
        "action_request_id",
        "status",
        "scheduled_at",
        "executed_at",
        "created_at",
    }

    assert required.issubset(set(table.columns.keys()))


def test_pending_effect_has_unique_action_request():
    table = Base.metadata.tables["pending_effects"]

    constraints = {
        constraint.name
        for constraint in table.constraints
    }

    assert "uq_pending_effects_action_request_id" in constraints


def test_pending_effect_references_action_request():
    table = Base.metadata.tables["pending_effects"]

    foreign_key_tables = {
        foreign_key.column.table.name
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert "action_requests" in foreign_key_tables


def test_revocation_table_registered():
    assert "revocations" in Base.metadata.tables


def test_revocation_has_required_columns():
    table = Base.metadata.tables["revocations"]

    required = {
        "organisation_id",
        "root_authority_id",
        "revoked_by_user_id",
        "reason",
        "revocation_epoch",
        "created_at",
    }

    assert required.issubset(set(table.columns.keys()))


def test_revocation_has_one_record_per_root():
    table = Base.metadata.tables["revocations"]

    constraints = {
        constraint.name
        for constraint in table.constraints
    }

    assert "uq_revocations_root_authority_id" in constraints


def test_revocation_references_root_authority_and_reviewer():
    table = Base.metadata.tables["revocations"]

    foreign_key_tables = {
        foreign_key.column.table.name
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert {"authorities", "users"}.issubset(foreign_key_tables)


def test_refund_transaction_table_registered():
    assert "refund_transactions" in Base.metadata.tables


def test_refund_transaction_has_required_columns():
    table = Base.metadata.tables["refund_transactions"]

    required = {
        "organisation_id",
        "order_id",
        "action_request_id",
        "amount_minor",
        "status",
        "created_at",
        "updated_at",
    }

    assert required.issubset(set(table.columns.keys()))


def test_refund_transaction_has_one_record_per_action_request():
    table = Base.metadata.tables["refund_transactions"]

    constraints = {
        constraint.name
        for constraint in table.constraints
    }

    assert "uq_refund_transactions_action_request_id" in constraints


def test_refund_transaction_references_order_and_action_request():
    table = Base.metadata.tables["refund_transactions"]

    foreign_key_tables = {
        foreign_key.column.table.name
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert {"order_records", "action_requests"}.issubset(foreign_key_tables)
