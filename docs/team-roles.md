# Team Roles

Fill in the role column in the first meeting, then delete this note.
Role IDs match `docs/proposal-and-plan.md` §5.

## Who does what

| Member | Student ID | Role | Notes |
|---|---|---|---|
| WEI Kaiwen | 60963625 | | |
| CHEN Yunfan | 60283539 | | |
| HUANG Boyang | 60649879 | | |
| WANG Ruizhe | 60413467 | | |
| KE Qirui | 60819117 | | |
| YANG Huizhu | 61046612 | | |

## Roles

| ID | Role | Scope | Owns these files | Report section |
|---|---|---|---|---|
| R1 | Database design | ER model, 9-table DDL, constraints and cascade rules, 3NF argument, view, sample queries, index design | `db/schema.sql`, `db/views.sql`, `db/queries.sql`, `db/indexes.sql`, `db/indexes_drop.sql`, `docs/er-diagram.md` | Database Design |
| R2 | Data & experiments | **Dataset survey and selection** (candidates, field check, licence), download, cleaning, import script, S/L scales, data dictionary, E1 | `scripts/import_data.py`, `scripts/bench_index.py`, `data/README.md` | Evaluation (E1), data source |
| R3 | Backend · catalog | Skeleton, DB connection, auth, catalog endpoints, API contract | `app/app.py`, `app/db.py`, `app/auth.py`, `app/books.py`, `docs/api-contract.md` | Technical Design |
| R4 | Backend · community | Reviews, ratings, reading status, shelf endpoints, transaction boundaries, E2 | `app/reviews.py`, `app/reading.py`, `scripts/bench_concurrency.py`, `scripts/test_constraints.py` | Evaluation (E2), transactions |
| R5 | Frontend | Six pages, routing, states, styling, demo account and data | `web/` | Features and interface |
| R6 | Report & video (also coordinator) | Report integration and layout, figures, video script and edit, README, delivery check | `README.md`, `docs/report/`, video files | Overview, Challenges, References, Links |

## Ground rules

- Only R1 edits `db/*.sql`.
- Only R3 edits `app/app.py`, `app/db.py`, `app/auth.py`, `app/books.py`.
  Only R4 edits `app/reviews.py`, `app/reading.py`. They never touch each other's files.
- `app/db.py` is written by R3 and frozen once R4 starts using it.
- Only R2 edits `scripts/import_data.py` and `scripts/bench_index.py`.
  Only R4 edits `scripts/bench_concurrency.py` and `scripts/test_constraints.py`.
- Changing an endpoint means editing `docs/api-contract.md` first, then the code.
- Frontend works from `docs/api-contract.md` with mock data.
- Everyone writes their own report section; R6 integrates, does not rewrite.
- The whole project has only two blocking artefacts: the schema (R1) and the
  API contract (R3). Once both are frozen, the six workstreams run in parallel.

## Contribution Statement draft

- *R1* — Designed the ER model and relational schema (9 tables), justified the
  3NF decomposition, defined the constraints and the indexing strategy, and
  wrote the sample queries and the detail view.
- *R2* — Surveyed candidate public datasets, selected one and documented its
  licence, built the cleaning and import pipeline with reproducible S/L scales,
  and collected the index before/after measurements.
- *R3* — Implemented the Flask application skeleton, session authentication,
  and the catalog endpoints, and maintained the API contract.
- *R4* — Implemented the review, rating and shelf endpoints with explicit
  transaction boundaries, and the concurrency experiment.
- *R5* — Developed the Vue 3 single-page frontend and integrated all
  endpoints for the demo workflow.
- *R6* — Authored and edited the report, produced the figures, and recorded
  and edited the video demonstration.
