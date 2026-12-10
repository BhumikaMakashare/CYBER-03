
from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.modules.users.models import User


def test_user_table_registered():
    assert "users" in Base.metadata.tables


def test_user_primary_key():
    table = User.__table__

    assert table.primary_key.columns.keys() == ["id"]


def test_user_organisation_foreign_key():
    table = User.__table__

    foreign_keys = {
        foreign_key.target_fullname
        for column in table.columns
        for foreign_key in column.foreign_keys
    }

    assert "organisations.id" in foreign_keys


def test_user_email_unique_per_organisation():
    table = User.__table__

    constraints = [
        constraint
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert any(
        set(constraint.columns.keys())
        == {"organisation_id", "email"}
        for constraint in constraints
    )


def test_user_required_fields():
    table = User.__table__

    required_fields = {
        "id",
        "organisation_id",
        "full_name",
        "email",
        "role",
        "status",
        "created_at",
        "updated_at",
    }

    assert required_fields.issubset(table.columns.keys())
