"""Create six quote tables and their PostgreSQL constraints."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def _business_columns():
    return (
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        'quote_rule_set',
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('effective_from', sa.Date(), nullable=False),
        sa.Column('effective_to', sa.Date(), nullable=True),
        sa.Column('published_by', sa.Uuid(), nullable=True),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        *_business_columns(),
        postgresql.ExcludeConstraint(
            (sa.column("name"), "="),
            (sa.text("daterange(effective_from, effective_to, '[)')"), "&&"),
            where=sa.text("status = 'published' AND deleted_at IS NULL"),
            using="gist", name="ex_quote_rule_set_published_dates",
        ),
        sa.CheckConstraint("status IN ('draft', 'published', 'archived')", name='ck_quote_rule_set_status'),
        sa.CheckConstraint('effective_to IS NULL OR effective_from < effective_to', name='ck_quote_rule_set_effective_range'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'quote',
        sa.Column('quote_no', sa.Text(), nullable=False),
        sa.Column('member_company_id', sa.Uuid(), nullable=True),
        sa.Column('prospect_name', sa.Text(), nullable=True),
        sa.Column('rule_set_id', sa.Uuid(), nullable=False),
        sa.Column('rule_version', sa.Integer(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('valid_until', sa.Date(), nullable=False),
        sa.Column('subtotal_fen', sa.BigInteger(), nullable=False),
        sa.Column('discount_fen', sa.BigInteger(), nullable=False),
        sa.Column('tax_fen', sa.BigInteger(), nullable=False),
        sa.Column('total_fen', sa.BigInteger(), nullable=False),
        sa.Column('calc_trace', postgresql.JSONB(), nullable=False),
        *_business_columns(),
        sa.CheckConstraint(
            "(member_company_id IS NOT NULL) <> "
            r"(COALESCE(prospect_name ~ U&'[^[:space:]\0085\00A0\1680\2000-\200A"
            r"\2028\2029\202F\205F\3000]', FALSE))",
            name="ck_quote_party",
        ),
        sa.CheckConstraint("status IN ('draft', 'pending_approval', 'approved', 'sent', 'expired', 'void')", name='ck_quote_status'),
        sa.CheckConstraint('discount_fen >= 0', name='ck_quote_discount_fen'),
        sa.CheckConstraint('subtotal_fen >= 0', name='ck_quote_subtotal_fen'),
        sa.CheckConstraint('tax_fen >= 0', name='ck_quote_tax_fen'),
        sa.CheckConstraint('total_fen >= 0', name='ck_quote_total_fen'),
        sa.ForeignKeyConstraint(['rule_set_id'], ['quote_rule_set.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'quote_discount_rule',
        sa.Column('rule_set_id', sa.Uuid(), nullable=False),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('condition', postgresql.JSONB(), nullable=False),
        sa.Column('discount_bp', sa.Integer(), nullable=False),
        sa.Column('priority', sa.Integer(), nullable=False),
        sa.Column('stackable', sa.Boolean(), nullable=False),
        sa.Column('cap_bp', sa.Integer(), nullable=True),
        *_business_columns(),
        sa.CheckConstraint("type IN ('member_level', 'term_months', 'bundle')", name='ck_quote_discount_rule_type'),
        sa.CheckConstraint('cap_bp BETWEEN 0 AND 10000', name='ck_quote_discount_rule_cap_bp'),
        sa.CheckConstraint('discount_bp BETWEEN 0 AND 10000', name='ck_quote_discount_rule_discount_bp'),
        sa.ForeignKeyConstraint(['rule_set_id'], ['quote_rule_set.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'quote_rule_item',
        sa.Column('rule_set_id', sa.Uuid(), nullable=False),
        sa.Column('item_code', sa.Text(), nullable=False),
        sa.Column('item_name', sa.Text(), nullable=False),
        sa.Column('category', sa.Text(), nullable=False),
        sa.Column('unit', sa.Text(), nullable=False),
        sa.Column('unit_price_fen', sa.BigInteger(), nullable=False),
        sa.Column('min_qty', sa.Integer(), nullable=False),
        sa.Column('max_qty', sa.Integer(), nullable=True),
        sa.Column('tax_rate_bp', sa.Integer(), nullable=False),
        sa.Column('allow_discount', sa.Boolean(), nullable=False),
        *_business_columns(),
        sa.CheckConstraint("category IN ('工位', '办公室', '会议室', '活动', '增值服务')", name='ck_quote_rule_item_category'),
        sa.CheckConstraint("unit IN ('月', '小时', '次', '年')", name='ck_quote_rule_item_unit'),
        sa.CheckConstraint('tax_rate_bp BETWEEN 0 AND 10000', name='ck_quote_rule_item_tax_rate_bp'),
        sa.CheckConstraint('unit_price_fen >= 0', name='ck_quote_rule_item_unit_price_fen'),
        sa.ForeignKeyConstraint(['rule_set_id'], ['quote_rule_set.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'quote_line',
        sa.Column('quote_id', sa.Uuid(), nullable=False),
        sa.Column('item_code', sa.Text(), nullable=False),
        sa.Column('qty', sa.Integer(), nullable=False),
        sa.Column('unit_price_fen', sa.BigInteger(), nullable=False),
        sa.Column('line_subtotal_fen', sa.BigInteger(), nullable=False),
        sa.Column('line_discount_fen', sa.BigInteger(), nullable=False),
        sa.Column('line_tax_fen', sa.BigInteger(), nullable=False),
        sa.Column('line_total_fen', sa.BigInteger(), nullable=False),
        *_business_columns(),
        sa.CheckConstraint('line_discount_fen >= 0', name='ck_quote_line_discount_fen'),
        sa.CheckConstraint('line_subtotal_fen >= 0', name='ck_quote_line_subtotal_fen'),
        sa.CheckConstraint('line_tax_fen >= 0', name='ck_quote_line_tax_fen'),
        sa.CheckConstraint('line_total_fen >= 0', name='ck_quote_line_total_fen'),
        sa.CheckConstraint('unit_price_fen >= 0', name='ck_quote_line_unit_price_fen'),
        sa.ForeignKeyConstraint(['quote_id'], ['quote.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'quote_tier_price',
        sa.Column('item_id', sa.Uuid(), nullable=False),
        sa.Column('qty_from', sa.Integer(), nullable=False),
        sa.Column('qty_to', sa.Integer(), nullable=False),
        sa.Column('unit_price_fen', sa.BigInteger(), nullable=False),
        *_business_columns(),
        sa.CheckConstraint('qty_from <= qty_to', name='ck_quote_tier_price_qty_range'),
        sa.CheckConstraint('unit_price_fen >= 0', name='ck_quote_tier_price_unit_price_fen'),
        sa.ForeignKeyConstraint(['item_id'], ['quote_rule_item.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_index(
        'uq_quote_quote_no', 'quote', ['quote_no'],
        unique=True, postgresql_where=sa.text('deleted_at IS NULL'),
    )
    op.create_index(
        'uq_quote_rule_item_rule_set_id_item_code', 'quote_rule_item', ['rule_set_id', 'item_code'],
        unique=True, postgresql_where=sa.text('deleted_at IS NULL'),
    )


def downgrade():
    # btree_gist is shared across the database and may predate this revision.
    op.drop_table("quote_tier_price")
    op.drop_table("quote_line")
    op.drop_table("quote_rule_item")
    op.drop_table("quote_discount_rule")
    op.drop_table("quote")
    op.drop_table("quote_rule_set")
