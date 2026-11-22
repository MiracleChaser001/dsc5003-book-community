# API 接口说明

更新：2026-11-18。启动与完整调用流程见 [README](../README.md#backend-quick-start-windows-powershell)。

## 通用约定

- 基础地址：`http://127.0.0.1:5000/api`；下表路径均相对此地址。
- 写请求使用 JSON 对象，设置 `Content-Type: application/json`。退出登录无须请求体。
- 使用 Flask Session Cookie，无 JWT。浏览器请求带 `withCredentials: true`；PowerShell 使用同一个 `WebRequestSession`。
- 注册/登录只接受所列 JSON 字段；所有接口拒绝未知或重复查询参数，返回 400。
- ID 为 1–4294967295 的整数；字段采用 `snake_case`；时间为 UTC ISO 8601（后缀 `Z`）。
- 平均分为 JSON 数字，ISBN 为字符串；缺失的可空字段返回 `null`，空列表返回 `[]`。

分页参数：`page` 默认 1，`page_size` 默认 20、范围 1–100，均为正整数。超出最后一页返回空 `items`，保留真实 `total`。

```json
{"items": [], "total": 0, "page": 1, "page_size": 20}
```

## 已实现接口（R3）

| # | 方法 / 路径 | 登录 | 请求参数或请求体 | 成功响应 |
|---|---|---|---|---|
| 1 | GET `/health` | 否 | 无 | 200 `{"status":"ok"}`，不检查数据库 |
| 2 | POST `/auth/register` | 否 | `username`、`email`、`password`，均必填 | 201 User，不自动登录；重复用户名/邮箱为 409 |
| 3 | POST `/auth/login` | 否 | `username`、`password`，均必填 | 200 User，并设置 Cookie；错误凭据为 401 |
| 4 | GET `/auth/session` | 否 | 无 | 200 `{"authenticated":true,"user_id":1001}`；未登录为 false/null |
| 5 | GET `/me` | 是 | 无 | 200 User；未登录/失效为 401 |
| 6 | GET `/books` | 否 | `q`、`year`、`sort`、`page`、`page_size`，均可选 | 200 分页对象，items 为 BookSummary |
| 7 | GET `/books/{book_id}` | 否 | 路径 ID，无查询参数 | 200 BookDetail；ID 非法为 400，不存在为 404 |
| 17 | GET `/tags` | 否 | `q`、`page`、`page_size`，均可选 | 200 分页对象；items 为 `{tag_id,name}` |
| 18 | GET `/authors` | 否 | `q`、`page`、`page_size`，均可选 | 200 分页对象；items 为 `{author_id,name}` |
| 19 | GET `/publishers` | 否 | `q`、`page`、`page_size`，均可选 | 200 分页对象；items 为 `{publisher_id,name}` |
| 20 | POST `/auth/logout` | 否 | 无 | 200 `{"message":"Logged out"}`；重复退出仍为 200 |

### 注册与登录校验

- 用户名：去首尾空白后 1–50 字符，禁止控制字符。
- 邮箱：去首尾空白并转小写，3–255 字符；一个 `@`、两侧非空、无空白或控制字符。
- 注册密码：8–128 字符，不能全为空白；登录密码：1–128 字符。密码不去空白、不做大小写转换。
- 用户名/邮箱同时冲突时优先 `USERNAME_EXISTS`。唯一性按数据库排序规则判定。
- 用户不存在、密码错误、导入数据中的占位哈希，均返回 `INVALID_CREDENTIALS`。请注册新账号测试登录。
- Session 仅保存用户 ID；受保护请求检查用户是否仍存在。密码哈希不出现在响应中。

### 搜索、年份与排序

`q` 去首尾空白，最多 255 字符；空值不筛选。图书只搜索书名，字典搜索名称，均为包含匹配，`%`、`_`、反斜杠按普通字符处理。

`year` 为 1450–2100 的整数，精确匹配；与 q 使用 AND。未提供 sort 时按 book_id 倒序。

| sort | 排序（从左到右） |
|---|---|
| `rating_desc` | avg_rating 降序、review_count 降序、book_id 降序 |
| `year_desc` | publish_year 降序、book_id 降序；未知年份最后 |
| `title_asc` | title 升序、book_id 升序 |

字典按 name、对应 ID 升序。`tag_id`、作者/出版社筛选尚未启用，传入返回 400。

## 响应模型

示例值不保证存在于数据集中；详情 ID 请从列表取得。

**User**

```json
{"user_id":1001,"username":"reader_demo","email":"reader@example.com","created_at":"2026-11-18T06:30:00Z"}
```

**BookSummary**

```json
{"book_id":1,"title":"Example Book","isbn":"0123456789","publisher_id":2,"publisher_name":"Example Press","publish_year":2004,"cover_url":null,"avg_rating":4.25,"review_count":4}
```

`isbn`、`publish_year`、`cover_url` 可为空。无评价时 avg_rating/review_count 为 0；平均分前端显示一位小数。

**BookDetail**：包含 BookSummary 全部字段，并增加以下数组；无关联项时返回空数组。书评及个人阅读状态通过独立接口读取。

```json
{"authors":[{"author_id":3,"name":"Example Author","author_order":1}],"tags":[{"tag_id":5,"name":"Fiction"}]}
```

作者按 author_order、author_id 升序，标签按 tag_id 升序。

## 书评与阅读状态接口（R4）

已实现于 `app/reviews.py`（8–12）与 `app/reading.py`（13–16），可用
`python scripts/check_r4_endpoints.py` 复验（98 条断言）。除公开书评列表外均需登录，身份取自 Session，不接受客户端 user_id。

| # | 方法 / 路径 | 请求 | 成功响应与规则 |
|---|---|---|---|
| 8 | GET `/books/{book_id}/reviews` | page、page_size；公开 | 200 分页 Review；created_at、review_id 降序 |
| 9 | POST `/books/{book_id}/reviews` | 必填 rating；可选 content | 首次 201，覆盖本人已有书评 200；返回 `{review:Review,book_rating:BookRating}` |
| 10 | PUT `/reviews/{review_id}` | 必填 rating；可选 content | 200，同 #9；仅本人；保留 review_id/created_at |
| 11 | DELETE `/reviews/{review_id}` | 无请求体 | 200 `{deleted_review_id,book_rating:BookRating}`；重复删除 404 |
| 12 | GET `/me/reviews` | page、page_size | 200 分页；每项为 Review 加 `book:BookSummary`；updated_at、review_id 降序 |
| 13 | GET `/books/{book_id}/reading-status` | 无 | 200 ReadingStatus；未标记时 status/updated_at 为 null |
| 14 | PUT `/books/{book_id}/reading-status` | 必填 `status`：want/reading/read | 200 ReadingStatus；创建或覆盖本人的状态，相同状态不重复插入 |
| 15 | DELETE `/books/{book_id}/reading-status` | 无请求体 | 200 ReadingStatus，status/updated_at 为 null；重复删除仍为 200 |
| 16 | GET `/me/shelf` | 可选 status、page、page_size | 200 分页；每项 `{book:BookSummary,status,updated_at}`；updated_at、book_id 降序 |

**Review**

```json
{"review_id":8,"book_id":1,"user_id":1001,"username":"reader_demo","rating":5,"content":null,"created_at":"2026-11-18T06:30:00Z","updated_at":"2026-11-18T06:30:00Z"}
```

**BookRating** / **ReadingStatus**

```json
{"book_id":1,"avg_rating":4.25,"review_count":4}
```

```json
{"book_id":1,"status":"reading","updated_at":"2026-11-18T06:30:00Z"}
```

- rating 为 1–5 整数；content 最多 10000 字符，去首尾空白，空值/省略均写入 null；PUT/覆盖不保留旧文字。
- 一人一书一篇书评；改删他人书评 403，不存在的书评 404。公开书评不返回邮箱。
- 书评写入和图书统计在同一事务内完成：先锁 books 行，再写 reviews、重算统计，最后提交；异常回滚。最后一篇删除后统计为 0/0。
- 阅读状态 want/reading/read 对应想读/在读/读过；不与书评自动联动。相关图书不存在均为 404。
- 书架省略 status 返回本人全部标记；无结果返回空列表。

## 错误响应

```json
{"error":{"code":"INVALID_PARAMETER","message":"Invalid request parameters"}}
```

前端按 HTTP 状态与 code 判断；message 仅用于提示，不固定措辞。

| HTTP | code | 含义 |
|---|---|---|
| 400 | INVALID_PARAMETER / INVALID_JSON | 参数错误 / JSON 无法解析或不是对象 |
| 401 | AUTH_REQUIRED / INVALID_CREDENTIALS | 未登录或失效 / 登录凭据错误 |
| 403 | FORBIDDEN / ORIGIN_NOT_ALLOWED | 越权 / 写请求来源不允许 |
| 404 | NOT_FOUND / BOOK_NOT_FOUND / REVIEW_NOT_FOUND | 路由 / 图书 / 书评不存在 |
| 405 | METHOD_NOT_ALLOWED | 请求方法不支持 |
| 409 | USERNAME_EXISTS / EMAIL_EXISTS | 用户名 / 邮箱冲突 |
| 415 | UNSUPPORTED_MEDIA_TYPE | 请求未使用 JSON 媒体类型 |
| 500 | INTERNAL_ERROR | 服务或数据库错误，不返回内部细节 |

GET `/` 返回 302，跳转到 `/api/health`（最终 200）；`/favicon.ico` 未提供，返回 404 正常。业务改动先更新本契约，再由 R3/R4 修改各自模块并同步 R5。
