
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.db.session import Base, DATABASE_URL
# Import all models so Alembic registers every table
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

# Alembic configuration
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Use the application's PostgreSQL connection settings
database_url = DATABASE_URL.render_as_string(
    hide_password=False
)

config.set_main_option(
    "sqlalchemy.url",
    database_url.replace("%", "%%")
)


# SQLAlchemy metadata for future migrations
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
