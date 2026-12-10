
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import URL

from app.core.config import settings
from app.db.base import Base

# Import all models so their tables and foreign keys are registered.
import app.modules.organisations.models
import app.modules.users.models
import app.modules.agents.models
import app.modules.support_cases.models
import app.modules.orders.models
import app.modules.authority.models
import app.modules.authority.permissions
import app.modules.authority.amendments
import app.modules.delegation.models
import app.modules.authorization.models
import app.modules.enforcement.models
import app.modules.revocation.models
import app.modules.orders.refunds
import app.modules.audit.models


TEST_DATABASE_NAME = "cyber03_test_db"

TEST_DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=settings.DB_USER,
    password=settings.DB_PASSWORD,
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    database=TEST_DATABASE_NAME,
)


@pytest.fixture(scope="session")
def test_engine():
    if TEST_DATABASE_URL.database != TEST_DATABASE_NAME:
        raise RuntimeError(
            "Refusing to run tests against a non-test database."
        )

    engine = create_engine(
        TEST_DATABASE_URL,
        pool_pre_ping=True,
    )

    try:
        Base.metadata.create_all(engine)
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()

    TestSession = sessionmaker(
        bind=connection,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    session = TestSession()

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
