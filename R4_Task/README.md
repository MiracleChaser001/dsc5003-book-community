# R4 交接说明

R4 负责 **接口 8–16**（书评与阅读状态）以及 **E1 / E2 两个实验**。
代码已并入正式目录，本文件夹只保留说明与报告草稿，不再放代码副本——
`app/` 和 `scripts/` 是唯一事实来源，避免两份文件各自演化。

## 1. 交付物在哪

| 文件 | 内容 |
|---|---|
| `app/reviews.py` | 接口 8–12：书评列表、写入（新建/覆盖）、编辑、删除、我的书评 |
| `app/reading.py` | 接口 13–16：阅读状态查询、设置、删除、我的书架 |
| `scripts/check_r4_endpoints.py` | 98 条契约断言，自建夹具、自清理 |
| `scripts/bench_index.py` | E1：索引前后对比，输出 CSV + 图 |
| `scripts/bench_concurrency.py` | E2：三种写入策略的并发对比 |
| `R4_Task/docs/evaluation-r4.md` | 报告 Evaluation 全章英文草稿（5.1–5.4） |

`app/db.py`、`app/__init__.py`、`app/auth.py`、`app/books.py` 属 R3，R4 未改。

## 2. 接入方式

`create_app()` 会自动注册导出 `bp` 的模块，因此 **不需要改任何入口文件**：

```bash
python -m app.app                       # 应用起来就带 8–16 号接口
python scripts/check_r4_endpoints.py    # 98/98
```

`app/reviews.py` 与 `app/reading.py` 依赖 R3 的东西只有三样：
`from . import APIError, get_json_object`、`from .auth import
get_current_user, login_required`、`from .db import get_connection`。
接口对得上，无需适配层。

## 3. 口径对照（以 R1 交付 schema + R3 契约文档为准）

| 项 | 落实方式 |
|---|---|
| 表结构 | 完全按 R1 的 `db/schema.sql`：`INT UNSIGNED` 主键、`title VARCHAR(255)`、`books` 无 `created_at`、`publisher_id NOT NULL` |
| 端点编号 | 13 = GET 状态、14 = PUT、15 = DELETE（R3 文档把 GET 提到前面，已按新编号实现） |
| 响应体 | 写入返回 `{review, book_rating}`，删除返回 `{deleted_review_id, book_rating}`，书架条目为 `{book, status, updated_at}` |
| 状态码 | 首次书评 201，覆盖 200；重复删除书评 404；重复删除阅读状态仍 200 |
| 未标记 | `GET reading-status` 返回 `status/updated_at` 均为 `null`，不是 404 |
| 错误码 | `INVALID_PARAMETER` / `INVALID_JSON` / `UNSUPPORTED_MEDIA_TYPE` / `AUTH_REQUIRED` / `FORBIDDEN` / `BOOK_NOT_FOUND` / `REVIEW_NOT_FOUND` |
| 校验 | 评分只收 1–5 整数且显式拒绝 `True`（Python 里 `bool` 是 `int` 子类）；`content` 去空白、空串转 `NULL`、上限 10000 |
| 参数 | 拒绝未知与重复查询参数；`page` ≥ 1，`page_size` 1–100 |
| 时间 | 连接会话固定 `+00:00`，输出 ISO 8601 带 `Z` |
| SQL | 全大写关键字、`%s` 参数化、标识符不出自请求 |
| 事务 | 业务函数内开事务，先锁 `books` 行再写子表 |

## 4. 实跑验证（MySQL 8.4.9，S 档导入后）

| 项 | 结果 |
|---|---|
| 建库链路 | `00_reset → schema → indexes → views → data_insert` 从零跑通 |
| 约束测试 | 7/7（`scripts/test_constraints.py`） |
| R3 接口回归 | 87/87（`scripts/test_r3_api.py`，未受本次改动影响） |
| R4 端点契约 | **98/98**（`scripts/check_r4_endpoints.py`） |
| E1（L） | Q1 **128.4×**、Q4 **3.4×**、Q5 索引未被选中（1.01×） |
| E1（S） | Q1 3.9×、Q4 无显著变化（±0.13 ms）、Q5 未被选中 |
| E2 | A 丢失 19/20 次写入；B 在 L 档出现一次 0.01 漂移；C 六轮全部精确 |

E2 的关键结论仍然是：**插入子行会对父行加共享锁，随后升级排他锁会死锁**，
所以写入前必须先 `SELECT ... FOR UPDATE` 拿到排他锁。该修复在 `reviews.py` 里。

## 5. 为跑通而改动的他人文件（请本人复核）

| 文件 | 改动 | 原因 |
|---|---|---|
| `scripts/import_data.py`（R2） | 读仓库根 `.env`（兼容旧的 `app/.env`）；书名超 255 时截断并计入 `title_truncated` | R1 的 `title VARCHAR(255)` 与真实数据冲突（L 档最长 256），MySQL 严格模式下会整批失败 |
| `scripts/test_constraints.py`（R1） | 驱动从 `mysql.connector` 改为项目已有的 PyMySQL；连接改为读 `.env` | 原脚本的驱动不在 `requirements.txt`，在仓库里跑不起来；7 条用例与预期错误号未改 |

两处都只改了「能不能跑」，没有改判定逻辑与用例。

## 6. 待组内拍板

1. **Q5 是否改覆盖索引** `(user_id, status, updated_at)`？能把这个索引从「没被选中」
   变成「有用」，但 `db/indexes.sql` 属 R1。当前按 R1 原样保留，并在报告里
   如实写成「索引未被优化器选中」。
2. **`REVIEW_EXISTS` 409 是否进契约**？并发下同一用户重复插入会撞唯一键，
   我返回 409，但 `docs/api-contract.md` 的错误表里没有这个码。
   另一条路是把它并进 200 覆盖语义（需要先加锁重查），要 R3 定。
3. **`GET /books/{id}/reviews` 对不存在的书是否 404**？契约只写了「公开」，
   我按写入端点的口径返回 404 `BOOK_NOT_FOUND`，需要写进契约。
4. **`title VARCHAR(255)` 是否放宽到 512**？更彻底，但会偏离 R1 交付，
   需要 R1 同意；当前用导入截断规避，只影响 1 本书。
5. **`.gitignore` 里 `*.csv` 与 `data/raw/*` 两份规则并存**：R3 分支忽略所有
   CSV，仓库版忽略 `data/raw/*`。目前都保留，但 R2 想提交小样本 CSV 会被拦。
