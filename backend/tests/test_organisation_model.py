
from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.modules.organisations.models import Organisation


def test_organisation_table_registered():
    assert "organisations" in Base.metadata.tables


def test_organisation_primary_key():
    table = Organisation.__table__

    assert table.primary_key.columns.keys() == ["id"]


def test_organisation_slug_is_unique():
    table = Organisation.__table__

    unique_constraints = [
        constraint
        for constraint in table.constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert any(
        constraint.columns.keys() == ["slug"]
        for constraint in unique_constraints
    )


def test_organisation_has_required_fields():
    table = Organisation.__table__

    required_fields = {
        "id",
        "name",
        "slug",
        "status",
        "created_at",
        "updated_at",
    }

    assert required_fields.issubset(table.columns.keys())
