# Data — Book-Crossing import (R2)

Everything the database needs to be rebuilt from raw files.
Script: `scripts/import_data.py`. Schema: `db/schema.sql` (owned by R1).

---

## 1. 来源与许可

| 项目 | 内容 |
|---|---|
| 数据集 | Book-Crossing |
| 采集者 | Cai-Nicolas Ziegler，2004 年 8–9 月，4 周爬取 BookCrossing.com |
| 规模 | 271,379 本书 / 278,858 用户 / 1,149,780 条评分（显式 1–10 + 隐式 0） |
| 许可 | **仅限研究用途**，使用时须致谢原作者。数据集**不得再分发、不得商用** |
| 原始页面 | `http://www2.informatik.uni-freiburg.de/~cziegler/BX/` — **2026-11 实测已 404，链接失效** |
| 获取方式 | 由组内成员提供 `data/raw/` 下的三个 CSV（R2 已校验完整性，见下表）。**不要自己从网上另找镜像下载**——实测多数镜像的 `BX-Books.csv` 是截断的坏文件 |
| 原始出处 | GitHub 镜像 `ashwanidv100/Recommendation-System---Book-Crossing-Dataset`（`BX-CSV-Dump/` 目录） |
| 访问日期 | 2026-11-15 |

**数据放在哪里**：CSV 放在项目根目录的 `data/raw/` 里，脚本按以下顺序自动查找，
找到即用，**不需要加参数**：

1. `data/raw/`（**仓库约定位置**）
2. 项目根目录下的 `data-raw/`（R2 本地开发时用的布局，兼容保留）
3. 项目根目录的**上一级**目录下的 `data-raw/`
4. 都没有 → 运行时手动指定：`python scripts/import_data.py --scale S --data-dir 你的路径`

> 注意：GitHub 上的仓库**不含** CSV（被 `.gitignore` 排除）。
> 从 GitHub 拿到代码的人需自行获取 CSV，放进上述任一位置即可。

**许可边界**：数据仅限本课程项目组内部使用。CSV **不进 git、不发公开网盘、
不传给组外人员**；GitHub 仓库里只保留本文件和导入脚本，来源声明写在根目录
`README.md` 的 *Dataset attribution* 一节。`.gitignore` 已包含 `data/raw/*`、`data-raw/` 与 `*.csv`。

### 文件完整性校验

镜像可能给出截断文件（实测第一次下载的 `BX-Books.csv` 少了 7,632 条记录，
末行只有 5 个字段）。导入前必须核对：

| 文件 | 字节数 | 记录数（含表头） |
|---|---|---|
| `BX-Books.csv` | 77,516,059 | 271,379 |
| `BX-Users.csv` | 12,005,298 | 278,858 |
| `BX-Book-Ratings.csv` | 29,532,495 | 1,149,780 |

```bash
python - <<'EOF'
import csv
csv.field_size_limit(10**9)
for f in ("BX-Books.csv", "BX-Users.csv", "BX-Book-Ratings.csv"):
    with open(f, encoding="latin-1", newline="") as fh:
        r = csv.reader(fh, delimiter=";"); next(r)
        print(f, sum(1 for _ in r))
EOF
```

三个数字对不上就换镜像重下，不要带着截断文件往下走。

---

## 2. 文件与格式

| 文件 | 分隔符 | 编码 | 主要列 |
|---|---|---|---|
| `BX-Books.csv` | `;` | latin-1 | ISBN, Book-Title, Book-Author, Year-Of-Publication, Publisher, Image-URL-S/M/L |
| `BX-Users.csv` | `;` | latin-1 | User-ID, Location, Age |
| `BX-Book-Ratings.csv` | `;` | latin-1 | User-ID, ISBN, Book-Rating |

CSV 用双引号包裹字段，字段内可能含 `;` 和换行，**必须用 CSV 解析器读，不能按行切**。

---

## 3. 数据字典（源字段 → 目标表.字段）

### BX-Books.csv

| 源字段 | 目标 | 转换规则 |
|---|---|---|
| `ISBN` | `books.isbn` | 去重，只留首条；空值 → `NULL` |
| `Book-Title` | `books.title` | `html.unescape` 解码（`&amp;` → `&`），去首尾空格；为空则整行跳过 |
| `Book-Author` | `authors.name` + `book_authors` | 每本书一个作者，`author_order` 恒为 1（见 §5） |
| `Publisher` | `publishers.name` | 空 → 归入占位出版社 `Unknown`（`publisher_id=1`） |
| `Year-Of-Publication` | `books.publish_year` | 非数字 / 超出 1450–2100 / 晚于当前年 → `NULL` |
| `Image-URL-M` | `books.cover_url` | 有 ISBN 时改用 `https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg`，否则用原值 |

### BX-Users.csv

| 源字段 | 目标 | 转换规则 |
|---|---|---|
| `User-ID` | `users.user_id` | 沿用原 id，便于溯源 |
| — | `users.username` | 生成 `user{User-ID}` |
| — | `users.email` | 生成 `user{User-ID}@example.com` |
| `Location`、`Age` | — | **9 表中无对应列，丢弃**（报告中说明） |

### BX-Book-Ratings.csv

| 源字段 | 目标 | 转换规则 |
|---|---|---|
| `User-ID` + `ISBN` | `reviews` / `reading_records` | 关联不上已知书或用户的记录跳过 |
| `Book-Rating` 1–10 | `reviews.rating` | `min(5, max(1, round(r/2)))` |
| `Book-Rating` = 0 | `reading_records.status='read'` | **不写 reviews**（隐式行为，无星级） |
| — | `reading_records.status` | 有评分时：≥3 星 → `read`，<3 星 → `reading` |

---

## 4. 规模档位

| 档 | 命令 | 书 | 用户 | 交互 | 用途 |
|---|---|---|---|---|---|
| S | `--scale S` | 5,000 | 1,000 | 50,000 | 开发、演示 |
| L | `--scale L` | 271,061 | 92,107 | 1,031,174 | E1 索引实验 |

S 档不是随机抽书：Book-Crossing 的评分极度集中在少数畅销书上，随机抽 5,000 本
只能带出约 2,000 条评分，页面会显得"全是 0 分"。因此 S 档按**评分数排名取前 5,000 本**，
再从中选最活跃的 1,000 个用户。抽样固定 `random.seed(5003)`，两档都可重复复现。

---

## 5. 本次实际清洗计数（`--scale S`，2026-11-22 重跑）

| 指标 | 数量 |
|---|---|
| 读入书目 | 271,376（另有 3 行结构损坏被跳过） |
| ISBN 重复 | 315（按大小写不敏感口径，见下） |
| 出版年置空 | 4,650（超范围 4,620 + 非数字 19 + 未来 11） |
| 读入评分 | 1,149,780 |
| 评分关联不到书 | 815,072 |
| 隐式评分转阅读记录 | 37,166 |
| **入库书籍** | **5,000** |
| **入库用户** | **1,000** |
| **入库书评** | **12,834** |
| **入库阅读记录** | **50,000** |
| 出版社 / 作者 | 390 / 1,452 |
| 标签关联 / 被打标书 | 1,228 / 1,091 |

L 档对应数字：书 271,061、用户 92,107、书评 383,852、阅读记录 1,031,174、
出版社 16,590、作者 99,357、被打标书 67,740。
用户数从 278,858 降到 92,107，是因为只有与其他书产生过交互的用户才入库，
避免 `users` 变成一张没人引用的空表。

> **2026-11-22 修正（ISBN 去重口径）**：`uk_books_isbn` 使用
> `utf8mb4_0900_ai_ci`，对大小写与重音都不敏感，因此 `000225669X` 与
> `000225669x` 在库内是同一个 ISBN。原脚本按精确字符串去重（记为 1 条重复、
> 书评 12,754 条），在 L 档会直接撞唯一键失败（error 1062）。现在书本与评分
> 两侧都按同一套 collation 口径生成 key，结果：L 档 315 条 ISBN 因大小写
> 差异被合并（书 271,061 本），S 档多关联回 80 条评分（书评 12,834 条）。
> 表格已按重跑结果更新，报告引用这组数字。

---

## 6. 已知限制（报告里要写）

1. **每本书只有一个作者。** 源数据的作者字段没有可靠分隔符：含 `;` 的 11 条是编码损坏
   （`William Goldi;Ng` 实为 William Golding），而 `&amp;` 本身带分号。
   因此 `book_authors.author_order` 恒为 1，多作者场景由建库时的演示数据体现。
2. **没有评论文本。** `reviews.content` 为 `NULL`；正文由用户在页面上写（G3）。
3. **没有标签。** 用 20 个主题词按书名关键词打标，S 档命中 1,091 / 5,000 本（21.8%），
   未命中的书无标签。
4. **丢弃了 Location 与 Age。** 9 表模型没有对应字段。
5. **许可限制。** 数据仅用于课程作业，不再分发。

---

## 7. 用法

```bash
# 依赖（与仓库根的 requirements.txt 一致）
pip install pymysql python-dotenv

# 先建库（R1 的脚本），顺序不能换
mysql -u root -p < db/00_reset.sql      # 仅当库里已有旧表时需要
mysql -u root -p < db/schema.sql
mysql -u root -p < db/indexes.sql
mysql -u root -p < db/views.sql

# 再导数据（会先清空 9 张表，可重复执行）
python scripts/import_data.py --scale S

# 只看解析结果、不碰数据库
python scripts/import_data.py --scale S --dry-run
```

连接参数来自仓库根的 `.env`（`DB_HOST` / `DB_PORT` / `DB_USER` / `DB_PASSWORD` / `DB_NAME`，
模板见 `.env.example`），与 Flask 应用共用一份配置，不再单独设 `MYSQL_PASSWORD`。
需要临时指定别的实例时：

```bash
python scripts/import_data.py --scale S --host 127.0.0.1 --port 3306 --user root --database book_community
```

### 与 `db/schema.sql` 列宽的配合

R1 的 `books.title` 是 `VARCHAR(255)`，而 Book-Crossing 里有 1 条书名长 256 字符。
MySQL 严格模式下这一行会让整批插入失败，所以导入脚本会**截断到 255 并按
`title_truncated` 计数**（S / L 档均为 1 条）。更彻底的做法是把列放宽到
`VARCHAR(512)`，但那要改 R1 的 schema，留待组内决定。

脚本结束会打印导入行数、跳过行数、置空字段数（对应方案书 §6.6 的输出要求）。

---

## 8. 引用（IEEE）

> [1] C.-N. Ziegler, "Book-Crossing Dataset," 2004. [Online].
> Available: http://www2.informatik.uni-freiburg.de/~cziegler/BX/
> (accessed Nov. 15, 2026).
>
> [2] C.-N. Ziegler, S. M. McNee, J. A. Konstan, and G. Lausen,
> "Improving Recommendation Lists Through Topic Diversification,"
> in *Proc. 14th Int. World Wide Web Conf. (WWW)*, 2005, pp. 22–32.

---

## 9. 报告声明段落（Data source and cleaning 一节直接粘贴）

> The dataset used in this project is the Book-Crossing dataset collected by
> Cai-Nicolas Ziegler through a four-week crawl of the BookCrossing.com
> community (August–September 2004), comprising 271,379 books, 278,858 users
> and 1,149,780 ratings. The dataset is publicly available for non-commercial
> research purposes and is used here solely for academic coursework. In
> accordance with its terms of use, the raw CSV files are not redistributed
> with this project's source code; they are shared only within the project
> team, and the dataset is credited to its original author [1][2].

报告致谢（Acknowledgements）部分如需一句话版本：

> We thank Cai-Nicolas Ziegler for making the Book-Crossing dataset publicly
> available for research purposes.
