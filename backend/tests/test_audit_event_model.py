
from app.db.base import Base
from app.modules.audit.models import AuditEvent


def test_audit_event_table_registered():
    assert "audit_events" in Base.metadata.tables


def test_audit_event_primary_key():
    table = Base.metadata.tables["audit_events"]

    assert table.primary_key.columns.keys() == ["id"]


def test_audit_event_required_columns():
    table = Base.metadata.tables["audit_events"]

    required = {
        "organisation_id",
        "actor_type",
        "actor_user_id",
        "actor_agent_id",
        "event_type",
        "entity_type",
        "entity_id",
        "details",
        "occurred_at",
        "created_at",
    }

    assert required.issubset(set(table.columns.keys()))


def test_audit_event_details_uses_jsonb():
    table = Base.metadata.tables["audit_events"]

    assert table.columns["details"].type.__class__.__name__ == "JSONB"


def test_audit_event_foreign_keys():
    table = Base.metadata.tables["audit_events"]

    foreign_key_tables = {
        foreign_key.column.table.name
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert {
        "organisations",
        "users",
        "agents",
    }.issubset(foreign_key_tables)


def test_audit_event_actor_references_are_optional():
    table = Base.metadata.tables["audit_events"]

    assert table.columns["actor_user_id"].nullable is True
    assert table.columns["actor_agent_id"].nullable is True


def test_audit_event_has_actor_constraints():
   table = Base.metadata.tables["audit_events"]

   constraint_names = {
        constraint.name
        for constraint in table.constraints
    }

   assert "ck_audit_events_valid_audit_actor_type" in constraint_names
   assert "ck_audit_events_valid_audit_actor_reference" in constraint_names


def test_audit_event_has_indexes():
    table = Base.metadata.tables["audit_events"]

    index_names = {
        index.name
        for index in table.indexes
    }

    assert "ix_audit_events_org_occurred" in index_names
    assert "ix_audit_events_entity" in index_names
