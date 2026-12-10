
from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.modules.authority.models import Authority


def test_authority_table_registered():
    assert "authorities" in Base.metadata.tables


def test_authority_primary_key():
    assert Authority.__table__.primary_key.columns.keys() == ["id"]


def test_authority_organisation_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in Authority.__table__.columns
        for fk in column.foreign_keys
    }

    assert "organisations.id" in foreign_keys


def test_authority_agent_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in Authority.__table__.columns
        for fk in column.foreign_keys
    }

    assert "agents.id" in foreign_keys


def test_authority_root_self_reference():
    foreign_keys = {
        fk.target_fullname
        for column in Authority.__table__.columns
        for fk in column.foreign_keys
    }

    assert "authorities.id" in foreign_keys


def test_authority_amendment_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in Authority.__table__.columns
        for fk in column.foreign_keys
    }

    assert "authority_amendments.id" in foreign_keys


def test_authority_required_fields():
    required = {
        "id",
        "organisation_id",
        "granted_to_agent_id",
        "root_authority_id",
        "source_amendment_id",
        "grant_type",
        "status",
        "valid_from",
        "expires_at",
        "created_at",
        "updated_at",
    }

    assert required.issubset(Authority.__table__.columns.keys())


def test_authority_source_amendment_is_unique():
    constraints = [
        c for c in Authority.__table__.constraints
        if isinstance(c, UniqueConstraint)
    ]

    assert any(
        c.columns.keys() == ["source_amendment_id"]
        for c in constraints
    )
