from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import get_settings
from app.core.test_database import (
    assert_connected_to_test_database,
    load_test_database_url,
)
from app.db.base import Base

# Import all model modules here so Alembic can detect them for autogenerate.
import app.models  # noqa: F401

# Alembic Config object: gives access to values in alembic.ini.
config = context.config

# Explicitly opt in to the test database with: alembic -x database=test ...
# The test URL must pass the fail-closed guard in app.core.test_database.
x_database = context.get_x_argument(as_dictionary=True).get("database")
if x_database is None:
    use_test_database = False
elif x_database == "test":
    use_test_database = True
else:
    # Unknown values (for example a typo) fail closed instead of silently
    # falling back to the development database.
    raise ValueError(
        "Unsupported Alembic -x database value. Use '-x database=test' for the "
        "test database, or omit the option for the development database."
    )

if use_test_database:
    # Raises if TEST_DATABASE_URL is missing or unsafe. No fallback to DATABASE_URL.
    database_url = load_test_database_url()
else:
    # Development default: DATABASE_URL from backend/.env through app settings.
    database_url = get_settings().DATABASE_URL

# "%%" escapes "%" because configparser treats it as interpolation.
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

# Configure Python logging from alembic.ini.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Base.metadata holds every table defined by models that inherit from Base.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (emit SQL without a live connection)."""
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
    """Run migrations in 'online' mode (connect to the database)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        if use_test_database:
            assert_connected_to_test_database(connection)
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()
        # SQLAlchemy 2 rolls back an uncommitted connection on close, so commit
        # explicitly. Without this, a successful run leaves no tables behind.
        connection.commit()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
