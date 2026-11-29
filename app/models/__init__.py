from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index,
    Integer, Text, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB, ExcludeConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class BusinessFields:
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    org_id: Mapped[UUID]
    site_id: Mapped[UUID]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[UUID]
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuoteRuleSet(BusinessFields, Base):
    __tablename__ = "quote_rule_set"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'published', 'archived')", name="ck_quote_rule_set_status",
        ),
        CheckConstraint(
            "effective_to IS NULL OR effective_from < effective_to",
            name="ck_quote_rule_set_effective_range",
        ),
        ExcludeConstraint(
            ("name", "="),
            (text("daterange(effective_from, effective_to, '[)')"), "&&"),
            using="gist",
            where=text("status = 'published' AND deleted_at IS NULL"),
            name="ex_quote_rule_set_published_dates",
        ),
    )

    name: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    effective_from: Mapped[date] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    published_by: Mapped[UUID | None]
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class QuoteRuleItem(BusinessFields, Base):
    __tablename__ = "quote_rule_item"
    __table_args__ = (
        CheckConstraint(
            "category IN ('工位', '办公室', '会议室', '活动', '增值服务')", name="ck_quote_rule_item_category",
        ),
        CheckConstraint("unit IN ('月', '小时', '次', '年')", name="ck_quote_rule_item_unit"),
        CheckConstraint("unit_price_fen >= 0", name="ck_quote_rule_item_unit_price_fen"),
        CheckConstraint("tax_rate_bp BETWEEN 0 AND 10000", name="ck_quote_rule_item_tax_rate_bp"),
        Index(
            "uq_quote_rule_item_rule_set_id_item_code", "rule_set_id", "item_code",
            unique=True, postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    rule_set_id: Mapped[UUID] = mapped_column(ForeignKey("quote_rule_set.id"))
    item_code: Mapped[str] = mapped_column(Text)
    item_name: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(Text)
    unit_price_fen: Mapped[int] = mapped_column(BigInteger)
    min_qty: Mapped[int]
    max_qty: Mapped[int | None]
    tax_rate_bp: Mapped[int]
    allow_discount: Mapped[bool]


class QuoteTierPrice(BusinessFields, Base):
    __tablename__ = "quote_tier_price"
    __table_args__ = (
        CheckConstraint("qty_from <= qty_to", name="ck_quote_tier_price_qty_range"),
        CheckConstraint("unit_price_fen >= 0", name="ck_quote_tier_price_unit_price_fen"),
    )

    item_id: Mapped[UUID] = mapped_column(ForeignKey("quote_rule_item.id"))
    qty_from: Mapped[int]
    qty_to: Mapped[int]
    unit_price_fen: Mapped[int] = mapped_column(BigInteger)


class QuoteDiscountRule(BusinessFields, Base):
    __tablename__ = "quote_discount_rule"
    __table_args__ = (
        CheckConstraint(
            "type IN ('member_level', 'term_months', 'bundle')", name="ck_quote_discount_rule_type",
        ),
        CheckConstraint("discount_bp BETWEEN 0 AND 10000", name="ck_quote_discount_rule_discount_bp"),
        CheckConstraint("cap_bp BETWEEN 0 AND 10000", name="ck_quote_discount_rule_cap_bp"),
    )

    rule_set_id: Mapped[UUID] = mapped_column(ForeignKey("quote_rule_set.id"))
    type: Mapped[str] = mapped_column(Text)
    condition: Mapped[dict[str, Any]] = mapped_column(JSONB)
    discount_bp: Mapped[int]
    priority: Mapped[int]
    stackable: Mapped[bool]
    cap_bp: Mapped[int | None]


class Quote(BusinessFields, Base):
    __tablename__ = "quote"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'pending_approval', 'approved', 'sent', 'expired', 'void')",
            name="ck_quote_status",
        ),
        CheckConstraint(
            "(member_company_id IS NOT NULL) <> "
            r"(COALESCE(prospect_name ~ U&'[^[:space:]\0085\00A0\1680\2000-\200A"
            r"\2028\2029\202F\205F\3000]', FALSE))",
            name="ck_quote_party",
        ),
        CheckConstraint("subtotal_fen >= 0", name="ck_quote_subtotal_fen"),
        CheckConstraint("discount_fen >= 0", name="ck_quote_discount_fen"),
        CheckConstraint("tax_fen >= 0", name="ck_quote_tax_fen"),
        CheckConstraint("total_fen >= 0", name="ck_quote_total_fen"),
        Index("uq_quote_quote_no", "quote_no", unique=True, postgresql_where=text("deleted_at IS NULL")),
    )

    quote_no: Mapped[str] = mapped_column(Text)
    member_company_id: Mapped[UUID | None]
    prospect_name: Mapped[str | None] = mapped_column(Text)
    rule_set_id: Mapped[UUID] = mapped_column(ForeignKey("quote_rule_set.id"))
    rule_version: Mapped[int]
    status: Mapped[str] = mapped_column(Text)
    valid_until: Mapped[date] = mapped_column(Date)
    subtotal_fen: Mapped[int] = mapped_column(BigInteger)
    discount_fen: Mapped[int] = mapped_column(BigInteger)
    tax_fen: Mapped[int] = mapped_column(BigInteger)
    total_fen: Mapped[int] = mapped_column(BigInteger)
    calc_trace: Mapped[dict[str, Any]] = mapped_column(JSONB)


class QuoteLine(BusinessFields, Base):
    __tablename__ = "quote_line"
    __table_args__ = (
        CheckConstraint("unit_price_fen >= 0", name="ck_quote_line_unit_price_fen"),
        CheckConstraint("line_subtotal_fen >= 0", name="ck_quote_line_subtotal_fen"),
        CheckConstraint("line_discount_fen >= 0", name="ck_quote_line_discount_fen"),
        CheckConstraint("line_tax_fen >= 0", name="ck_quote_line_tax_fen"),
        CheckConstraint("line_total_fen >= 0", name="ck_quote_line_total_fen"),
    )

    quote_id: Mapped[UUID] = mapped_column(ForeignKey("quote.id"))
    item_code: Mapped[str] = mapped_column(Text)
    qty: Mapped[int]
    unit_price_fen: Mapped[int] = mapped_column(BigInteger)
    line_subtotal_fen: Mapped[int] = mapped_column(BigInteger)
    line_discount_fen: Mapped[int] = mapped_column(BigInteger)
    line_tax_fen: Mapped[int] = mapped_column(BigInteger)
    line_total_fen: Mapped[int] = mapped_column(BigInteger)
