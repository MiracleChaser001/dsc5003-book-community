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
| R1 | Database design | ER model, 9-table DDL, constraints and cascade rules, 3NF argument, view, sample queries, index design, constraint attack tests | `db/*.sql`, `docs/er-diagram.md`, `scripts/test_constraints.py` | Database Design |
| R2 | Data engineering | **Dataset survey and selection** (candidates, field check, licence), download, cleaning rules, import script, S/L scales, data dictionary | `scripts/import_data.py`, `data/README.md` | Data source and cleaning |
| R3 | Backend · catalog | Skeleton, DB connection, auth, catalog endpoints, API contract | `app/app.py`, `app/db.py`, `app/auth.py`, `app/books.py`, `docs/api-contract.md` | Technical Design |
| R4 | Backend · community and evaluation | Reviews, ratings, reading status, shelf endpoints, transaction boundaries; E1 and E2 | `app/reviews.py`, `app/reading.py`, `scripts/bench_index.py`, `scripts/bench_concurrency.py` | Evaluation (E1 and E2) |
| R5 | Frontend and integration | Six pages, routing, states, styling, demo account and data; end-to-end walkthrough of the main flow | `web/` | Features and interface |
| R6 | Report and video (also coordinator) | Report skeleton and Overview/References first, then integration and layout, figures, video script and edit, README, delivery check | `README.md`, `docs/report/`, video files | Overview, Challenges, References, Links |

## Ground rules

- Only R1 edits `db/*.sql` and `scripts/test_constraints.py`.
- Only R2 edits `scripts/import_data.py` and `data/README.md`.
- Only R3 edits `app/app.py`, `app/db.py`, `app/auth.py`, `app/books.py`.
  Only R4 edits `app/reviews.py`, `app/reading.py` and the two benchmark
  scripts. They never touch each other's files.
- `app/db.py` is written by R3 and frozen once R4 starts using it.
- Changing an endpoint means editing `docs/api-contract.md` first, then the code.
- Frontend works from `docs/api-contract.md` with mock data.
- Everyone writes their own report section; R6 integrates, does not rewrite.
- The whole project has only two blocking artefacts: the schema (R1) and the
  API contract (R3). Once both are frozen, the six workstreams run in parallel.
- Buddy pairs, used only if someone drops out: R1↔R2, R3↔R4, R5↔R6.

## Contribution Statement draft

- *R1* — Designed the ER model and relational schema (9 tables), justified the
  3NF decomposition, defined the constraints and the indexing strategy, wrote
  the sample queries and the detail view, and validated the constraints with
  adversarial inserts.
- *R2* — Surveyed candidate public datasets and selected one with its licence
  documented, then built the cleaning and import pipeline with reproducible
  S and L scales.
- *R3* — Implemented the Flask application skeleton, session authentication,
  and the catalog endpoints, and maintained the API contract.
- *R4* — Implemented the review, rating and shelf endpoints with explicit
  transaction boundaries, and ran the index and concurrency experiments.
- *R5* — Developed the Vue 3 single-page frontend, integrated all endpoints,
  and verified the full user flow end to end.
- *R6* — Authored and edited the report, produced the figures, and recorded
  and edited the video demonstration.
