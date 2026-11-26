# Douban-like Book Management System

A book community platform built on a relational database: browse and search
books, read and write reviews, and keep a personal reading shelf
(*want to read / reading / read*).

**Course** — DSC5003 Storing and Retrieving Data, Track 1: Database
Application Development.

**Stack** — Vue 3 + Element Plus · Python 3.11+ + Flask + PyMySQL · MySQL 8 (InnoDB).

---

## Status

| Part | Status |
|---|---|
| Schema, constraints, indexes, view | ✅ `db/` — verified on MySQL 8.4 |
| ER diagram | ✅ `docs/er-diagram.md` |
| API contract (20 endpoints) | ✅ `docs/api-contract.md` |
| Project plan & roles | ✅ `docs/proposal-and-plan.md`, `docs/team-roles.md` |
| Python dependencies | ✅ `requirements.txt` (root) |
| Data import (Book-Crossing, S / L) | ✅ `scripts/import_data.py` — 271,061 books at L |
| Constraint tests | ✅ `scripts/test_constraints.py` — 7/7 |
| Backend: catalog, auth, dictionaries | ✅ `app/` — 11 endpoints, `scripts/test_r3_api.py` 87/87 |
| Backend: reviews, shelf | ✅ `app/reviews.py`, `app/reading.py` — 9 endpoints, `scripts/check_r4_endpoints.py` 98/98 |
| Vue app | ✅ `web/` — 6 pages, browse / search / review / shelf; `npm run build` passes |
| Experiments E1 / E2 | ✅ `scripts/bench_index.py`, `scripts/bench_concurrency.py` |
| Portable Windows build | ✅ `desktop/` + `packaging/` — one exe starts MySQL, the API and the UI |
| Manual acceptance script | ✅ `TESTING.md` — click-through checklist with expected results |
<!-- ✅ done · 🟡 partial · ⬜ not started -->

---

## Repository layout

```
.
├── db/                     SQL — the database is defined here
│   ├── 00_reset.sql        drop the database, for a clean rebuild
│   ├── schema.sql          9 tables, constraints, foreign keys
│   ├── indexes.sql         the five performance indexes
│   ├── indexes_drop.sql    drop them, for the E1 experiment
│   ├── views.sql           v_book_detail
│   ├── queries.sql         the five demo queries
│   └── data_insert.sql     demo rows used by the constraint tests and the video
├── app/                    Flask application package
│   ├── __init__.py         create_app, APIError, JSON helper
│   ├── app.py              entry point
│   ├── db.py               connection factory (reads .env)
│   ├── auth.py             register / login / logout / session
│   ├── books.py            book list, detail, tags, authors, publishers
│   ├── reviews.py          review list and the three owner-only writes
│   └── reading.py          reading status and the personal shelf
├── web/                    Vue 3 frontend
├── desktop/                portable launcher: MySQL, API and frontend in one process
├── packaging/              assembly of the portable Windows package
├── scripts/                data import, tests, experiments
├── run.bat                 start both servers, then the browser (Windows)
├── run.sh                  the same for macOS / Linux
├── data/                   dataset notes; `data/raw/` is not committed
└── docs/                   ER diagram, API contract, plan, roles, test cases
```

`TESTING.md` at the root is the manual acceptance checklist: it walks through the
six pages in order and states what each step should show.

## Requirements

| Tool | Version | Check |
|---|---|---|
| MySQL | 8.0.16 or newer | `mysql --version` |
| Python | 3.11+ | `python --version` |
| Node.js | 18+ | `node --version` |

MySQL 8.0.16 is the minimum because `CHECK` constraints are only enforced from
that version onward.

## Database setup

Each member runs their own local MySQL 8 instance; nothing in the repository
depends on a particular machine or port. Run the files in this order — the
indexes and the view need the tables, and the demo rows are what the
constraint tests assert on:

```bash
mysql -u root -p < db/00_reset.sql      # optional: drop the database first
mysql -u root -p < db/schema.sql
mysql -u root -p < db/indexes.sql
mysql -u root -p < db/views.sql
mysql -u root -p < db/data_insert.sql   # demo rows
```

Re-running `schema.sql` recreates the tables; `00_reset.sql` is what removes
the database. Only use either when you mean to start from empty.

Verify:

```sql
USE book_community;
SHOW TABLES;        -- 9 tables
SHOW INDEX FROM books;
SELECT * FROM v_book_detail LIMIT 5;
```

Then run the negative tests, which expect exactly that demo data:

```bash
python scripts/test_constraints.py        # 7 cases, all must pass
```

`import_data.py` replaces the contents of every table, so run the constraint
test **before** importing the real dataset.

### Application account

The app connects with a dedicated account that has only `SELECT`, `INSERT`,
`UPDATE` and `DELETE` — never `root`, and never `DROP` or `ALTER`. Create it
once per machine:

```sql
CREATE USER 'book_user'@'localhost' IDENTIFIED BY '<your-password>';
GRANT SELECT, INSERT, UPDATE, DELETE ON book_community.* TO 'book_user'@'localhost';
```

Copy `.env.example` to `.env` in the project root and fill in the values:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # FLASK_SECRET_KEY
```

`.env` is gitignored; only the placeholder template is committed. The
least-privilege setup is deliberate and worth one sentence in the report.

## Data

The dataset is **not** committed — the Book-Crossing licence forbids
redistribution, and `.gitignore` excludes `data/raw/`. Fetch and verify it once,
then import:

```bash
python scripts/fetch_data.py                # download + verify into data/raw/
python scripts/import_data.py --scale S     # 5,000 books, demo + development
python scripts/import_data.py --scale L     # 271,061 books, for E1
```

`data/README.md` holds the source, the licence, the completeness check (row
counts and byte sizes) and the field-by-field mapping;
`data/report-section.md` is the same material written as a report section. The
import script finds `data/raw/` on its own and prints how many rows it kept,
skipped and nulled.

## Running the application

Install once:

```bash
python -m venv app/.venv
app\.venv\Scripts\activate           # macOS/Linux: source app/.venv/bin/activate
pip install -r requirements.txt
cd web && npm install && cd ..
```

Then one command starts both servers and opens the page:

```bash
run.bat            # Windows — or just double-click the file
./run.sh           # macOS / Linux
```

`scripts/run_dev.py` checks that the database answers, starts Flask on 5000 and
Vite on 5173, waits until both respond, and only then opens
`http://localhost:5173`. Ctrl+C stops both; if either server dies the other one
is stopped too, so a half-running stack is never left behind. `--no-browser`,
`--api-only` and `--web-only` skip part of it, and a server that is already
running on either port is reused instead of started twice.

MySQL is deliberately not started by the script: the port, the socket and the
account differ per machine, so start it the way you normally do and keep the
connection details in `.env`. The script reports the row counts it found, which
makes an un-imported database obvious before the browser opens.

To run the two halves by hand instead:

```bash
python -m app.app                    # http://127.0.0.1:5000/api/health

# frontend (second terminal)
cd web
npm run dev                          # http://localhost:5173
```

### Single port, no Node at run time

Once `web/dist` exists (`npm run build`), the API serves the built frontend
itself: `/` returns the app, unknown paths fall back to `index.html` so a
reload on `/books/42` works, `/api/...` keeps answering JSON, and
`FRONTEND_ORIGIN` is not needed because the browser and the API share an
origin. That is how the portable build below runs.

## Portable build (Windows)

`desktop/` is a launcher that brings the whole system up from one executable:
it starts the MySQL server that ships beside it, creates the schema, imports
the catalogue on first run, serves the API and the built frontend on one port,
and opens the browser.

```bash
npm --prefix web run build                       # frontend bundle
python desktop/build_exe.py                      # -> build/exe/BookCommunity
python packaging/assemble_portable.py --mysql-zip mysql-8.4.3-winx64.zip
```

The last step copies the server subset out of the official MySQL archive,
adds `data/raw/` and `packaging/START-HERE.txt`, and writes
`dist/portable/dsc5003-book-community-portable-win64.zip`. Build it from a
copy of the project in a short neutral path if the executable is going to
other people: the build path is embedded in the archive.

Nothing in the launched folder depends on the machine that built it — the
ports are picked at start-up and every path is resolved from the folder holding
the executable.

The browser talks to 5173 only; Vite proxies `/api` to Flask. Do not call
`:5000` directly — the session cookie is `SameSite=Lax`, so a cross-origin XHR
would drop it. `vite.config.js` keeps `changeOrigin: false` on purpose: the
backend compares the received `Host` with the `Origin` header to reject
cross-site writes, and rewriting `Host` makes every POST/PUT/DELETE fail with
403 `ORIGIN_NOT_ALLOWED`. Open the URL Vite prints; it binds `localhost`, which
is not always reachable as `127.0.0.1`.

`create_app` mounts every module that exports a `bp` Blueprint under `/api`,
so a module that is not written yet is simply skipped instead of breaking
startup. Two scripted checks cover the backend without a browser:

```bash
python scripts/test_r3_api.py          # starts its own server, 87 HTTP checks
python scripts/check_r4_endpoints.py   # Flask test client, 98 contract checks
```

## Experiments

| ID | What it measures | Script | Report section |
|---|---|---|---|
| E1 | Query time with and without the five indexes, at S and L | `scripts/bench_index.py --label L` | Evaluation 5.2 |
| E2 | Lost update when twenty users rate the same book | `scripts/bench_concurrency.py --label S` | Evaluation 5.3 |

Both write raw results to `scripts/out/` (gitignored) with the scale in the
file name; the report's figures are generated from those files. E1 needs an
account allowed to run DDL, so both scripts read `DB_ADMIN_USER` /
`DB_ADMIN_PASSWORD` from `.env` when present — the application account is
limited to CRUD on purpose and cannot drop an index.

## Documentation

| File | Contents |
|---|---|
| `docs/proposal-and-plan.md` | problem, scope, roles, data options |
| `docs/er-diagram.md` | ER diagram (Mermaid) + cardinality notes |
| `docs/api-contract.md` | all 20 endpoints, request/response shapes, error codes |
| `docs/r3-test-cases.md` | R3's manual test cases and the limits of the script |
| `docs/team-roles.md` | who owns which files, contribution statements |
| `docs/handoff-r4.md` | which files implement endpoints 8–16, and how they attach |
| `docs/evaluation-r4.md` | Evaluation chapter draft (sections 5.1–5.4) |
| `data/README.md` | dataset source, licence, field mapping, cleaning counts |
| `data/report-section.md` | the same material written as a report section |

## Data source & citation

The dataset is **Book-Crossing**, collected by Cai-Nicolas Ziegler through a
four-week crawl of BookCrossing.com (August–September 2004): 271,379 books,
278,858 users and 1,149,780 ratings. It is used solely for academic
coursework, is not redistributed with this repository, and is credited to its
author:

> C.-N. Ziegler, S. M. McNee, J. A. Konstan, and G. Lausen, "Improving
> Recommendation Lists Through Topic Diversification," in *Proc. 14th Int.
> World Wide Web Conf. (WWW)*, 2005, pp. 22–32.

Book covers are loaded from `covers.openlibrary.org`, which serves them publicly.
The frontend never depends on that request: every cover slot is first painted
with a placeholder generated from the title, and the remote image fades in over
it only after it loads. A slow, blocked or offline request therefore leaves a
readable placeholder instead of an empty block.

## Academic integrity

All application code in this repository is written by the group. External
datasets and libraries are cited; no code was copied without attribution.
