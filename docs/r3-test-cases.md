# R3 自测与交接测试用例

日期：2026-11-18。对象：Flask 骨架、数据库连接、认证、书目及辅助字典。接口基准：[api-contract.md](api-contract.md)。启动基准：[README](../README.md#backend-quick-start-windows-powershell)。

## 1. 范围与通过标准

R3 当前包含 11 个接口：health；register/login/session/me/logout；books 列表/详情；tags/authors/publishers。R4 的书评、评分、阅读状态、书架，R5 的页面不计入本轮功能验收。

| 级别 | 含义 | 交接要求 |
|---|---|---|
| P0 | 启动、数据正确性、认证与安全、核心查询 | 必须通过，无未解决阻塞问题 |
| P1 | 边界、空值、模块协作、异常恢复 | 执行并记录；失败/受阻必须说明原因、影响与负责人 |

自动脚本包含 **87 个用例记录**；部分记录含多个相关断言。人工补充项不包含在 87 项内，不能用脚本全绿代替人工验收。PASS/FAIL/BLOCKED/NOT RUN 分别表示通过、失败、受阻、未执行；无测试数据不能直接记 PASS。

## 2. 前置条件与一键回归

1. 使用项目 `.venv`；依赖已按 requirements.txt 安装。
2. MySQL 已启动、库和 S 档数据已导入；不要为了跑测试重复导入或清库。
3. 本机 `.env` 已填写有效 FLASK_SECRET_KEY 和 DB_*；本地 HTTP 设置 SESSION_COOKIE_SECURE=false。
4. 数据库账号应有 users 的 SELECT/INSERT/DELETE 权限，以及书目相关表的 SELECT 权限。
5. 从项目根目录执行下列命令，无须提前启动 Flask：

```powershell
.\.venv\Scripts\python.exe -B scripts/test_r3_api.py
$LASTEXITCODE
Get-Content scripts/out/r3-test-report.json -Encoding UTF8
```

预期：`PASS=87 FAIL=0`，退出码 0。失败退出码 1；先查看 FAIL 用例和报告，不只看终端最后一行。

- 脚本使用当前源代码在空闲本机端口启动独立服务，不占用/停止已有 5000 服务。
- 实际通过 HTTP 调用接口，并用本机 MySQL 查询对照结果。
- 仅创建本轮随机账号，结束后按用户名和邮箱精确删除；不写图书、不重建表、不改已有账号。
- 自增 ID 出现间隔属于正常现象，删除测试账号不会回收 ID。
- 报告及服务日志位于 scripts/out/，已被 Git 忽略；报告不记录密码、哈希或 Cookie。
- 若进程被强制终止，检查报告 cleanup_attention 和测试日志；不要批量删除 reader_% 或 r3test_% 用户。

自定义报告路径：

```powershell
.\.venv\Scripts\python.exe -B scripts/test_r3_api.py --report scripts/out/r3-handoff.json
```

## 3. 人工复现的公共准备

终端 A 按 README 启动 `python -m app.app`。终端 B 在项目根目录中建立会话：

```powershell
$base = "http://127.0.0.1:5000/api"
$session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
$name = "reader_" + [guid]::NewGuid().ToString("N").Substring(0, 12)
$valid = @{ username=$name; email="$name@example.com"; password="TestPass123!" }
$body = $valid | ConvertTo-Json
```

注册并记录返回的 user_id，然后登录：

```powershell
$user = Invoke-RestMethod "$base/auth/register" -Method Post -ContentType "application/json" -Body $body -WebSession $session
$login = @{ username=$name; password=$valid.password } | ConvertTo-Json
Invoke-RestMethod "$base/auth/login" -Method Post -ContentType "application/json" -Body $login -WebSession $session
Invoke-RestMethod "$base/me" -WebSession $session
```

下面表中的路径均相对于 `$base`。参数化用例只改变指定字段，其余保持合法。预期 4xx 时 PowerShell 红字是正常现象，但须核对 HTTP 状态与 JSON code；message 文案不要求逐字相同。

## 4. 环境与认证（自动，P0）

同一组认证流程使用同一 Cookie 会话；“匿名客户端”指另一独立会话。

| ID | 操作/输入 | 预期结果 |
|---|---|---|
| ENV-01 | GET /health | 200；精确返回 status=ok |
| ENV-02 | 查询 DATABASE()、@@session.time_zone、COUNT(*) FROM books | 可连接；UTC +00:00；有导入图书 |
| AUTH-01 | 匿名 GET /auth/session | 200；authenticated=false，user_id=null |
| AUTH-02 | 匿名 GET /me | 401 AUTH_REQUIRED |
| AUTH-03 | 新注册：用户名两侧空格、邮箱大写且两侧空格 | 201；用户名 trim、邮箱小写；只返回 User 四字段和 UTC 时间；注册后仍未登录 |
| AUTH-04 | 查询上述账号的 password_hash，并用 Werkzeug 校验 | 不等于明文；check_password_hash 为真；响应不含哈希 |
| AUTH-05 | 大小写变体的重复用户名，邮箱不同 | 409 USERNAME_EXISTS |
| AUTH-06 | 新用户名、大小写变体的重复邮箱 | 409 EMAIL_EXISTS |
| AUTH-07 | 用户名与邮箱均重复 | 409 USERNAME_EXISTS，优先级正确 |
| AUTH-08 | 合法边界：用户名 50 字符、邮箱 255 字符、密码 8 和 128 字符 | 两次注册及登录均成功；不把合法边界误判为错误 |
| AUTH-09 | 正确用户名、错误密码 | 401 INVALID_CREDENTIALS |
| AUTH-10 | 不存在的随机用户名 | 401 INVALID_CREDENTIALS，与错误密码格式一致 |
| AUTH-11 | 用户名为 `' OR 1=1 --` | 401；不能绕过登录 |
| AUTH-12 | 正确密码、用户名大小写变体且带首尾空格；随后 session 和 me | 200；身份一致；Cookie 有 HttpOnly/SameSite=Lax；签名内容仅 user_id；匿名客户端仍为 401 |
| AUTH-13 | 登录后 GET /me?user_id=99 | 400 INVALID_PARAMETER，不能指定别人身份 |
| AUTH-14 | 修改 Cookie 字节后访问 /me | 401 AUTH_REQUIRED，不能伪造身份 |
| AUTH-15 | 密码带首尾空格；再删除本轮独立账号后复用其 Cookie | 未去空格的密码可登录，去空格后失败；账号删除后 me=401，session=false/null |
| AUTH-16 | POST /auth/logout；再 me、session、重复 logout | 200 Logged out；me=401；session=false/null；重复退出仍 200 |

## 5. 注册输入校验（自动，P1）

统一操作：POST /auth/register；统一预期：**400 INVALID_PARAMETER，不新增用户**。无效输入之外保持用户名/邮箱/密码合法。

| ID | 改变的字段 | 输入 |
|---|---|---|
| REG-01 | username | 空字符串 |
| REG-02 | username | 仅空格 |
| REG-03 | username | 51 字符 |
| REG-04 | username | 含换行控制字符，例如 bad\nname |
| REG-05 | username | JSON true，而非字符串 |
| REG-06 | email | 无 @ |
| REG-07 | email | @example.com，左侧为空 |
| REG-08 | email | a@，右侧为空 |
| REG-09 | email | a@@example.com |
| REG-10 | email | a b@example.com，含空白 |
| REG-11 | email | 256 字符 |
| REG-12 | email | JSON null |
| REG-13 | password | 7 字符 |
| REG-14 | password | 8 个空格 |
| REG-15 | password | 129 字符 |
| REG-16 | password | JSON true |
| REG-17 | username | 整个字段缺失 |
| REG-18 | email | 整个字段缺失 |
| REG-19 | password | 整个字段缺失 |
| REG-20 | 额外字段 | 添加 user_id=99 |

人工改变某字段的示例：

```powershell
$invalid = @{ username=$name; email="$name@example.com"; password="short" } | ConvertTo-Json
Invoke-RestMethod "$base/auth/register" -Method Post -ContentType "application/json" -Body $invalid
```

## 6. HTTP 与基础错误（自动，P0）

| ID | 操作/输入 | 预期结果 |
|---|---|---|
| HTTP-01 | POST /auth/login，Content-Type=text/plain | 415 UNSUPPORTED_MEDIA_TYPE |
| HTTP-02 | POST /auth/login，JSON 文本只有 `{` | 400 INVALID_JSON |
| HTTP-03 | POST /auth/register，JSON 为 [] | 400 INVALID_JSON |
| HTTP-04 | POST /auth/logout，Origin=https://untrusted.example | 403 ORIGIN_NOT_ALLOWED |
| HTTP-05 | GET /not-exist | 404 NOT_FOUND；JSON 而非 HTML |
| HTTP-06 | POST /health | 405 METHOD_NOT_ALLOWED；Allow 头包含 GET |
| HTTP-07 | GET /books?q=a&q=b | 400 INVALID_PARAMETER，不静默选取其中一个 |
| HTTP-08 | GET /health?extra=1 | 400 INVALID_PARAMETER |

人工检查原始状态和响应头：`curl.exe -i "$base/not-exist"`。错误体应为 `{error:{code,message}}`，不得含 SQL、密码、连接配置或 Python 堆栈。

## 7. 书目查询（自动，P0）

取真实 ID：先 GET /books，从 items 取 book_id，不能假设 ID 连续。搜索 term 取一本现有图书书名中的片段。

| ID | 操作/输入 | 预期结果 |
|---|---|---|
| BOOK-01 | 匿名 GET /books?page_size=3，以及 page=2 | 200；total 与数据库一致；两页 ID 与 SQL 一致；默认 book_id 降序；avg_rating 为数字，isbn 为字符串/null |
| BOOK-02 | q=现有书名片段，两侧加空格 | 200；trim 后包含匹配；total 与 LOCATE 查询一致 |
| BOOK-03 | q=% | 只匹配含百分号的书名，与数据库一致，不是匹配全部 |
| BOOK-04 | q=_ | 只匹配含下划线的书名 |
| BOOK-05 | q=反斜杠 | 按字面匹配反斜杠 |
| BOOK-06 | q=! | 按字面匹配感叹号，转义字符自身正确处理 |
| BOOK-07 | q=`' OR 1=1 --` | 普通搜索条件，不扩大结果，不执行注入 |
| BOOK-08 | q 仅两个空格 | 与未搜索时 total 相同 |
| BOOK-09 | q=随机不存在的字符串 | 200；items=[]、total=0，分页字段正常 |
| BOOK-10 | 超大 page | 200；items=[]；不触发 OFFSET 溢出或 500 |
| BOOK-11 | 已存在 year；再叠加 q | 年份精确匹配，组合条件为 AND；total 与 SQL 一致 |
| BOOK-12 | sort=rating_desc | 与 avg_rating DESC、review_count DESC、book_id DESC 的 SQL 前 20 条一致 |
| BOOK-13 | sort=year_desc | 与 publish_year DESC、book_id DESC 的 SQL 前 20 条一致；NULL 最后 |
| BOOK-14 | sort=title_asc | 与 title ASC、book_id ASC 的 SQL 前 20 条一致，使用数据库排序规则 |
| BOOK-15 | GET /books/{真实 ID} | 200；作者 ID/名称/顺序、标签 ID/名称与关联 SQL 一致；无关联时 []；不夹带书评/私人字段 |
| BOOK-16 | GET /books/{不存在但合法的 ID} | 404 BOOK_NOT_FOUND |

中文搜索在人工项 M-06 补充。自动脚本针对当前导入数据将 4294967295 用作不存在的 ID；如以后人为插入该 ID，应调整测试数据选择。

## 8. 书目参数边界（自动，P1）

统一预期为 **400 INVALID_PARAMETER**。PARAM-01～15 请求 /books；PARAM-16～20 为详情路径 ID。

| ID | 参数或路径 | 输入 |
|---|---|---|
| PARAM-01 | page | 0 |
| PARAM-02 | page | -1 |
| PARAM-03 | page | 1.5 |
| PARAM-04 | page | 空值 |
| PARAM-05 | page_size | 0 |
| PARAM-06 | page_size | 101 |
| PARAM-07 | page_size | 空值 |
| PARAM-08 | year | 1449 |
| PARAM-09 | year | 2101 |
| PARAM-10 | year | 空值 |
| PARAM-11 | sort | invalid |
| PARAM-12 | sort | 空值 |
| PARAM-13 | tag_id | 1；此功能暂未启用 |
| PARAM-14 | extra | 1；未知参数 |
| PARAM-15 | q | 256 字符 |
| PARAM-16 | /books/0 | ID 为 0 |
| PARAM-17 | /books/-1 | 负 ID |
| PARAM-18 | /books/abc | 非数字 ID |
| PARAM-19 | /books/1.5 | 小数 ID |
| PARAM-20 | /books/4294967296 | 超出 UINT 范围 |
| PARAM-21 | /books/{真实 ID}?page=1 | 详情不接受查询参数 |

合法边界 page_size=1/100、year=1450/2100、q=255 字符在人工项 M-07 补充；可合法返回空列表。

## 9. 字典与清理（自动）

| ID | 级别 | 操作 | 预期结果 |
|---|---|---|---|
| DICT-01 | P1 | GET /tags?page_size=3，及随机无匹配 q、重复 q | 名称/ID 排序和总数与 SQL 一致；空结果 200；重复参数 400 |
| DICT-02 | P1 | 同上，路径 /authors | 每项仅 author_id/name；其余规则一致 |
| DICT-03 | P1 | 同上，路径 /publishers | 每项仅 publisher_id/name；其余规则一致 |
| CLEAN-01 | P0 | 执行完毕后精确查询/删除本轮账号 | 临时账号全部消失；既有用户、图书、SQL、导入脚本不改动 |

## 10. 人工补充与异常注入

这些项目需记录实际证据，**本文件创建时均为 NOT RUN**。错误注入只用独立 Python 进程，不修改真实 .env，不停止共享 MySQL。需要额外书目数据时，请 R1 准备独立测试库，不能改已有交接库凑测试。

| ID | 级别 | 步骤/前置条件 | 预期结果/证据 |
|---|---|---|---|
| M-01 | P0 | 正常 .env 下分别以 python -m app.app、Flask CLI 启动 | 两种方式均能 GET /health=200；记录命令和响应 |
| M-02 | P0 | 独立进程执行 create_app({SECRET_KEY:None})，再用占位密钥重复 | 明确 ValueError，不启动无有效密钥的服务，不输出密钥值 |
| M-03 | P0 | 独立进程临时设置 DB_PORT=0、abc；DB_HOST 为空 | 连接前抛出明确配置错误，不发出错误网络请求 |
| M-04 | P0 | 独立进程将 DB_PORT 指向未监听端口，用 test_client 调用 /books 和 /health | /books=500 INTERNAL_ERROR，无内部细节；/health 仍=200 |
| M-05 | P1 | 从其他工作目录导入项目 app.db 并 SELECT 1 | 固定读取项目根 .env；查询成功；进程环境变量优先 |
| M-06 | P1 | 若有中文书名，用现有中文片段搜索；PowerShell URL 编码 | 返回中文不乱码；命中与 SQL 一致；无中文样本记 BLOCKED |
| M-07 | P1 | page_size=1/100，year=1450/2100，q=255 字符 | 均 200，允许空列表；items 数量不超过 page_size |
| M-08 | P1 | 选 isbn/publish_year/cover_url 为 NULL 的书，及无作者/标签的书 | JSON null 与 [] 正确；isbn 保留前导零；无样本记 BLOCKED |
| M-09 | P1 | 多作者、多标签、作者名带逗号的测试书 | 列表不重复、total 不膨胀；详情保留独立作者对象和 author_order；可请 R1 准备独立测试库 |
| M-10 | P1 | 合法凭据登录；之后错误密码登录 | 错误登录为 401，不切换到其他账号；凭据不出现在响应/交接截图中 |
| M-11 | P0 | SELECT 一个导入占位哈希账号的 username，用任意测试密码登录 | 401 INVALID_CREDENTIALS，不能把占位哈希当通用密码 |
| M-12 | P1 | 匿名 GET /me?user_id=99；登录后再次请求 | 匿名优先 401，登录后参数错误为 400 |
| M-13 | P0 | 在独立本地实例中模拟注册 commit 失败，检查新增行与连接 | 返回通用 500；无半完成用户；rollback/close 被执行。不要通过修改共享库权限制造故障 |
| M-14 | P1 | 数据库断开错误处理后再次恢复，重复正常列表/登录 | 失败请求不留下坏连接；后续请求正常；不缓存共享连接 |
| M-15 | P1 | R4 用 login_required 保护临时测试视图，读取 g.current_user；测试后移除临时视图 | 匿名 401；登录后身份正确；get_current_user 同一请求可复用，不必改 auth.py |
| M-16 | P1 | R5 在实际 Vite 来源下设置代理、withCredentials，完成登录与 /me | Cookie 正确携带；有效来源写请求通过，错误来源 403；需真实前端配合 |
| M-17 | P0 | 核对 .gitignore 与待交付文件列表 | .env/.env.local 被忽略；.env.example 可提交且无真实凭据；没有 .git 时注明“历史跟踪未验证” |
| M-18 | P1 | 全套脚本连续运行两次，比较报告并核查账号清理 | 两次均 PASS=87 FAIL=0，无本轮账号残留；报告按次另存，避免覆盖证据 |

M-02/M-03/M-04 的安全示例（在项目根目录执行，各自是独立进程）：

```powershell
# 预期 ValueError，验证启动配置；不会修改 .env
.\.venv\Scripts\python.exe -B -c "from app import create_app; create_app({'SECRET_KEY':None})"
.\.venv\Scripts\python.exe -B -c "import os; os.environ['DB_PORT']='0'; from app.db import get_connection; get_connection()"

# 选择确认未监听的端口；预期 books=500、health=200，原有服务不受影响
.\.venv\Scripts\python.exe -B -c "import os; os.environ['DB_PORT']='1'; from app import create_app; a=create_app(); c=a.test_client(); r=c.get('/api/books'); print(r.status_code,r.get_json()); print(c.get('/api/health').status_code)"
```

## 11. 证据记录与交接清单

每个失败/人工用例记录以下信息，不把密码、完整 Cookie、密钥或哈希截图交给组员：

| 用例 ID | 实际状态码/code 或 SQL 结果 | PASS/FAIL/BLOCKED/NOT RUN | 截图/报告位置 | 问题与负责人 |
|---|---|---|---|---|
| 例：AUTH-12 | 200；me 与 session.user_id 一致 | 待填写 | 待填写 | 待填写 |

交给 R4：

- [ ] app/db.py 的 get_connection() 接口；DictCursor、UTC、autocommit=False；业务负责 commit/rollback/close，不共享连接。
- [ ] app/auth.py 的 login_required、get_current_user()、g.current_user；身份取 Session，不信任请求里的 user_id。
- [ ] app/__init__.py 的 APIError/get_json_object；业务模块导出 bp，路由相对 /api，例如 /reviews/{id}。
- [ ] API 契约中 R4 的 9 个计划接口与事务要求；它们当前未实现，不属于 R3 的失败项。

交给 R5：

- [ ] README 的实际启动流程、API 基础地址、同源代理/Cookie 配置。
- [ ] 11 个已实现接口、分页对象、User/BookSummary/BookDetail 和错误码；详情 book_id 从列表取得。
- [ ] 标签筛选/作者筛选/出版社筛选尚未启用，不在前端当作可用能力；不要展示无对应后端的图书写操作。

交付包与结论：

- [ ] 代码、requirements.txt、无真实凭据的 .env.example、API 契约与 README 齐全。
- [ ] 本用例文档、回归脚本、最近一次 JSON 报告/必要截图；scripts/out 被忽略，需单独分享脱敏报告。
- [ ] P0 全通过，P1 的未通过/受阻项有明确说明，临时数据已清理。
- [ ] 下一位组员在自己的环境执行启动与至少一次回归，确认可以继续开发。

结论模板：`R3 自动回归 __/87；人工 P0 __/__；人工 P1 __/__；遗留问题 __；接收人 __；可交接/暂不可交接 __。`

## 12. 本次验证记录

2026-11-18，本机现有 MySQL 导入数据上完成一轮真实 HTTP 回归：**87 PASS，0 FAIL**，测试账号清理通过。人工 M-01～M-18 尚未逐项验收；此记录不等于小组签收或前端全流程验收。交接前请重新运行，附上你自己的报告与人工记录。
