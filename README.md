# Book Community

A book community platform built on a relational database. Visitors browse a
catalogue of books, search and sort it, and open a detail page for any title;
signed-in readers rate a book, write a review, and keep it on a personal shelf
under *want to read / reading / read*.

**Course** — DSC5003 Storing and Retrieving Data, Track 1: Database Application
Development.

**Stack** — Vue 3 + Element Plus · Python 3.11+ with Flask and PyMySQL · MySQL 8
(InnoDB). Every query is hand-written SQL; no ORM and no query builder.

---

## What the system does

| Screen | What a user does there |
|---|---|
| Home `/` | Browse a paginated grid; search by title, filter by year, sort by rating / title / recency |
| Book detail `/books/:id` | Read the bibliographic record, author list, publisher, tags, average rating and all reviews |
| Login `/login` | Register an account or sign in; the session lives in a signed cookie |
| Review editor | Write or edit one review per book, with a 1–5 rating; delete your own review |
| Shelf `/shelf` | See every book marked *want to read*, *reading* or *read*, and change the status |
| Personal centre `/me` | Account summary, your reviews and your reading statistics |

Two rules hold everywhere: a visitor can read everything and write nothing, and
a signed-in user can only modify rows they own. Both are enforced in the API —
on every write, not only in the interface that hides the buttons.

## Architecture

```mermaid
flowchart LR
    B["Browser<br/>Vue 3 + Element Plus"]
    A["Flask API<br/>19 domain endpoints + health"]
    M[("MySQL 8 · InnoDB<br/>9 tables · 5 indexes · 1 view")]
    B -->|"HTTP, JSON, session cookie"| A
    A -->|"SQL, PyMySQL, parameterised"| M
```

| Layer | Technology | Responsibility |
|---|---|---|
| Interface | Vue 3, Vue Router, Element Plus, Axios | Rendering, routing, form state; no business rule lives here |
| API | Flask blueprints, one module per domain | Validation, ownership checks, transaction boundaries, JSON shapes |
| Storage | MySQL 8, InnoDB | Keys, `CHECK` constraints, foreign keys, cascade rules, the aggregates behind the rating column |

In development the browser talks to Vite, which proxies `/api` to Flask. In the
portable build, Flask serves `web/dist` and the API on one HTTP port. A separate
local MySQL process handles database connections.

## Features

| Requirement | How it is met | Where |
|---|---|---|
| Register and sign in | Username + password, salted hash, session cookie, logout | `app/auth.py` |
| Book catalogue | Paginated list, keyword search, year filter, three sort orders | `app/books.py`, `web/src/views/HomeView.vue` |
| Book detail | Book row with publisher, author list and tags; rating and review count read from the stored aggregate | `app/books.py`, `web/src/views/BookDetailView.vue` |
| Reviews and ratings | One review per user per book, 1–5 stars, edit and delete own review | `app/reviews.py` |
| Reading status | One of three states per book per user, changeable at any time | `app/reading.py` |
| Personal shelf | All reading records of the current user, grouped by status | `app/reading.py`, `web/src/views/ShelfView.vue` |
| Demo data | 5,000 books / 1,000 users / 12,834 reviews / 50,000 reading records (S) | `scripts/import_data.py` |

The database enforces the invariants the interface only displays: a review
rating outside 1–5 is rejected, the same user cannot review one book twice, and
a reading status outside the three allowed values never gets in.

## Requirements

| Tool | Version | Notes |
|---|---|---|
| MySQL | 8.0.19 or newer | The shelf upsert uses a row alias introduced in 8.0.19. The benchmarks used 8.4.9. |
| Python | 3.11 or newer | developed on 3.13 |
| Node.js | `^20.19.0 \|\| >=22.12.0` | Vite 8 engine range in the lockfile; developed on Node 22 |

## Quick start

### Portable Windows build — nothing to install

The release folder carries its own MySQL server, the Python backend and the
built frontend. Unzip it, double-click `BookCommunity.exe`, and wait while the
first run creates the schema and imports the catalogue; the browser opens when
the server is ready. Data stays in `runtime\mysql-data`, so the next start is
immediate. `--scale L` imports the full catalogue instead of the 5,000-book
sample. Nothing in that folder depends on the machine that built it: ports are
chosen at start-up and every path is resolved from the folder itself.

### From source

From the repository root, create and activate a virtual environment:

```bash
# macOS / Linux
python3 -m venv app/.venv
source app/.venv/bin/activate
```

```bat
:: Windows Command Prompt
py -m venv app\.venv
app\.venv\Scripts\activate.bat
```

Install the backend and locked frontend dependencies from that environment:

```bash
python -m pip install -r requirements.txt
npm ci --prefix web
```

Create the database, then copy `.env.example` to `.env` and fill in the account
the application will use — both steps are detailed under **Database**:

```bash
mysql -u root -p < db/schema.sql
mysql -u root -p < db/indexes.sql
mysql -u root -p < db/views.sql
cp .env.example .env
```

In Windows Command Prompt, use `copy .env.example .env` for that last step.
Create the application account as shown under **Database**, set its password
and a fresh Flask secret in `.env`, and keep `DB_NAME=book_community`.

The catalogue is empty until the dataset is imported (`scripts/fetch_data.py`,
then `scripts/import_data.py --scale S`; see **Data**). After that, one command
starts the API and the frontend and opens the page:

```bash
run.bat                             # Windows — or double-click the file
./run.sh                            # macOS / Linux
```

`scripts/run_dev.py` checks that the database answers, starts both servers,
waits until each one responds, and only then opens the browser. Ctrl+C stops
both; if either server dies the other is stopped too, so a half-running stack is
never left behind. `--no-browser`, `--api-only` and `--web-only` skip part of
it, and a port that is already serving is reused instead of started twice.

MySQL is deliberately not started by that script: the socket, the port and the
account differ per machine, so start it the way you normally do and keep the
connection details in `.env`.

To run the two halves by hand:

```bash
python -m app.app                   # API on 5000, health at /api/health

# second terminal
cd web && npm run dev               # frontend on 5173, proxies /api
```

## Database

Nine tables, one view, five indexes:

| Group | Objects |
|---|---|
| Catalogue | `books`, `authors`, `book_authors`, `publishers`, `tags`, `book_tags` |
| People and activity | `users`, `reviews`, `reading_records` |
| View | `v_book_detail` — one row per book with its publisher, ordered authors, average rating and review count. The detail API fetches tags separately. |
| Indexes | `idx_books_title`, `idx_books_year_rating`, `idx_reviews_book`, `idx_rr_user_status`, `idx_book_tags_tag` |

Build order matters: the indexes and the view need the tables, and the demo rows
are what the constraint tests assert on.

```bash
mysql -u root -p < db/00_reset.sql      # optional: drop the database first
mysql -u root -p < db/schema.sql
mysql -u root -p < db/indexes.sql
mysql -u root -p < db/views.sql
mysql -u root -p < db/data_insert.sql   # demo rows for the constraint tests
```

`db/queries.sql` holds the five queries the report walks through: title search,
top-rated books, one user's reading records, all reviews of one book, and books
by tag.

The application connects with a dedicated account that holds only `SELECT`,
`INSERT`, `UPDATE` and `DELETE` — never `root`, and never `DROP` or `ALTER`:

```sql
CREATE USER 'book_user'@'localhost' IDENTIFIED BY '<your-password>';
GRANT SELECT, INSERT, UPDATE, DELETE ON book_community.* TO 'book_user'@'localhost';
```

Copy `.env.example` to `.env` in the project root and fill in the values. `.env`
is gitignored; only the placeholder template is committed.

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # FLASK_SECRET_KEY
```

## Data

The repository excludes the raw Book-Crossing CSVs. Before importing, set
`DB_ADMIN_USER` and `DB_ADMIN_PASSWORD` in the local `.env` for an account
permitted to truncate the project tables. Keep the application account's
permissions at CRUD. Fetch the files, then choose one scale:

```bash
python scripts/fetch_data.py                # download + verify into data/raw/
python scripts/import_data.py --scale S     # 5,000 books — development and demo
```

For the full E1 dataset, run `python scripts/import_data.py --scale L` instead.
Each import replaces the previous contents of the nine tables.

| Scale | Books | Users | Reviews | Reading records | Used for |
|---|---|---|---|---|---|
| S | 5,000 | 1,000 | 12,834 | 50,000 | development, demo, video |
| L | 271,061 | 92,107 | 383,852 | 1,031,174 | the index experiment |

S is not a random sample: ratings cluster on a few best-sellers, so a random
5,000 would leave most pages at zero stars. It takes the 5,000 most-reviewed
titles instead. `data/README.md` holds the source, the licence, the field-by-field
mapping and the row counts.

`import_data.py` replaces the contents of every table, so run the constraint
tests **before** importing, not after.

## API

Nineteen endpoints plus a health probe, all under `/api`. Full request and
response shapes, status codes and error codes are in `docs/api-contract.md`.

| Group | Endpoints |
|---|---|
| Health | `GET /health` |
| Auth | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/session`, `GET /me` |
| Catalogue | `GET /books`, `GET /books/{id}`, `GET /tags`, `GET /authors`, `GET /publishers` |
| Reviews | `GET /books/{id}/reviews`, `POST /books/{id}/reviews`, `PUT /reviews/{id}`, `DELETE /reviews/{id}`, `GET /me/reviews` |
| Reading | `GET /books/{id}/reading-status`, `PUT /books/{id}/reading-status`, `DELETE /books/{id}/reading-status`, `GET /me/shelf` |

Lists are paged with `page` and `page_size` (capped at 100) and wrapped as
`{"items": [...], "total": n, "page": p, "page_size": s}`. Failures carry
`{"error": {"code": "...", "message": "..."}}`, so the frontend branches on a
stable code rather than on prose.

## Experiments

Both scripts write CSV results to `scripts/out/` with the scale in the
filename. To produce charts on a repeat run, install Matplotlib in the active
environment with `python -m pip install matplotlib`. After importing S, run:

```bash
python scripts/bench_index.py --runs 20 --label S
python scripts/bench_concurrency.py --users 20 --rounds 3 --label S
```

E2 writes `fig-e2-lost-update-S.png` using the first round's stored and
committed review counts. To repeat at L, import L first and pass `--label L`
to both scripts. The label names the output files.

### E1 — do the five indexes pay for themselves

Twenty runs per query, mean reported; L scale, buffer pool 128 MB.

| Query | Without indexes | With indexes | Change | Plan |
|---|---|---|---|---|
| Q1 · first 20 books from one year, highest rated first | 57.0 ms | 0.44 ms | **128×** | `idx_books_year_rating`, backward index scan, sort removed |
| Q4 · latest 20 reviews of one book | 1.63 ms | 0.48 ms | **3.4×** | `idx_reviews_book`, backward index scan |
| Q5 · first 20 entries on one reader's shelf, filtered by status | 7.04 ms | 6.98 ms | 1.01× | optimizer chose `PRIMARY` and filesort in both plans |

The third row is the useful one: an index that exists is not an index the
optimizer uses. Q1 and Q4 also scale — at S the same indexes buy 3.9× and 1.16×,
so the benefit grows with the table.

### E2 — twenty users rating the same book at once

| Variant | What the write does | Stored review count | Stored average |
|---|---|---|---|
| A · read–modify–write | read the summary, add one, write it back | Stored count 1; all 20 reviews committed | 1.00 or 5.00 instead of 3.00 at S |
| B · row lock | `SELECT ... FOR UPDATE`, then update | 20 | 3.0 (one 0.01 drift at L) |
| C · recompute | lock the book, insert the review, recompute from `reviews` | Stored count 20 | 3.0, all six rounds |

A is the lost-update anomaly the course describes; B and C are the two fixes,
and the application uses them together: every write takes the `books` row with
`SELECT ... FOR UPDATE` first, then recomputes the aggregate from `reviews` in
the same transaction. The lock serialises the writers; the recomputation keeps
the stored average honest even if a review is edited or deleted.

E1 uses `DB_ADMIN_USER` and `DB_ADMIN_PASSWORD` to change indexes. E2 uses
the application account to create and remove its test records.

## Verification

| Check | What it covers | Result |
|---|---|---|
| `python scripts/test_constraints.py` | Duplicate username, ISBN and shelf key; invalid publisher, rating, year and reading status | 7 / 7 rejected |
| `python scripts/test_r3_api.py` | Auth and catalogue over real HTTP against a server it starts itself | 87 / 87 |
| `python scripts/check_r4_endpoints.py` | Reviews, shelf and ownership rules through the Flask test client | 98 / 98 |
| `TESTING.md` | Manual acceptance: every screen, in order, with the expected result | click-through checklist |

The first script expects exactly the demo rows in `db/data_insert.sql`; the
other two create their own data and clean up after themselves, so they can run
against an imported database.

## Repository layout

```
.
├── db/                     SQL — the database is defined here
│   ├── 00_reset.sql        drop the database, for a clean rebuild
│   ├── schema.sql          9 tables, constraints, foreign keys
│   ├── indexes.sql         the five performance indexes
│   ├── indexes_drop.sql    drop them, for the E1 experiment
│   ├── views.sql           v_book_detail
│   ├── queries.sql         the five queries discussed in the report
│   └── data_insert.sql     demo rows for the constraint tests
├── app/                    Flask application package
│   ├── __init__.py         create_app, APIError, JSON helpers
│   ├── app.py              entry point
│   ├── db.py               connection factory (reads .env)
│   ├── auth.py             register, login, logout, session
│   ├── books.py            list, detail, tags, authors, publishers
│   ├── reviews.py          review list and the three owner-only writes
│   └── reading.py          reading status and the personal shelf
├── web/                    Vue 3 frontend, one view per route
├── desktop/                portable launcher for local MySQL and the web app
├── packaging/              assembly of the portable Windows package
├── scripts/                import, tests, experiments, dev runner
├── run.bat, run.sh         start both servers, then the browser
├── data/                   dataset notes; data/raw/ is not committed
├── docs/                   ER diagram, API contract, work split
├── TESTING.md              manual acceptance checklist
└── requirements.txt        Python dependencies
```

## Documentation

| File | Contents |
|---|---|
| `docs/er-diagram.md` | ER diagram (Mermaid) and cardinality notes |
| `docs/api-contract.md` | All endpoints, request and response shapes, error codes |
| `docs/team-roles.md` | What R1–R6 each built, and which files each owns |
| `data/README.md` | Dataset source, licence, field mapping, cleaning counts |
| `TESTING.md` | Manual acceptance checklist, screen by screen |

## Data source and citation

The dataset is **Book-Crossing**, collected by Cai-Nicolas Ziegler through a
four-week crawl of BookCrossing.com (August–September 2004): 271,379 books,
278,858 users and 1,149,780 ratings. It is used solely for academic coursework,
is not redistributed with this repository, and is credited to its author:

> C.-N. Ziegler, S. M. McNee, J. A. Konstan, and G. Lausen, "Improving
> Recommendation Lists Through Topic Diversification," in *Proc. 14th Int.
> World Wide Web Conf. (WWW)*, 2005, pp. 22–32.

Book covers are loaded from `covers.openlibrary.org`, which serves them
publicly. The frontend never depends on that request: every cover slot is first
painted with a placeholder generated from the title, and the remote image fades
in over it only after it loads. A slow, blocked or offline request therefore
leaves a readable placeholder instead of an empty block.

## Notes for developers

- The browser should reach the API through Vite in development. `vite.config.js`
  keeps `changeOrigin: false` on purpose: the backend compares the received
  `Host` with `Origin` to reject cross-site writes, and rewriting `Host` makes
  every `POST`, `PUT` and `DELETE` fail with `403 ORIGIN_NOT_ALLOWED`.
- The session cookie is `SameSite=Lax`, so a cross-origin XHR drops it. Open the
  URL the frontend prints rather than calling the API port directly from a page
  served elsewhere.
- `create_app` mounts every module that exports a `bp` blueprint under `/api`, so
  a module that is missing is skipped instead of breaking start-up.

## Academic integrity

All application code in this repository is written by the group. External
datasets and libraries are cited above; no code was copied without attribution.
