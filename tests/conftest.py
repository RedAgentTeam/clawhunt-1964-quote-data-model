from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import insert, text

from app.db import database_engine
from app.models import QuoteRuleSet

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def engine():
    engine = database_engine()
    try:
        with engine.connect() as connection:
            number = int(connection.scalar(text("SHOW server_version_num")))
            assert 160000 <= number < 170000, f"PostgreSQL 16 required, got {number}"
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def migration(engine):
    schema = f"quote_test_{uuid4().hex}"
    with engine.connect() as connection, connection.begin() as transaction:
        extension_schema = connection.scalar(text("""
            SELECT n.nspname
            FROM pg_extension AS e JOIN pg_namespace AS n ON n.oid = e.extnamespace
            WHERE e.extname = 'btree_gist'
        """))
        path = [schema]
        if extension_schema is not None:
            path.append(extension_schema)
        search_path = ", ".join(engine.dialect.identifier_preparer.quote_identifier(name) for name in path)
        connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
        connection.exec_driver_sql(f"SET LOCAL search_path TO {search_path}")
        config = Config(str(ROOT / "alembic.ini"))
        config.attributes.update(
            connection=connection, configure_logger=False, version_table_schema=schema,
        )
        try:
            yield connection, config, schema
        finally:
            transaction.rollback()


@pytest.fixture
def db(migration):
    connection, config, _ = migration
    command.upgrade(config, "head")
    return connection


@pytest.fixture
def audit():
    return {key: uuid4() for key in ("org_id", "site_id", "created_by")}


@pytest.fixture
def rule_set_id(db, audit):
    table = QuoteRuleSet.__table__
    return db.scalar(insert(table).values(
        **audit, name="浮灯测试规则", version=1, status="draft",
        effective_from=date(2030, 1, 1),
    ).returning(table.c.id))


@pytest.fixture
def quote_values(audit, rule_set_id):
    return {
        **audit, "quote_no": "FIC-Q-001", "rule_set_id": rule_set_id, "rule_version": 1,
        "status": "draft", "valid_until": date(2030, 2, 1), "subtotal_fen": 10000,
        "discount_fen": 0, "tax_fen": 600, "total_fen": 10600, "calc_trace": {},
    }
