
from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.modules.orders.models import OrderRecord


def test_order_table_registered():
    assert "order_records" in Base.metadata.tables


def test_order_primary_key():
    assert OrderRecord.__table__.primary_key.columns.keys() == ["id"]


def test_order_organisation_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in OrderRecord.__table__.columns
        for fk in column.foreign_keys
    }

    assert "organisations.id" in foreign_keys


def test_order_support_case_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in OrderRecord.__table__.columns
        for fk in column.foreign_keys
    }

    assert "support_cases.id" in foreign_keys


def test_order_reference_unique_per_organisation():
    constraints = [
        constraint
        for constraint in OrderRecord.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert any(
        set(constraint.columns.keys())
        == {"organisation_id", "order_reference"}
        for constraint in constraints
    )


def test_order_required_fields():
    required_fields = {
        "id",
        "organisation_id",
        "support_case_id",
        "order_reference",
        "amount_minor",
        "currency",
        "status",
        "created_at",
        "updated_at",
    }

    assert required_fields.issubset(
        OrderRecord.__table__.columns.keys()
    )
