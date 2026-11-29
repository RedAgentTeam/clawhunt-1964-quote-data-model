from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import CheckConstraint, insert, inspect, text, update
from sqlalchemy.dialects.postgresql import dialect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.schema import CreateIndex, CreateTable

from app.models import Base, Quote, QuoteRuleItem

AUDIT_TYPES = {
    "id": "uuid", "org_id": "uuid", "site_id": "uuid", "created_by": "uuid",
    "created_at": "timestamp with time zone", "updated_at": "timestamp with time zone",
    "deleted_at": "timestamp with time zone",
}


def test_column_types_and_audit_defaults(db):
    rows = db.execute(text("""
        SELECT table_name, column_name, data_type, column_default
        FROM information_schema.columns
        WHERE table_schema = current_schema()
    """))
    columns = {(row.table_name, row.column_name): row for row in rows}
    for table in Base.metadata.tables.values():
        actual = {name for table_name, name in columns if table_name == table.name}
        assert actual == set(table.columns.keys())
        for name, expected in AUDIT_TYPES.items():
            assert columns[table.name, name].data_type == expected
        assert columns[table.name, "id"].column_default == "gen_random_uuid()"
        for column in table.columns:
            name = column.name
            if name.endswith("_fen"):
                assert columns[table.name, name].data_type == "bigint"
            if name.endswith("_bp") or name in {"version", "rule_version"}:
                assert columns[table.name, name].data_type == "integer"
    for name in ("effective_from", "effective_to"):
        assert columns["quote_rule_set", name].data_type == "date"
    assert columns["quote_discount_rule", "condition"].data_type == "jsonb"
    assert columns["quote", "calc_trace"].data_type == "jsonb"


def test_database_has_model_check_constraints(db):
    inspector = inspect(db)
    for table in Base.metadata.tables.values():
        expected = {c.name for c in table.constraints if isinstance(c, CheckConstraint)}
        reflected = {c["name"] for c in inspector.get_check_constraints(table.name)}
        assert reflected == expected


@pytest.fixture
def item_values(audit, rule_set_id):
    return {
        **audit, "rule_set_id": rule_set_id, "item_code": "FIC-I-001",
        "item_name": "流萤测试工位", "category": "工位", "unit": "月",
        "unit_price_fen": 10000, "min_qty": 1, "tax_rate_bp": 600, "allow_discount": True,
    }


@pytest.mark.parametrize(
    ("model", "values_fixture", "constraint_name"),
    [
        (Quote, "quote_values", "uq_quote_quote_no"),
        (QuoteRuleItem, "item_values", "uq_quote_rule_item_rule_set_id_item_code"),
    ],
)
def test_partial_unique_excludes_deleted_rows(db, request, model, values_fixture, constraint_name):
    table = model.__table__
    values = request.getfixturevalue(values_fixture)
    if model is Quote:
        values = {**values, "prospect_name": "纸鹤来访方"}

    statement = insert(table).values(values).returning(table.c.id)
    first_id = db.scalar(statement)
    with pytest.raises(IntegrityError) as failure, db.begin_nested():
        db.execute(statement)
    assert failure.value.orig.sqlstate == "23505"
    assert failure.value.orig.diag.constraint_name == constraint_name

    db.execute(update(table).where(table.c.id == first_id).values(deleted_at=datetime.now(timezone.utc)))
    assert db.scalar(statement) != first_id


@pytest.mark.parametrize(
    ("field", "value", "constraint"),
    [
        ("category", "desk", "ck_quote_rule_item_category"),
        ("unit", "month", "ck_quote_rule_item_unit"),
        ("unit_price_fen", -1, "ck_quote_rule_item_unit_price_fen"),
        ("tax_rate_bp", -1, "ck_quote_rule_item_tax_rate_bp"),
        ("tax_rate_bp", 10001, "ck_quote_rule_item_tax_rate_bp"),
    ],
)
def test_rule_item_checks(db, item_values, field, value, constraint):
    with pytest.raises(IntegrityError) as failure, db.begin_nested():
        db.execute(insert(QuoteRuleItem.__table__).values({**item_values, field: value}))
    assert failure.value.orig.sqlstate == "23514"
    assert failure.value.orig.diag.constraint_name == constraint


def test_offline_migration_ddl_matches_models(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@127.0.0.1:5432/quote_test")
    output = StringIO()
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"), output_buffer=output)
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head", sql=True)
    upgrade_sql = output.getvalue()
    assert upgrade_sql.index("CREATE EXTENSION IF NOT EXISTS btree_gist;") < upgrade_sql.index(
        "CREATE TABLE quote_rule_set",
    )

    pg = dialect()
    for table in Base.metadata.sorted_tables:
        marker = f"CREATE TABLE {table.name} ("
        migration_body = upgrade_sql.split(marker, 1)[1].split("\n);", 1)[0]
        model_sql = str(CreateTable(table).compile(dialect=pg))
        model_body = model_sql.split(marker, 1)[1].split("\n)", 1)[0]
        assert ddl_lines(migration_body) == ddl_lines(model_body), table.name
        for index in table.indexes:
            assert f"{CreateIndex(index).compile(dialect=pg)};" in upgrade_sql

    output.seek(0)
    output.truncate()
    command.downgrade(config, "head:base", sql=True)
    dropped = [
        line.removeprefix("DROP TABLE ").removesuffix(";")
        for line in output.getvalue().splitlines()
        if line.startswith("DROP TABLE quote")
    ]
    assert dropped == [table.name for table in reversed(Base.metadata.sorted_tables)]


def ddl_lines(body):
    return sorted(line.strip().rstrip(",") for line in body.splitlines() if line.strip())
