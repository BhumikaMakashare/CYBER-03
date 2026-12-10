
from app.db.base import Base
from app.modules.authority.amendments import AuthorityAmendment


def test_authority_amendment_table_registered():
    assert "authority_amendments" in Base.metadata.tables


def test_authority_amendment_has_primary_key():
    table = Base.metadata.tables["authority_amendments"]

    assert table.primary_key.columns.keys() == ["id"]


def test_authority_amendment_has_required_columns():
    table = Base.metadata.tables["authority_amendments"]

    required_columns = {
        "organisation_id",
        "root_authority_id",
        "requesting_agent_id",
        "requested_scope",
        "reason",
        "status",
        "reviewed_by_user_id",
        "reviewed_at",
        "created_at",
    }

    assert required_columns.issubset(set(table.columns.keys()))


def test_authority_amendment_has_jsonb_scope():
    table = Base.metadata.tables["authority_amendments"]

    assert table.columns["requested_scope"].type.__class__.__name__ == "JSONB"


def test_authority_amendment_has_foreign_keys():
    table = Base.metadata.tables["authority_amendments"]

    foreign_key_columns = {
        column.name
        for column in table.columns
        if column.foreign_keys
    }

    assert {
        "organisation_id",
        "root_authority_id",
        "requesting_agent_id",
        "reviewed_by_user_id",
    }.issubset(foreign_key_columns)
