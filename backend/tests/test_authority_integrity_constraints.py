
from sqlalchemy import ForeignKeyConstraint, UniqueConstraint

from app.db.base import Base

# Import all related models to register their tables.
from app.modules.agents.models import Agent
from app.modules.users.models import User
from app.modules.authority.models import Authority
from app.modules.authority.permissions import AuthorityPermission
from app.modules.authority.amendments import AuthorityAmendment
from app.modules.delegation.models import Delegation


def test_agent_has_composite_tenant_key():
    constraints = Agent.__table__.constraints

    assert any(
        isinstance(item, UniqueConstraint)
        and tuple(column.name for column in item.columns)
        == ("id", "organisation_id")
        for item in constraints
    )


def test_user_has_composite_tenant_key():
    constraints = User.__table__.constraints

    assert any(
        isinstance(item, UniqueConstraint)
        and tuple(column.name for column in item.columns)
        == ("id", "organisation_id")
        for item in constraints
    )


def test_authority_has_composite_agent_reference():
    constraints = Authority.__table__.foreign_key_constraints

    assert any(
        tuple(element.parent.name for element in item.elements)
        == ("granted_to_agent_id", "organisation_id")
        for item in constraints
    )


def test_authority_has_root_epoch():
    assert "root_epoch" in Authority.__table__.columns
    assert Authority.__table__.columns["root_epoch"].nullable is False


def test_authority_permission_has_organisation_id():
    assert "organisation_id" in AuthorityPermission.__table__.columns


def test_authority_amendment_has_composite_root_reference():
    constraints = AuthorityAmendment.__table__.foreign_key_constraints

    assert any(
        tuple(element.parent.name for element in item.elements)
        == ("root_authority_id", "organisation_id")
        for item in constraints
    )


def test_delegation_has_parent_owner_constraint():
    constraints = Delegation.__table__.foreign_key_constraints

    assert any(
        item.name == "fk_delegations_parent_owner"
        for item in constraints
    )


def test_delegation_has_child_owner_constraint():
    constraints = Delegation.__table__.foreign_key_constraints

    assert any(
        item.name == "fk_delegations_child_owner"
        for item in constraints
    )


def test_all_authority_batch_tables_are_registered():
    expected = {
        "agents",
        "users",
        "authorities",
        "authority_permissions",
        "authority_amendments",
        "delegations",
    }

    assert expected.issubset(set(Base.metadata.tables.keys()))
