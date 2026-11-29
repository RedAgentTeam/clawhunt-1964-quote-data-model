# 测试记录

- Python 3.13.5，Debian GNU/Linux 13（x86_64）。
- Alembic 1.20.1、SQLAlchemy 2.1.9、psycopg 3.3.9、pytest 9.2.0。
- 数据库主机为 `/var/run/postgresql`，使用专用空库（peer 认证，无密码）。
- PostgreSQL `SELECT version()`：PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit。
- 测试时间 2026-11-29 09:10:17（北京时间）。
- `pytest -v`：**29 passed，0 failed**。种子两次导入后 SQL 计数均为 12 / 2 / 3。Alembic 往返与两次 `alembic check` 退出码均为 0。
- 相对初版的两处最小修正（不改变表结构）：
  1. `alembic/env.py`：`alembic check` 在隔离 schema 测试中忽略 `alembic_version` 表。否则检查会把版本表当成待删除的漂移。
  2. `tests/test_migration.py`：把对 `capsys` 的依赖改为捕获 `Config.stdout`，因为 Alembic 在 fixture 里提前绑定了 stdout。
- 以下为本次完整命令输出。pytest 输出里的解释器路径已写成 `.venv/bin/python3`，rootdir 写成 `.`。

## pytest -v

```text
============================= test session starts ==============================
platform linux -- Python 3.13.5, pytest-9.2.0, pluggy-1.7.0 -- .venv/bin/python3
cachedir: .pytest_cache
rootdir: .
configfile: pyproject.toml
testpaths: tests
collecting ... collected 29 items

tests/test_er_doc.py::test_er_tables_and_columns_match_models PASSED     [  3%]
tests/test_exclusion.py::test_overlapping_published_rejected PASSED      [  6%]
tests/test_exclusion.py::test_adjacent_published_allowed PASSED          [ 10%]
tests/test_exclusion.py::test_open_ended_published_blocks_later_version PASSED [ 13%]
tests/test_exclusion.py::test_non_published_overlap_allowed[draft] PASSED [ 17%]
tests/test_exclusion.py::test_non_published_overlap_allowed[archived] PASSED [ 20%]
tests/test_exclusion.py::test_different_name_overlap_allowed PASSED      [ 24%]
tests/test_exclusion.py::test_soft_deleted_overlap_allowed PASSED        [ 27%]
tests/test_migration.py::test_upgrade_downgrade_roundtrip PASSED         [ 31%]
tests/test_migration.py::test_alembic_check_no_drift PASSED              [ 34%]
tests/test_quote_party.py::test_both_missing_rejected PASSED             [ 37%]
tests/test_quote_party.py::test_both_present_rejected PASSED             [ 41%]
tests/test_quote_party.py::test_only_member_company_allowed PASSED       [ 44%]
tests/test_quote_party.py::test_only_prospect_allowed PASSED             [ 48%]
tests/test_quote_party.py::test_blank_prospect_counts_as_missing[] PASSED [ 51%]
tests/test_quote_party.py::test_blank_prospect_counts_as_missing[   ] PASSED [ 55%]
tests/test_quote_party.py::test_blank_prospect_counts_as_missing[\t \r\n] PASSED [ 58%]
tests/test_quote_party.py::test_blank_prospect_counts_as_missing[\xa0\u3000] PASSED [ 62%]
tests/test_schema.py::test_column_types_and_audit_defaults PASSED        [ 65%]
tests/test_schema.py::test_database_has_model_check_constraints PASSED   [ 68%]
tests/test_schema.py::test_partial_unique_excludes_deleted_rows[Quote-quote_values-uq_quote_quote_no] PASSED [ 72%]
tests/test_schema.py::test_partial_unique_excludes_deleted_rows[QuoteRuleItem-item_values-uq_quote_rule_item_rule_set_id_item_code] PASSED [ 75%]
tests/test_schema.py::test_rule_item_checks[category-desk-ck_quote_rule_item_category] PASSED [ 79%]
tests/test_schema.py::test_rule_item_checks[unit-month-ck_quote_rule_item_unit] PASSED [ 82%]
tests/test_schema.py::test_rule_item_checks[unit_price_fen--1-ck_quote_rule_item_unit_price_fen] PASSED [ 86%]
tests/test_schema.py::test_rule_item_checks[tax_rate_bp--1-ck_quote_rule_item_tax_rate_bp] PASSED [ 89%]
tests/test_schema.py::test_rule_item_checks[tax_rate_bp-10001-ck_quote_rule_item_tax_rate_bp] PASSED [ 93%]
tests/test_schema.py::test_offline_migration_ddl_matches_models PASSED   [ 96%]
tests/test_seed.py::test_seed_item_count PASSED                          [100%]

============================== 29 passed in 1.18s ==============================
```

## 两次种子导入与 SQL 计数

```text
======= seed run 1 =======
Seed import committed.
exit=0
 items | tiers | discounts 
-------+-------+-----------
    12 |     2 |         3
(1 row)

======= seed run 2 =======
Seed import committed.
exit=0
 items | tiers | discounts 
-------+-------+-----------
    12 |     2 |         3
(1 row)
```
