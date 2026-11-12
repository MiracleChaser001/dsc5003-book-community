# Douban-like Book Management System

A book community platform built on a relational database: browse and search
books, read and write reviews, and keep a personal reading shelf
(*want to read / reading / read*).

**Course** — DSC5003 Storing and Retrieving Data, Track 1: Database
Application Development.

**Stack** — Vue 3 + Element Plus · Python 3.11 + Flask + PyMySQL · MySQL 8 (InnoDB).

---

## Status

This repository currently holds the **design artefacts**.
Application code is added by R3/R4/R5 per `docs/team-roles.md`.

| Part | Status |
|---|---|
| Schema, constraints, indexes, view | ✅ `db/` |
| ER diagram | ✅ `docs/er-diagram.md` |
| API contract (20 endpoints) | ✅ `docs/api-contract.md` |
| Project plan & roles | ✅ `docs/proposal-and-plan.md` |
| Python environment | ✅ `.venv` + `requirements.txt` (Flask, PyMySQL, pandas) |
| Local MySQL instance (port 3307) | ✅ running, `book_community` created and verified |
| Flask app | 🟡 skeleton with `/api/health` — endpoints: R3 / R4 |
| Vue app | 🟡 scaffold, `npm run build` passes — pages: R5 |
| Data import script | ⬜ R2 |
| Experiments E1 / E2 | ⬜ R2 / R4 |

---

## Repository layout

```
.
├── db/                     SQL — the database is defined here
│   ├── schema.sql          9 tables, constraints, foreign keys   (R1)
│   ├── indexes.sql         the five performance indexes          (R2)
│   ├── indexes_drop.sql    drop them, for the E1 experiment      (R2)
│   ├── views.sql           v_book_detail                         (R2)
│   └── queries.sql         the five demo queries                 (R2)
├── app/                    Flask backend                          (R3 / R4)
├── web/                    Vue 3 frontend                         (R5)
├── scripts/                data import + experiments              (R2 / R4)
├── data/raw/               raw dataset files (not committed)
└── docs/                   ER diagram, API contract, plan, roles
```

## Requirements

| Tool | Version | Check |
|---|---|---|
| MySQL | 8.0.16 or newer | `mysql --version` |
| Python | 3.11+ | `python --version` |
| Node.js | 18+ | `node --version` |

MySQL 8.0.16 is the minimum because `CHECK` constraints are only enforced from
that version onward.

## Local database instance (port 3307)

The group uses its **own** MySQL 8.4 instance, not the machine's `MySQL84`
service on port 3306, so the project never touches other databases on the
same laptop.

| Item | Value |
|---|---|
| Directory | `C:\Users\Miracle chaser\MySQLBookCommunity` |
| Port | `3307` (bound to `127.0.0.1` only) |
| Data directory | `...\MySQLBookCommunity\data` |
| Config file | `...\MySQLBookCommunity\my.ini` |
| Server log | `...\MySQLBookCommunity\server.log` |
| Accounts | `root` (admin) and `book_app` (SELECT / INSERT / UPDATE / DELETE only) |

```bat
start.bat    :: start it (says "already running" if it is)
stop.bat     :: stop this instance only — 3306 is untouched
```

Passwords are **not** committed: they live in `app/.env` and in
`...\MySQLBookCommunity\LOCAL-SETUP.txt`.

## Database setup

```bash
# 1. create schema (drops and recreates the book_community database)
mysql -u root -p --port 3307 < db/schema.sql

# 2. add indexes
mysql -u root -p --port 3307 < db/indexes.sql

# 3. add the view
mysql -u root -p --port 3307 < db/views.sql
```

This has already been done on the current machine. Re-running `schema.sql`
**drops the database**, so only do it when you mean to start from empty.

Verify:

```sql
USE book_community;
SHOW TABLES;        -- 9 tables + v_book_detail
SHOW INDEX FROM books;
SELECT * FROM v_book_detail LIMIT 5;
```

The application connects as `book_app`, never as `root`. That is deliberate:
the app cannot `DROP` or `ALTER` anything, which is also a point worth making
in the report.

```bash
curl http://localhost:5000/api/health
# {"status":"ok","database":{"connected":true,"objects":10}}
```


## Data

The dataset is **not** committed (see `data/README.md` for the options and
download links). Once the raw files are in `data/raw/`:

```bash
python scripts/import_data.py --scale S     # 5,000 books, demo + development
python scripts/import_data.py --scale L     # full dataset, experiments
```

## Running the application

```bash
# backend (the .venv already exists on this machine — skip the first two lines)
cd app
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                              # then fill in the DB password
python app.py                                     # http://localhost:5000

# frontend (second terminal)
cd web
npm install
npm run dev                                       # http://localhost:5173
```

## Experiments

| ID | What it measures | Script | Report section |
|---|---|---|---|
| E1 | Query time with and without the five indexes | `scripts/bench_index.py` | Evaluation |
| E2 | Lost update when two users rate the same book | `scripts/bench_concurrency.py` | Evaluation |

Both write raw results to `scripts/out/`, which is gitignored; the report's
figures are generated from those files.

## Documentation

| File | Contents |
|---|---|
| `docs/proposal-and-plan.md` | problem, scope, roles, data options |
| `docs/er-diagram.md` | ER diagram (Mermaid) + cardinality notes |
| `docs/api-contract.md` | all 20 endpoints, request/response shapes, error codes |
| `docs/team-roles.md` | who owns which files, contribution statements |

## Data source & citation

Fill this in once the dataset is chosen (see `data/README.md`). Any external
dataset, image service or code snippet must be cited here and in the report's
References.

## Academic integrity

All application code in this repository is written by the group. External
datasets and libraries are cited; no code was copied without attribution.
