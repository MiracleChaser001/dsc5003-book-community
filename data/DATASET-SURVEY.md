# 数据集选型对比（R2 产出）

对应 `docs/proposal-and-plan.md` §4.1。**结论：采用方案 A（Book-Crossing）。**

本文记录三个候选的对比依据与选择理由，供报告的数据来源小节引用；
字段映射与实际清洗细则以 `data/README.md` 为准，本文只回答"为什么选它"。

---

## 1. 候选对比

| | **A. Book-Crossing** | **B. UCSD Goodreads** | **C. 脚本生成** |
|---|---|---|---|
| 来源 | Ziegler 2004 年 8–9 月爬取 BookCrossing.com | Wan & McAuley, UCSD, 2017 年爬取 goodreads.com | 自己写 |
| 规模 | 271,379 本书 / 278,858 用户 / 1,149,780 条评分 | 全量 2.36M 书 / 876k 用户 / 229M 条交互；**按 genre 有子集** | 随便定 |
| 体积 | 约 55 MB（`BX-CSV-Dump.zip`，3 个 CSV） | 全量 11 GB；最小的 genre 子集也 1–3 GB（gz） | 几 MB |
| 格式 | CSV，`;` 分隔，latin-1 编码 | JSON 行（嵌套），gz 压缩 | — |
| 真实评论文字 | **无** | **有**（Poetry 子集 15.4 万条） | 无 |
| 标签 | 无 | 有 genres / shelves | 无 |
| 字段与 9 表对齐度 | **几乎 1:1** | 需重映射（shelves → reviews / reading_records 要拆） | 自己定 |
| 许可 | 原始发布页声明**限研究用途**；阿里天池镜像标注 CC BY-SA-NC 4.0 | **仅学术用途，禁止再分发，禁止商用** | 无限制 |
| 下载地址 | 原始页面 `.../cziegler/BX/` **2026-11 已 404**；实际从 GitHub 镜像 `ashwanidv100/Recommendation-System---Book-Crossing-Dataset` 的 `BX-CSV-Dump/` 取得（详见 `data/README.md` §1） | `https://cseweb.ucsd.edu/~jmcauley/datasets/goodreads.html` | — |

> ⚠️ 原始链接失效这件事本身要写进报告：说明为什么用了镜像，并给出校验方式
> （字节数 + 记录数），证明拿到的是完整数据而不是被截断的副本。

**引用（IEEE）：**

- [1] C.-N. Ziegler, "Book-Crossing Dataset," 2004. [Online]. Available: http://www2.informatik.uni-freiburg.de/~cziegler/BX/
- [2] M. Wan and J. McAuley, "Item Recommendation on Monotonic Behavior Chains," in *Proc. RecSys*, 2018.

---

## 2. 建议：选 A（Book-Crossing）

理由：

1. **字段对得上，不用造结构。** `BX-Books` 直接给出 title / author / year / publisher，
   `BX-Users` 给出用户，`BX-Book-Ratings` 给出用户-书交互——正好是
   `books` / `authors` / `publishers` / `users` / `reviews` / `reading_records` 要的东西。
2. **体积可控。** 55 MB，本地几分钟导完，S 档和 L 档都能在一台笔记本上跑。
3. **评分是真实行为**，`avg_rating` 排序、E1 索引实验的数字才有意义；
   脚本生成的数据分布是假的，报告里"数据来源与清洗"这一节会写不出内容。

代价与对策：

| 缺陷 | 对策 |
|---|---|
| 没有评论文本 | `reviews.content` 本来就允许 `NULL`；正文由用户在页面里自己写（G3），演示时写几条即可。报告中说明这一取舍 |
| 没有标签 | 按 §4.3 用 20 个主题词对书名做关键词打标，输出命中率 |
| 评分为 0–10，0 表示"只交互未打分" | 0 → 只写 `reading_records.status='read'`；1–10 → 映射到 1–5 星（见 §4 规则 4） |

**如果组里坚持要有真实评论文字**，退一步用 B 的 Poetry 子集（36,514 本书、
273 万条交互、15.4 万条评论），但它会显著拖慢导入和 E1，且体积对 L 档实验偏重。
折中方案：A 作主数据，另从 B 的评论里抽几百条挂到已有书上——不推荐，两套 ISBN 体系对不齐。

**C 不选。** 方案书自己写了"数据处理部分无内容"，等于放弃报告的一整节。

---

## 3. 字段映射（以 A 为例）

### BX-Books.csv → books / publishers / authors / book_authors

| 源字段 | 目标 | 处理 |
|---|---|---|
| `ISBN` | `books.isbn` | 去重；非法/空 → `NULL`（唯一索引允许多个 NULL） |
| `Book-Title` | `books.title` | `html.unescape` 解码实体，去首尾空格，空则跳过；超过 255 字符截断并计数 |
| `Book-Author` | `authors.name` + `book_authors` | 每本书一个作者，`author_order` 恒为 1；源字段没有可靠的多作者分隔符（见 `data/README.md` §6） |
| `Publisher` | `publishers.name` | **为空时统一归到占位社 `Unknown`** |
| `Year-Of-Publication` | `books.publish_year` | 非数字 / `0` / 晚于当前年 / 超出 1450–2100 → `NULL`，并计数 |
| `Image-URL-M` | `books.cover_url` | 优先用 `https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg`，无 ISBN 时用原值 |
| — | `books.avg_rating` / `review_count` | 导入结束后由 `reviews` 聚合回填 |

### BX-Users.csv → users

| 源字段 | 目标 | 处理 |
|---|---|---|
| `User-ID` | `users.user_id` | 直接沿用（保留原 id 便于溯源） |
| — | `users.username` | `user{User-ID}` 生成，保证唯一 |
| — | `users.email` | `user{User-ID}@example.com` 生成，保证唯一 |
| `Location` / `Age` | — | 9 表里没有对应列，**丢弃**，在报告中说明 |

### BX-Book-Ratings.csv → reviews / reading_records

| 源字段 | 目标 | 处理 |
|---|---|---|
| `User-ID` + `ISBN` | `reviews(book_id, user_id)` | 关联不上的直接跳过并计数 |
| `Book-Rating` = 1–10 | `reviews.rating` | `LEAST(5, GREATEST(1, ROUND(r/2)))` |
| `Book-Rating` = 0 | `reading_records(user_id, book_id, 'read')` | **不写 reviews** |
| 同一用户同一书多条 | — | 只留第一条（`uk_reviews_user_book` 会拦住重复） |

---

## 4. 清洗规则（照 §4.2 落地，逐条可查）

1. 来源、许可、地址写进 `data/README.md` 与报告 References。
2. ISBN 去重，同一本书只留一条。
3. 出版年异常 → `NULL`，统计置空条数。
4. 评分 0–10 → 1–5 星；0 只进 `reading_records`。
5. 关联不上的记录跳过，脚本打印跳过条数。
6. 封面走 OpenLibrary ISBN 接口，前端失败显示占位图。
7. 一条命令重建整库：`python scripts/import_data.py --scale S|L`，可重复执行。

---

## 5. 三个坑（schema 决定，改不了）

1. **`books.publisher_id` 是 `NOT NULL`。** Book-Crossing 里 `Publisher` 为空的书不少，
   直接导会被约束挡住。必须先建一行占位出版社（建议 `publisher_id=1, name='Unknown'`），
   把缺失的归过去并在报告里报数。**不要**指望 R1 放宽约束——schema 已冻结。
2. **`uk_books_isbn` 是唯一约束。** 同一 ISBN 在源数据里可能对应不同书名（不同版本/错录），
   去重策略要固定：保留第一条，或保留评分条数最多的那条，写进报告。
3. **许可禁止再分发。** 两个数据集都只允许学术使用：CSV **绝对不要 commit 到 GitHub**。
   `data/` 只放说明文档、导入验证截图与 `scripts/fetch_data.py`，原始文件由 `.gitignore` 排除。

---

## 6. 规模口径（§4.3）

| 档 | 书 | 用户 | 交互（评分 + 阅读记录） | 用途 |
|---|---|---|---|---|
| S | 5,000 | 1,000 | 50,000 | 开发、演示、前端联调 |
| L | 全量 | 全量 | 全量 | E1 索引实验 |

抽样必须**固定随机种子**（如 `random.seed(5003)`），否则两次跑出来的 S 档不一样，
E1 的数字无法复现，报告里"每个数字都能重跑"这条要求就废了。
