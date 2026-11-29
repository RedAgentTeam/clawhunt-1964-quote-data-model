from uuid import UUID, uuid4

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from app.models import Quote


@pytest.fixture
def add_quote(db, quote_values):
    table = Quote.__table__

    def add(member_company_id=None, prospect_name=None):
        return db.scalar(insert(table).values(
            **quote_values, member_company_id=member_company_id, prospect_name=prospect_name,
        ).returning(table.c.id))

    return add


def assert_party_rejected(db, add_quote, **party):
    with pytest.raises(IntegrityError) as failure, db.begin_nested():
        add_quote(**party)
    assert failure.value.orig.sqlstate == "23514"
    assert failure.value.orig.diag.constraint_name == "ck_quote_party"


def test_both_missing_rejected(db, add_quote):
    assert_party_rejected(db, add_quote)


def test_both_present_rejected(db, add_quote):
    assert_party_rejected(db, add_quote, member_company_id=uuid4(), prospect_name="纸鹤来访方")


def test_only_member_company_allowed(add_quote):
    assert isinstance(add_quote(member_company_id=uuid4()), UUID)


def test_only_prospect_allowed(add_quote):
    assert isinstance(add_quote(prospect_name="纸鹤来访方"), UUID)


@pytest.mark.parametrize("blank", ["", "   ", "\t \r\n", "\u00a0\u3000"])
def test_blank_prospect_counts_as_missing(db, add_quote, blank):
    assert_party_rejected(db, add_quote, prospect_name=blank)
    assert isinstance(add_quote(member_company_id=uuid4(), prospect_name=blank), UUID)
