# DSC5003 小组项目方案

| 项目 | 内容 |
|---|---|
| 课程 | DSC5003 — Storing and Retrieving Data（Lecture Group C62，Master's） |
| Track | **Track 1: Database Application Development** |
| 题目 | Douban-like Book Management System |
| 组员（6 人） | WEI Kaiwen (60963625)、CHEN Yunfan (60283539)、HUANG Boyang (60649879)、WANG Ruizhe (60413467)、KE Qirui (60819117)、YANG Huizhu (61046612) |
| 技术栈 | Vue 3 + Element Plus / Python Flask + PyMySQL / MySQL 8 InnoDB |
| 交付物 | Source Code 30% · Video 20% · Written Report 50% |
| 仓库 | `dsc5003-book-community`（GitHub，含 README 与全部脚本） |

---

## 1. 项目概述

### 1.1 问题

读者在信息过载下难以发现和选择书，也没有一个结构化的地方记录自己读过什么、怎么评价。现有平台要么只做书目检索，要么把阅读记录散落在笔记里。课程层面，数据库理论缺少一个能完整走完"建模 → 建库 → 查询 → 优化"的真实载体。

### 1.2 项目目标

| # | 目标 | 验收方式 |
|---|---|---|
| G1 | 用规范化关系模型表达"用户—书—作者—出版社—标签—书评—阅读状态"七类实体及其关系 | ER 图 + 9 张表 + 3NF 论证 |
| G2 | 支持书目检索：关键词、年份筛选、评分排序、分页 | 首页在 5,000 本书上响应可接受 |
| G3 | 支持一人一书一篇书评（1–5 星 + 文字），并维护书籍平均分与评价数 | 写/改/删书评后平均分正确 |
| G4 | 支持"想读 / 在读 / 读过"三态管理，并按状态查看个人书架 | 书架筛选结果与标记一致 |
| G5 | 数据一致性由数据库保证：约束、事务、外键级联策略 | 非法数据被拒；并发评分不串数 |
| G6 | 查询性能可测量：索引前后有对比数据，理由可解释 | E1/E2 两组实验，脚本可复现 |

### 1.3 目标用户

| 用户 | 主要诉求 |
|---|---|
| 普通读者 | 搜书、看评分和书评、标记阅读状态、管理个人书架 |
| 书评作者 | 给书打分并写长评，回看和修改自己写过的内容 |
| 课程评审 | 看到完整的建模、SQL、约束、实验证据，而不是一个普通网页 |

### 1.4 范围

**必做（7 项，缺一项不算完成）**

| # | 功能 | 要点 |
|---|---|---|
| 1 | 注册 / 登录 | 用户名、邮箱唯一；密码只存哈希；session 保持登录 |
| 2 | 书目列表 | 关键词搜索、年份筛选、评分排序、分页 |
| 3 | 书籍详情 | 基本信息、出版社、作者、标签、平均分、书评列表 |
| 4 | 写 / 改 / 删书评 | 1–5 星 + 文字；一人一书仅一篇；改删后平均分同步 |
| 5 | 阅读状态 | 想读 / 在读 / 读过，一键切换 |
| 6 | 我的书架 | 按状态筛选自己标记过的书 |
| 7 | 数据与实验 | 可重复导入的测试数据 + E1/E2 两组对比实验 |

**选做（必做全通之后才碰）**：按标签筛选、自定义书架分组、书评点赞、年度阅读统计、触发器维护平均分、中文全文检索。

**不做**：推荐算法、关注与好友动态、支付、移动端 App、缓存、消息队列、分布式、生产级部署、CI 流水线。

---

## 2. 功能与流程

### 2.1 页面

| # | 页面 | 路径 | 内容 | 主要接口 |
|---|---|---|---|---|
| 1 | 登录 / 注册 | `/login` | 两个表单切换，错误提示 | 2、3、4 |
| 2 | 首页书目列表 | `/` | 搜索框、年份筛选、排序、分页、书籍卡片 | 6 |
| 3 | 书籍详情 | `/books/:id` | 书籍信息、标签、平均分、书评列表、写书评入口、状态按钮 | 7、8、9、13、14 |
| 4 | 我的书架 | `/shelf` | 三个状态页签 + 书单 | 16 |
| 5 | 写 / 改书评 | `/books/:id` 内弹窗 | 星级选择 + 文本框 | 9、10、11 |
| 6 | 个人中心 | `/me` | 我的书评列表、账号信息、退出 | 5、12、20 |

### 2.2 用户主流程

1. 打开首页 → 未登录也能看列表和详情。
2. 搜索书名或按年份筛选 → 结果按评分或年份排序，分页浏览。
3. 点进详情 → 看到作者、出版社、标签、平均分、已有书评。
4. 点"想读 / 在读 / 读过" → 未登录则跳登录。
5. 注册或登录 → 回到上一页。
6. 再次点状态 → 写入 `reading_records`，按钮状态即时更新。
7. 点"写书评" → 选 1–5 星，填文字，提交 → 同一事务内写 `reviews` 并更新 `books.avg_rating` / `review_count`。
8. 再写一次 → 覆盖自己原来那篇（唯一键保证一人一篇）。
9. 进"我的书架" → 按状态看到自己标记过的书。
10. 进"个人中心" → 看到自己写过的全部书评，可改可删。

### 2.3 数据流

```
浏览器（Vue 3）
   │  fetch /api/*，JSON，session cookie
   ▼
Flask（app/，按域分模块）
   │  PyMySQL 参数化 SQL，不用 ORM
   ▼
MySQL 8：9 表 + 约束 + 5 索引 + 1 视图
```

| 动作 | 读写的表 |
|---|---|
| 注册 / 登录 | `users` |
| 首页列表 | `books`（+ `publishers`） |
| 详情 | `v_book_detail`（书 + 出版社 + 作者）、`book_tags` / `tags`、`reviews` / `users` |
| 写书评 | `reviews` + `books.avg_rating` / `review_count`（同一事务） |
| 改阅读状态 | `reading_records` |
| 我的书架 | `reading_records` JOIN `books` |

### 2.4 权限边界

| 范围 | 未登录 | 登录后 |
|---|---|---|
| 书目列表、详情、书评列表 | 可看 | 可看 |
| 写书评、改阅读状态、我的书架、个人中心 | 401，跳登录 | 仅操作自己的数据 |
| 改 / 删书评 | — | 只能改自己写的，别人的返回 403 |

---

## 3. 技术方案

### 3.1 架构

前后端分离。前端只做展示和交互，所有业务与数据逻辑在后端；后端不引入 ORM，SQL 直接写在代码里，报告中的示例查询、`EXPLAIN` 与优化前后对比才能和实际运行对上。

| 部分 | 选择 | 说明 |
|---|---|---|
| 前端 | Vue 3 + Vite + Vue Router + Element Plus + Axios | `/api` 代理到后端，cookie 同源 |
| 后端 | Python Flask + PyMySQL | 分层：路由 → 业务 → SQL |
| 数据库 | MySQL 8（InnoDB） | 事务、外键、CHECK、视图、EXPLAIN |
| 登录 | Flask session + `werkzeug` 密码哈希 | 不用 JWT |
| 环境 | 本地 MySQL 实例（127.0.0.1:3307）+ 虚拟环境 | 连接信息在 `app/.env`，不提交 |

### 3.2 九张表

| 表 | 主要字段 | 约束与说明 |
|---|---|---|
| `users` | user_id, username, email, password_hash, created_at | `uk_users_username`、`uk_users_email` |
| `publishers` | publisher_id, name | `uk_publishers_name`，社名只存一次 |
| `authors` | author_id, name | `uk_authors_name` |
| `books` | book_id, title, isbn, publisher_id, publish_year, cover_url, avg_rating, review_count | `uk_books_isbn`；后两列是刻意留的冗余聚合 |
| `book_authors` | book_id, author_id, author_order | 联合主键；`ck_ba_author_order` |
| `tags` | tag_id, name | `uk_tags_name` |
| `book_tags` | book_id, tag_id | 联合主键，多对多 |
| `reviews` | review_id, book_id, user_id, rating, content, created_at, updated_at | `uk_reviews_user_book` 保证一人一书一篇；`ck_reviews_rating` 限 1–5；content 可空 |
| `reading_records` | user_id, book_id, status, updated_at | 主键 (user_id, book_id)；`ck_rr_status` 限 want/reading/read |

**关系**：书 ↔ 作者、书 ↔ 标签均为多对多各一张中间表；用户 ↔ 书有两种独立关系，"评分书评"与"阅读状态"分表存放；书属于一个出版社。

**规范化**：出版社名单独建表消除传递依赖；作者、标签作为多值属性拆表满足 1NF；`avg_rating` / `review_count` 是有意的反规范化，用事务维护并在报告中说明取舍与一致性校验方法。

### 3.3 约束

| 类型 | 内容 |
|---|---|
| 主键 | 每表一个；中间表用联合主键 |
| 唯一 | 用户名、邮箱、ISBN、出版社名、作者名、标签名、`(user_id, book_id)` on reviews |
| 外键 | 删除用户 → 其书评与阅读记录 CASCADE；删除书 → 存在书评则 RESTRICT |
| CHECK | `rating BETWEEN 1 AND 5`、`status IN ('want','reading','read')`、`author_order >= 1`、`publish_year` 范围、`avg_rating` 范围 |
| NOT NULL | 除 `isbn`、`publish_year`、`cover_url`、`reviews.content` 外均非空 |

### 3.4 索引

| 索引 | 列 | 服务的查询 |
|---|---|---|
| `idx_books_title` | title | 书名搜索 |
| `idx_books_year_rating` | publish_year, avg_rating | 年份筛选 + 评分排序 |
| `idx_reviews_book` | book_id, created_at | 详情页书评列表 |
| `idx_rr_user_status` | user_id, status | 书架按状态筛选 |
| `idx_book_tags_tag` | tag_id, book_id | 按标签查书 |

### 3.5 示例查询（报告与视频共用）

| # | 场景 | 关键写法 | 用到的索引 |
|---|---|---|---|
| Q1 | 首页列表 | `WHERE publish_year = ? ORDER BY avg_rating DESC LIMIT ? OFFSET ?` | `idx_books_year_rating` |
| Q2 | 关键词搜索 | `WHERE title LIKE '%?%'` | `idx_books_title`（前缀匹配时可命中） |
| Q3 | 书籍详情 | `v_book_detail` + `GROUP_CONCAT(a.name)` 取作者 | 主键 |
| Q4 | 书评列表 | `reviews JOIN users ORDER BY created_at DESC` | `idx_reviews_book` |
| Q5 | 我的书架 | `reading_records JOIN books WHERE user_id = ? AND status = ?` | `idx_rr_user_status` |

每条附：SQL 原文、`EXPLAIN` 的 `type` 与 `rows`、建索引前后耗时。

### 3.6 事务与视图

| 对象 | 内容 | 验证方式 |
|---|---|---|
| 事务 | 写书评：写 `reviews` → 重算 `books.avg_rating` / `review_count`，两条同成功或同回滚 | 人为让第二步失败，确认书评未写入 |
| 视图 | `v_book_detail`：书 + 出版社 + 作者 + 平均分 | 视图结果与手写 JOIN 逐行一致 |

### 3.7 两组实验

**E1 · 索引收益**

- 对 Q1、Q4、Q5 三条查询，分别在"删除索引"和"建立索引"两种状态下各跑 20 次，取平均耗时，记录 `EXPLAIN` 的 `rows`。
- 在 S 档与 L 档数据上各跑一遍，比较数据量对收益的影响。
- 产出：柱状图 + `EXPLAIN` 截图 + 原始数据 CSV。

**E2 · 并发评分是否算错**

- 脚本让两个用户并发给同一本书评分，各 20 次。
- 对照组：先 `SELECT` 平均分再写回 → `review_count` 偏小、平均分偏差（丢失更新）。
- 修正组：`SELECT ... FOR UPDATE` 或单条 `UPDATE` 内直接计算 → 结果与串行执行一致。
- 产出：两组最终数据对比 + 偏差值。

---

## 4. 数据

### 4.1 三种来源（组内选一种，三者共用同一套表）

| 方案 | 数据 | 优点 | 代价 |
|---|---|---|---|
| **A. Book-Crossing（2004）** | 3 个 CSV 约 55MB：27 万书、28 万用户、115 万条评分（1–10 分，0 表示只交互未打分） | 字段与 users/books/authors/publishers/reviews 直接对应；真实评分 | 无评论文本、无标签；需清洗与评分换算 |
| **B. Goodreads / UCSD（2017）** | 按 genre 分档，含书目元数据、书架交互、真实评论文本 | 有真实评论和 genres，书评功能不必造数据 | 文件大、JSON 嵌套需筛选合并 |
| **C. 脚本生成** | 自造书目、用户、评分、评论 | 完全可控，规模随时调 | 数据不真实，报告的数据处理部分无内容 |

### 4.2 清洗与导入规则（不论选哪个都执行）

| # | 规则 |
|---|---|
| 1 | 来源、许可、下载地址写进 `data/README.md` 与报告 References |
| 2 | ISBN 去重，同一本书只留一条 |
| 3 | 出版年非数字、`0`、晚于当前年份 → 置 NULL，并统计置空条数 |
| 4 | 评分 1–10 → `ROUND(x/2)` 得 1–5 星；评分 0 → 只写 `reading_records.status='read'`，不写 `reviews` |
| 5 | 关联不上的记录跳过，脚本打印并记录跳过条数 |
| 6 | 封面用 `covers.openlibrary.org/b/isbn/{isbn}-M.jpg`，前端加载失败显示占位图 |
| 7 | 一个命令从原始文件重建整库，`--scale S` / `--scale L` 切换规模，可重复执行 |

### 4.3 规模

| 档 | 用途 | 规模 |
|---|---|---|
| S | 开发与演示 | 5,000 书 / 1,000 用户 / 5 万条评分与阅读记录 |
| L | E1 索引实验 | 全量导入 |

标签：公开数据多无标签，用 20 个主题词按书名关键词规则打标，脚本输出命中率并写进报告，未命中的书留空标签。

---

## 5. 分工

### 5.1 六个角色

| 代号 | 角色 | 负责范围 | 独占文件 | 负责的报告部分 |
|---|---|---|---|---|
| **R1** | 数据库设计 | ER 建模、9 张表 DDL、约束与级联策略、3NF 论证、视图、示例查询、索引设计、约束攻击测试 | `db/schema.sql`、`db/views.sql`、`db/queries.sql`、`db/indexes.sql`、`db/indexes_drop.sql`、`docs/er-diagram.md`、`scripts/test_constraints.py` | Database Design：ER、范式论证、约束与索引设计表、示例查询说明 |
| **R2** | 数据工程 | **数据集调研与选型**（候选对比、字段核对、许可确认）、下载、清洗规则、导入脚本、S/L 两档、数据字典 | `scripts/import_data.py`、`data/README.md` | Database Design 的数据来源与清洗小节 |
| **R3** | 后端 · 书目 | 项目骨架、数据库连接、注册登录、书目列表/搜索/详情接口、接口清单 | `app/app.py`、`app/db.py`、`app/auth.py`、`app/books.py`、`docs/api-contract.md` | Technical Design：架构、技术栈、系统结构图 |
| **R4** | 后端 · 互动与评测 | 书评与评分接口、阅读状态接口、我的书架接口、事务边界；E1 索引实验、E2 并发实验 | `app/reviews.py`、`app/reading.py`、`scripts/bench_index.py`、`scripts/bench_concurrency.py` | Evaluation 全章（E1 + E2）、事务与一致性实现 |
| **R5** | 前端与集成 | 6 个页面、路由与状态、样式、加载/空/错误三态、演示账号与演示数据；主流程端到端走通验收 | `web/` 全部 | 功能与界面说明、Challenges 中的界面部分 |
| **R6** | 报告与视频（兼组长） | 报告骨架与 Overview/References 先写、后整合排版、图表编号、视频脚本与录制剪辑、README、交付检查与链接验证 | `README.md`、`docs/report/`、视频文件 | Overview、Challenges、References、Links，并整合其余章节 |

### 5.2 文件归属

| 目录 / 文件 | 唯一可改的人 | 其他人 |
|---|---|---|
| `db/*.sql` | R1 | 只读 |
| `docs/er-diagram.md` | R1 | 只读 |
| `scripts/test_constraints.py` | R1 | 只读 |
| `scripts/import_data.py` | R2 | 只读 |
| `data/README.md` | R2 | 只读 |
| `app/app.py`、`app/db.py`、`app/auth.py`、`app/books.py` | R3 | 只读 |
| `app/reviews.py`、`app/reading.py` | R4 | 只读 |
| `scripts/bench_index.py`、`scripts/bench_concurrency.py` | R4 | 只读 |
| `docs/api-contract.md` | R3 | 提修改意见，由 R3 改 |
| `web/**` | R5 | 只读 |
| `README.md`、`docs/report/**` | R6 | 只读 |
| `docs/proposal-and-plan.md` | 组内共同确认后由 R3 改 | 只读 |

### 5.3 角色衔接

```
R1 schema ──┬──► R2 清洗导入 ───────────────┐
            │                              ▼
            └──► R3 接口 ──► R4 互动接口 ──► E1 / E2
                      │
                      └──► R5 页面（先用假数据）──► 主流程走通

R1–R5 各交一页报告片段 ─────────────────────► R6 整合 → 报告 + 视频
```

全项目只有两个必须先定的东西：**schema**（R1）和**接口清单**（R3）。这两份定下来后，六条线各自推进，不再互相等待。

### 5.4 一对一兜底

每两人互为 AB 角，只在对方完全失联时启用，平时不介入：R1↔R2（数据库与数据）、R3↔R4（后端）、R5↔R6（界面与文档）。

### 5.5 人名对照（组会填写）

| 成员 | 学号 | 角色 | 备注 |
|---|---|---|---|
| WEI Kaiwen | 60963625 | | |
| CHEN Yunfan | 60283539 | | |
| HUANG Boyang | 60649879 | | |
| WANG Ruizhe | 60413467 | | |
| KE Qirui | 60819117 | | |
| YANG Huizhu | 61046612 | | |

---

## 6. 工作口径（全组统一，不另行约定）

### 6.1 命名

| 对象 | 规则 | 例子 |
|---|---|---|
| 表 | 小写、下划线、复数 | `users`、`book_authors` |
| 字段 | 小写、下划线 | `avg_rating`、`created_at` |
| 外键字段 | `<被引用表单数>_id` | `book_id`、`publisher_id` |
| 时间字段 | `_at` 后缀 | `created_at`、`updated_at` |
| 唯一索引 | `uk_<表>_<列>` | `uk_reviews_user_book` |
| 普通索引 | `idx_<表>_<列>` | `idx_rr_user_status` |
| 外键约束 | `fk_<表>_<目标表>` | `fk_reviews_book` |
| CHECK 约束 | `ck_<表>_<含义>` | `ck_reviews_rating` |
| Python 文件与函数 | 小写、下划线 | `import_data.py`、`get_books()` |
| Vue 组件 | PascalCase | `BookCard.vue` |
| 分支 | `r<编号>-<主题>` | `r1-schema`、`r5-frontend` |

### 6.2 枚举与数值

| 项 | 统一值 |
|---|---|
| 阅读状态 | `want` / `reading` / `read`（库内与接口均用英文小写，前端显示"想读/在读/读过"） |
| 评分 | 整数 1–5，不支持半星 |
| 平均分存储 | `DECIMAL(3,2)`，两位小数 |
| 平均分展示 | 一位小数 + 星级图标 |
| 排序参数 | `sort=rating_desc`、`sort=year_desc`、`sort=title_asc`；不传则按 `book_id` 倒序 |
| 分页参数 | `?page=1&page_size=20`，`page` 从 1 开始，`page_size` 上限 100 |
| 布尔字段 | 库内 `TINYINT(1)`，接口返回 `true` / `false` |

### 6.3 空值与时间

| 项 | 规则 |
|---|---|
| 可空字段 | 仅 `books.isbn`、`books.publish_year`、`books.cover_url`、`reviews.content` |
| 空字符串 | 一律转成 `NULL` 再入库，不存 `''` |
| 时间与时区 | 全部 `TIMESTAMP`；数据库以 UTC 存储；接口返回 ISO 8601 带 `Z`（`2026-11-12T05:50:00Z`）；前端按本地时区显示 |
| 日期 | 只存日期时用 `DATE`，不存 `YEAR` 或字符串 |
| 字符集 | 库表统一 `utf8mb4` / `utf8mb4_0900_ai_ci`（书名比较大小写不敏感） |

### 6.4 接口

| 项 | 规则 |
|---|---|
| 基础路径 | `/api` |
| 字段命名 | 全部 `snake_case`，与数据库字段同名，前端不做转换 |
| 分页响应 | `{"items": [...], "total": 137, "page": 1, "page_size": 20}` |
| 错误响应 | `{"error": {"code": "BOOK_NOT_FOUND", "message": "..."}}` |
| 状态码 | 200 成功 / 201 创建 / 400 参数错误 / 401 未登录 / 403 越权 / 404 不存在 / 409 唯一冲突 / 500 未处理 |
| 认证 | Flask session cookie，前端请求带 `withCredentials` |
| 改接口的顺序 | 先改 `docs/api-contract.md`，再改代码，最后通知 R5 |

### 6.5 数据库与查询

| 项 | 规则 |
|---|---|
| SQL 风格 | 关键字大写，标识符小写；每条查询上方一句注释说明用途 |
| 参数传递 | 一律用 `%s` 占位，禁止字符串拼接 |
| 连接 | 统一从 `app/db.py` 取，不在业务文件里新建连接 |
| 事务 | 涉及多表写入必须显式 `commit` / `rollback`，写在业务函数内而非路由内 |
| DDL 变更 | 只由 R1 改 `db/schema.sql`；改后需重建库并通知全员 |
| 实验口径 | 每组实验固定跑 20 次取平均；记录机器配置与数据量；原始结果存 `scripts/out/`（不进 git） |

### 6.6 数据导入

| 项 | 规则 |
|---|---|
| 幂等 | 脚本可重复执行，先清空目标表或按档重建 |
| 输出 | 结束时打印：导入行数、跳过行数、置空字段数 |
| 数据字典 | `data/README.md` 列出每个源字段 → 目标表.字段 的映射 |
| 档位 | `--scale S` 用于开发演示，`--scale L` 用于实验；两者都是同一条命令 |

### 6.7 报告与图表

| 项 | 规则 |
|---|---|
| 语言 | 报告与视频讲解均用英文 |
| 章节编号 | 1 Overview → 2 Contribution → 3 Technical Design → 4 Database Design → 5 Evaluation → 6 Challenges → 7 References → 8 Links |
| 图表编号 | 全文连续编号 `Table 1`、`Figure 1`，正文用编号引用 |
| 术语 | 统一用 book / review / rating / reading status / shelf，不混用 item、comment、score、state |
| 图片 | 全部由仓库脚本生成，命名 `fig-e1-index.png`、`fig-e2-lost-update.png` |
| 引用格式 | IEEE 数字引用，数据集须引用原始发布页或论文 |
| 数字来源 | 报告里每个数字都要写明生成它的命令，能重跑 |

### 6.8 协作

| 项 | 规则 |
|---|---|
| 分支 | `main` 保持可运行；每人开 `r<编号>-<主题>` 分支；合并前在群里说一声 |
| 提交信息 | `feat:` / `fix:` / `docs:` / `data:` / `test:` 前缀 + 一句英文描述 |
| 冲突处理 | 只改自己独占的文件；需要改别人的文件时，找对方改，不直接动手 |
| 同步 | 需要全员对齐的只有三件事：schema 定稿、接口清单定稿、功能冻结 |

---

## 7. 推进顺序

| 阶段 | 结束时必须有的东西 | 主要产出人 |
|---|---|---|
| 1 · 定义 | schema 与 ER 图定稿；20 个接口列清；数据来源选定 | R1、R3、R2 |
| 2 · 打通 | 空库一条命令建好；S 档数据入库；登录 + 列表 + 详情能跑；前端首页能开 | R1、R2、R3、R5 |
| 3 · 完整 | 7 项必做全部可用；6 个页面走通；主流程 10 步能一次走完；改删书评后平均分正确 | R3、R4、R5 |
| 4 · 实验 | E1 / E2 数字齐全，脚本可重跑，图表生成；约束测试全部按预期被拒 | R4、R1 |
| 5 · 定稿 | 报告成稿、视频成片、README 可用、两个链接可访问 | R6 + 全员交片段 |

阶段 2 之后功能不再扩张；阶段 4 之后只修缺陷、只写文档。

---

## 8. 交付检查

**代码（30%）**
- [ ] 仓库可 clone，按 README 四步能跑：建库 → 导数据 → 后端 → 前端
- [ ] `schema.sql` 空库一次建成（9 表、约束、索引、视图）
- [ ] 数据脚本能从原始文件重建库，S/L 两档都能跑
- [ ] 6 个页面可打开，主流程走通
- [ ] 两组实验脚本在仓库内，能重跑出报告里的数字

**视频（20%）**
- [ ] 5–8 分钟，顺序：首页搜索 → 详情 → 标记状态 → 写书评 → 书架 → 库内数据变化 → E1/E2 对比
- [ ] 画面里出现 SQL、`EXPLAIN` 或表数据变化，不只是点页面
- [ ] 链接无需登录即可访问，换设备验证过

**报告（50%）**
- [ ] 全员姓名与硕士专业
- [ ] Contribution Statement 每人一段，与 §5.1 一致
- [ ] 章节齐全：Overview / Technical Design / Database Design / Evaluation / Challenges / References / Links
- [ ] ER 图、9 表、3NF 论证、索引表、5 条 SQL、数据来源与许可、两组实验图表
- [ ] 仓库链接与视频链接可打开

---

## 9. 组内待决定

| # | 事项 | 说明 |
|---|---|---|
| 1 | 6 人对应 R1–R6 的分工（§5.5） | 建议：熟悉 SQL 与建模的做 R1/R2，Python 顺的做 R3/R4，有前端经验的做 R5，英文写作与剪辑强的做 R6 |
| 2 | 组长人选 | 默认由 R6 兼任 |
| 3 | 数据来源 A / B / C（§4.1） | 由 R2 出对比后组内定 |
| 4 | 报告与视频语言 | 默认英文；若老师接受中文讲解可改 |
| 5 | GitHub 仓库归属与可见性 | 建议 R3 建私有库，交付前按需公开 |
| 6 | 提交平台与命名要求 | 按课程通知，R6 交付前核对 |
