# Team Roles

Fill the right column in the first meeting, then delete this note.
Role IDs match `docs/proposal-and-plan.md` §2.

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

| ID | Role | Owns these files | Hours |
|---|---|---|---|
| R1 | Database design | `db/schema.sql`, ER diagram, report §Database Design | 24 |
| R2 | Data & queries | `scripts/`, `db/queries.sql`, `db/views.sql`, `db/indexes.sql`, E1 | 26 |
| R3 | Backend · catalog | `app/` skeleton, `app/db.py`, `app/books.py`, `docs/api-contract.md` | 26 |
| R4 | Backend · community | `app/reviews.py`, `app/reading.py`, E2 | 26 |
| R5 | Frontend | `web/` | 26 |
| R6 | Report & video | report PDF, video, `README.md` polish | 24 |

Total 152 hours → about 1.8 h/day per person over two weeks.

## Ground rules

- Only R1 edits `db/schema.sql`.
- R3 and R4 never edit the same file. Shared DB helper: `app/db.py` (R3 owns,
  frozen after D3).
- R2 owns `db/views.sql`, `db/indexes.sql`, `db/queries.sql`.
- Frontend works from `docs/api-contract.md` with mock data from D2.
- Everyone writes their own report section; R6 integrates, does not rewrite.

## Contribution Statement draft

Each person's sentence for the report, in the order of the table above:

- *R1* — Designed the ER model and relational schema (9 tables), justified the
  3NF decomposition, and specified the indexing strategy.
- *R2* — Built the data import pipeline and cleaning rules, wrote the sample
  SQL and views, and collected the index before/after measurements.
- *R3* — Implemented the Flask application skeleton, session authentication,
  and the catalog endpoints.
- *R4* — Implemented the review, rating and shelf endpoints with explicit
  transaction boundaries, and the concurrency experiment.
- *R5* — Developed the Vue 3 single-page frontend and integrated all
  endpoints for the demo workflow.
- *R6* — Authored and edited the report, produced the figures, and recorded
  and edited the video demonstration.
