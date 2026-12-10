
from sqlalchemy import UniqueConstraint

from app.db.base import Base
from app.modules.support_cases.models import SupportCase


def test_support_case_table_registered():
    assert "support_cases" in Base.metadata.tables


def test_support_case_primary_key():
    assert SupportCase.__table__.primary_key.columns.keys() == ["id"]


def test_support_case_organisation_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in SupportCase.__table__.columns
        for fk in column.foreign_keys
    }

    assert "organisations.id" in foreign_keys


def test_case_reference_unique_per_organisation():
    constraints = [
        constraint
        for constraint in SupportCase.__table__.constraints
        if isinstance(constraint, UniqueConstraint)
    ]

    assert any(
        set(constraint.columns.keys())
        == {"organisation_id", "case_reference"}
        for constraint in constraints
    )


def test_support_case_required_fields():
    required_fields = {
        "id",
        "organisation_id",
        "case_reference",
        "customer_reference",
        "subject",
        "status",
        "created_at",
        "updated_at",
    }

    assert required_fields.issubset(
        SupportCase.__table__.columns.keys()
    )
