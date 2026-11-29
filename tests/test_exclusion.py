from datetime import date, datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from app.models import QuoteRuleSet


@pytest.fixture
def add_rule(db, audit):
    table = QuoteRuleSet.__table__

    def add(**overrides):
        values = {
            **audit, "name": "流萤测试价目", "version": 1, "status": "published",
            "effective_from": date(2030, 1, 1), "effective_to": date(2030, 2, 1),
            **overrides,
        }
        return db.scalar(insert(table).values(values).returning(table.c.id))

    return add


def test_overlapping_published_rejected(db, add_rule):
    add_rule()
    with pytest.raises(IntegrityError) as failure, db.begin_nested():
        add_rule(version=2, effective_from=date(2030, 1, 15), org_id=uuid4(), site_id=uuid4())
    assert failure.value.orig.sqlstate == "23P01"
    assert failure.value.orig.diag.constraint_name == "ex_quote_rule_set_published_dates"


def test_adjacent_published_allowed(add_rule):
    first = add_rule()
    assert add_rule(version=2, effective_from=date(2030, 2, 1), effective_to=None) != first


def test_open_ended_published_blocks_later_version(db, add_rule):
    add_rule(effective_to=None)
    with pytest.raises(IntegrityError) as failure, db.begin_nested():
        add_rule(version=2, effective_from=date(2030, 1, 20))
    assert failure.value.orig.sqlstate == "23P01"


@pytest.mark.parametrize("status", ["draft", "archived"])
def test_non_published_overlap_allowed(add_rule, status):
    first = add_rule()
    assert add_rule(version=2, status=status) != first


def test_different_name_overlap_allowed(add_rule):
    first = add_rule()
    assert add_rule(name="纸鹤测试价目") != first


def test_soft_deleted_overlap_allowed(add_rule):
    first = add_rule(deleted_at=datetime.now(timezone.utc))
    assert add_rule(version=2) != first
