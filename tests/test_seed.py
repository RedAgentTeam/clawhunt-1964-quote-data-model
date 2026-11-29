from sqlalchemy import text

from app.seed import load_seed


def test_seed_item_count(db):
    counts = text("""
        SELECT (SELECT count(*) FROM quote_rule_item),
               (SELECT count(*) FROM quote_tier_price),
               (SELECT count(*) FROM quote_discount_rule)
    """)
    assert db.execute(counts).one() == (0, 0, 0)
    for _ in range(2):
        load_seed(db)
        assert db.execute(counts).one() == (12, 2, 3)

    assert set(db.scalars(text("SELECT DISTINCT category FROM quote_rule_item"))) == {
        "工位", "办公室", "会议室", "活动", "增值服务",
    }
    assert set(db.scalars(text("SELECT DISTINCT unit FROM quote_rule_item"))) == {"月", "小时", "次", "年"}
    assert set(db.scalars(text("SELECT type FROM quote_discount_rule"))) == {
        "member_level", "term_months", "bundle",
    }
