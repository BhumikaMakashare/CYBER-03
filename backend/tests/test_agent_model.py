
from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.modules.agents.models import Agent


def test_agent_table_registered():
    assert "agents" in Base.metadata.tables


def test_agent_primary_key():
    assert Agent.__table__.primary_key.columns.keys() == ["id"]


def test_agent_organisation_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in Agent.__table__.columns
        for fk in column.foreign_keys
    }

    assert "organisations.id" in foreign_keys


def test_agent_key_unique_per_organisation():
    constraints = [
        c for c in Agent.__table__.constraints
        if isinstance(c, UniqueConstraint)
    ]

    assert any(
        set(c.columns.keys()) == {"organisation_id", "agent_key"}
        for c in constraints
    )


def test_agent_required_fields():
    required = {
        "id",
        "organisation_id",
        "name",
        "agent_key",
        "agent_type",
        "status",
        "created_at",
        "updated_at",
    }

    assert required.issubset(Agent.__table__.columns.keys())
