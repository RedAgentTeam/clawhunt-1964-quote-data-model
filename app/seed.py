"""Import one fictional price list. Run with python -m app.seed."""

from datetime import date
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection

from app.db import database_engine
from app.models import QuoteDiscountRule, QuoteRuleItem, QuoteRuleSet, QuoteTierPrice


ITEMS = (
    ("D01", "流萤共享工位", "工位", "月", 48000),
    ("D02", "纸鹤固定工位", "工位", "月", 68000),
    ("D03", "星砂静音工位", "工位", "小时", 2400),
    ("O01", "云岛双人办公室", "办公室", "月", 198000),
    ("O02", "月岬四人办公室", "办公室", "月", 358000),
    ("M01", "浮灯小会议室", "会议室", "小时", 8800),
    ("M02", "回声圆桌会议室", "会议室", "小时", 12800),
    ("M03", "白帆演示会议室", "会议室", "小时", 16800),
    ("E01", "纸风车夜读场", "活动", "次", 29000),
    ("E02", "云阶交流沙龙", "活动", "次", 46000),
    ("S01", "星匣储物服务", "增值服务", "年", 24000),
    ("S02", "折纸设备借用", "增值服务", "次", 1600),
)

DISCOUNTS = (
    ("member_level", {"level": "星砂"}, 500, 10, True, 500),
    ("term_months", {"min_months": 6}, 800, 20, True, 800),
    ("bundle", {"item_codes": ["D01", "S01"]}, 1000, 30, False, 1000),
)


def seed_id(key: str):
    return uuid5(NAMESPACE_URL, f"urn:fictional:quote-data-model:1964:{key}")


def load_seed(connection: Connection) -> None:
    """Insert in dependency order inside the caller's transaction."""
    audit = {field: seed_id(field) for field in ("org_id", "site_id", "created_by")}
    rule_set_id = seed_id("rule-set")

    def insert_rows(model, rows):
        table = model.__table__
        statement = insert(table).values([{**audit, **row} for row in rows])
        connection.execute(statement.on_conflict_do_nothing(index_elements=[table.c.id]))

    insert_rows(QuoteRuleSet, [{
        "id": rule_set_id, "name": "星砂空间演示价目", "version": 1,
        "status": "draft", "effective_from": date(2030, 1, 1),
    }])
    insert_rows(QuoteRuleItem, [
        {
            "id": seed_id(f"item:{code}"), "rule_set_id": rule_set_id,
            "item_code": code, "item_name": name, "category": category,
            "unit": unit, "unit_price_fen": price, "min_qty": 1, "max_qty": 100,
            "tax_rate_bp": 600, "allow_discount": True,
        }
        for code, name, category, unit, price in ITEMS
    ])
    insert_rows(QuoteTierPrice, [
        {
            "id": seed_id(f"tier:D01:{start}"), "item_id": seed_id("item:D01"),
            "qty_from": start, "qty_to": end, "unit_price_fen": price,
        }
        for start, end, price in [(5, 9, 45000), (10, 20, 42000)]
    ])
    insert_rows(QuoteDiscountRule, [
        {
            "id": seed_id(f"discount:{kind}"), "rule_set_id": rule_set_id,
            "type": kind, "condition": condition, "discount_bp": basis_points,
            "priority": priority, "stackable": stackable, "cap_bp": cap,
        }
        for kind, condition, basis_points, priority, stackable, cap in DISCOUNTS
    ])


def main() -> None:
    engine = database_engine()
    try:
        with engine.begin() as connection:
            load_seed(connection)
    finally:
        engine.dispose()
    print("Seed import committed.")


if __name__ == "__main__":
    main()
