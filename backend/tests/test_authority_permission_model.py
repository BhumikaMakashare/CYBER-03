
from app.db.base import Base
from app.modules.authority.permissions import AuthorityPermission


def test_permission_table_registered():
    assert "authority_permissions" in Base.metadata.tables


def test_permission_primary_key():
    assert AuthorityPermission.__table__.primary_key.columns.keys() == ["id"]


def test_permission_authority_foreign_key():
    foreign_keys = {
        fk.target_fullname
        for column in AuthorityPermission.__table__.columns
        for fk in column.foreign_keys
    }

    assert "authorities.id" in foreign_keys


def test_permission_required_fields():
    required = {
        "id",
        "authority_id",
        "action",
        "resource_type",
        "resource_id",
        "constraints",
    }

    assert required.issubset(
        AuthorityPermission.__table__.columns.keys()
    )
