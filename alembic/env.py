from logging.config import fileConfig

from alembic import context

from app.db import database_engine, database_url
from app.models import Base

config = context.config
if config.config_file_name and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def include_object(object_, name, type_, reflected, compare_to):
    # Alembic's version table is not a business model. Isolated-schema tests
    # otherwise make `alembic check` try to drop alembic_version.
    if type_ == "table" and name == "alembic_version":
        return False
    return True


def run_migrations(connection=None):
    context.configure(
        connection=connection,
        dialect_name="postgresql",
        target_metadata=Base.metadata,
        compare_server_default=True,
        version_table_schema=config.attributes.get("version_table_schema"),
        literal_binds=connection is None,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    database_url()
    run_migrations()
elif (connection := config.attributes.get("connection")) is not None:
    run_migrations(connection)
else:
    engine = database_engine()
    try:
        with engine.connect() as connection:
            run_migrations(connection)
    finally:
        engine.dispose()
