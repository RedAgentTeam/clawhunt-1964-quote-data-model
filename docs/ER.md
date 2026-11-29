# 报价数据 ER 图

PK 表示主键，FK 表示本单建立的外键。每条子表记录关联一个父表记录。

```mermaid
erDiagram
    quote_rule_set {
        text name
        integer version
        text status
        date effective_from
        date effective_to
        uuid published_by
        timestamptz published_at
        uuid id PK
        uuid org_id
        uuid site_id
        timestamptz created_at
        uuid created_by
        timestamptz updated_at
        timestamptz deleted_at
    }
    quote {
        text quote_no
        uuid member_company_id
        text prospect_name
        uuid rule_set_id FK
        integer rule_version
        text status
        date valid_until
        bigint subtotal_fen
        bigint discount_fen
        bigint tax_fen
        bigint total_fen
        jsonb calc_trace
        uuid id PK
        uuid org_id
        uuid site_id
        timestamptz created_at
        uuid created_by
        timestamptz updated_at
        timestamptz deleted_at
    }
    quote_discount_rule {
        uuid rule_set_id FK
        text type
        jsonb condition
        integer discount_bp
        integer priority
        boolean stackable
        integer cap_bp
        uuid id PK
        uuid org_id
        uuid site_id
        timestamptz created_at
        uuid created_by
        timestamptz updated_at
        timestamptz deleted_at
    }
    quote_rule_item {
        uuid rule_set_id FK
        text item_code
        text item_name
        text category
        text unit
        bigint unit_price_fen
        integer min_qty
        integer max_qty
        integer tax_rate_bp
        boolean allow_discount
        uuid id PK
        uuid org_id
        uuid site_id
        timestamptz created_at
        uuid created_by
        timestamptz updated_at
        timestamptz deleted_at
    }
    quote_line {
        uuid quote_id FK
        text item_code
        integer qty
        bigint unit_price_fen
        bigint line_subtotal_fen
        bigint line_discount_fen
        bigint line_tax_fen
        bigint line_total_fen
        uuid id PK
        uuid org_id
        uuid site_id
        timestamptz created_at
        uuid created_by
        timestamptz updated_at
        timestamptz deleted_at
    }
    quote_tier_price {
        uuid item_id FK
        integer qty_from
        integer qty_to
        bigint unit_price_fen
        uuid id PK
        uuid org_id
        uuid site_id
        timestamptz created_at
        uuid created_by
        timestamptz updated_at
        timestamptz deleted_at
    }
    quote_rule_set ||--o{ quote_rule_item : "定义服务项"
    quote_rule_item ||--o{ quote_tier_price : "定义阶梯价"
    quote_rule_set ||--o{ quote_discount_rule : "定义折扣"
    quote_rule_set ||--o{ quote : "应用规则版本"
    quote ||--o{ quote_line : "包含明细"
```
