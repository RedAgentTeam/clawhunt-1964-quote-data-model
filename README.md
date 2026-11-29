# 报价规则与报价单数据模型

工单 #1964（S5-DOC-029）。包含 SQLAlchemy 2 模型、一个 Alembic 迁移、虚构种子数据、[Mermaid ER 图](docs/ER.md)和 pytest。计算引擎、HTTP 接口、前端、Excel 导入、DOCX/PDF 渲染和审批流在本单范围之外。

## 环境与安装

- Python 3.11+。本机验证使用 Python 3.13.5。
- 本机 PostgreSQL 16，数据库编码 UTF-8。使用账号有目标数据库的连接、建表和建 schema 权限，并能执行 `CREATE EXTENSION IF NOT EXISTS btree_gist`。服务端须有 `btree_gist`（PostgreSQL contrib）。
- 安装使用 SQLAlchemy 2、Alembic、psycopg 和 pytest。离线安装需提前备齐这些包与构建依赖的 wheel。

已有 PostgreSQL 16 时直接使用。需要安装时，已具备 Homebrew 和本地安装缓存的 Mac 可用 `brew install postgresql@16`，并按本机配置启动实例。没有 Homebrew、需要容器时，可用官方镜像起一个 PostgreSQL 16（下列命令未在本机验证，本机没有 docker）：

```bash
docker run --name quote-pg16 -e POSTGRES_PASSWORD=pass -e POSTGRES_DB=quote_test -p 5432:5432 -d postgres:16
```

创建专用空库 `quote_test`，例如用 PostgreSQL 16 的 `createdb quote_test`。请先确认 `DATABASE_URL` 指向这次验收的专用数据库。以下 URL 仅演示格式，实际连接值由运行环境设置。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[test]"
export DATABASE_URL='postgresql://user:pass@127.0.0.1:5432/quote_test'
```

离线可用 `PIP_NO_INDEX=1 PIP_FIND_LINKS=/path/to/wheels pip install -e ".[test]"`。Alembic、种子和测试都从 `DATABASE_URL` 读取连接配置。

## 运行与验证

在专用空库先执行迁移轮次。两次升级后各运行一次漂移检查。

```bash
alembic upgrade head && alembic check &&
alembic downgrade base && alembic upgrade head && alembic check
pytest -v
```

回退会删除六张表及表内数据。共享扩展 `btree_gist` 保留，避免影响数据库中可能已使用该扩展的其他对象。pytest 核实服务端是 PostgreSQL 16，在事务内创建独立 schema 运行数据库测试，结束后回滚。

下列命令用 SQL 核对两次实际导入的全表行数。用空库完成迁移后，预期每次为 12 / 2 / 3。

```bash
for run in 1 2; do
  python -m app.seed || exit 1
  psql -X "$DATABASE_URL" -v ON_ERROR_STOP=1 -c '
    SELECT (SELECT count(*) FROM quote_rule_item) AS items,
           (SELECT count(*) FROM quote_tier_price) AS tiers,
           (SELECT count(*) FROM quote_discount_rule) AS discounts
  ' || exit 1
done
```

## 验收对照

| 甲方原文 | 测试或命令 | 预期结果 |
|---|---|---|
| upgrade / downgrade 往返成功，alembic check 无漂移（命令输出） | 上方 Alembic 命令、`tests/test_migration.py::test_upgrade_downgrade_roundtrip`、`tests/test_migration.py::test_alembic_check_no_drift` | 六表创建、删除和重建成功，命令退出码 0，检查输出 `No new upgrade operations detected` |
| 插入生效区间重叠的两个 published 版本被数据库拒绝（pytest 通过） | `tests/test_exclusion.py::test_overlapping_published_rejected` | PostgreSQL 拒绝重叠写入，SQLSTATE `23P01` |
| member_company_id 与 prospect_name 同时为空或同时有值时写入失败 | `tests/test_quote_party.py` | 缺少双方或同时填双方时 SQLSTATE `23514`，只填一方成功，空白串视为空 |
| 种子数据导入后 quote_rule_item 恰有 12 行 | `tests/test_seed.py::test_seed_item_count`、上方两轮导入和 SQL 计数 | 服务项、阶梯价、折扣分别 12、2、3 行，重复导入结果一致 |

## 约束与实现取舍

- `quote_rule_set` 的排它约束使用 GiST。按 `name` 比较同名规则，作用于已发布且未软删除的版本。生效字段用 `date`，区间为 `[effective_from, effective_to)`，起始包含、结束排除，首尾相接可并存，结束为空表示无终点。填写结束日期时，它须晚于起始日期。
- 报价主体用数据库 CHECK 实现二选一。空字符串及全空白字符串均视为未填写，包括 tab、换行及全角空格。
- 状态、服务分类、计价单位和折扣类型用 CHECK 限定为订单原值。金额用非负 `bigint` 分，比例用 0–10000 的整数基点，规则版本用整数。阶梯价只校验 `qty_from <= qty_to`。未填写的 `max_qty` 和 `cap_bp` 用 NULL 表示未设上限。
- 活跃服务项按 `(rule_set_id, item_code)` 部分唯一，活跃报价单按 `quote_no` 部分唯一。索引条件为 `deleted_at IS NULL`。六表主键由数据库生成 UUID，审计时间使用带时区的时间戳。创建和更新时间在插入时默认取数据库时间。模型更新时写入 `updated_at`，直接执行 SQL 的调用方应随更新写入该字段。
- 报价有效截止日 `valid_until` 用 `date`。报价行用 `item_code` 保存项编码，并独立保存报价时的金额字段。
- 虚构种子用确定性 UUID 标识同一批记录，在单一事务里按依赖顺序插入。再次运行只补缺失主键，保留已有记录的编辑与软删除状态。

## 对接

`quote.member_company_id` 是后续会员企业表的接入点。本单暂未建立该外键。待目标表及键确认并完成数据核对后，由后续迁移补建外键。

并入已有 Alembic 链时，将本 revision 文件复制到目标 `versions/`，按目标仓库约定分配唯一 revision ID，并将 `down_revision` 指向接入分支的迁移头。把六张表注册到目标 `target_metadata`，沿用目标项目的 Alembic 环境配置，再在专用库验证前进、回退和漂移检查。

## 本机验证记录

在 Python 3.13.5、PostgreSQL 16.16 上验证：Alembic 往返与 `alembic check` 退出码 0；`pytest -v` 29 passed；种子两次导入计数 12 / 2 / 3。排它约束测试含单连接写入和边界对照，没有增加双连接并发测试。真实输出见 `TEST_RESULTS.md` 与 `ALEMBIC_CHECK_OUTPUT.txt`。
