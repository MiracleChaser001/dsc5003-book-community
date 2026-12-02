# Work Split

Six roles, one per member. Each role owns its own files, so no two people edit
the same file.

| ID | Responsibility | Covers | Owns these files | Report section |
|---|---|---|---|---|
| R1 | Database design | ER model, the nine-table DDL, constraints and cascade rules, 3NF argument, the detail view, sample queries, index design, adversarial constraint tests | `db/*.sql`, `docs/er-diagram.md`, `scripts/test_constraints.py` | Database Design |
| R2 | Data engineering | Dataset survey and selection (candidates, field check, licence), download, cleaning rules, the import script, the S and L scales, the data dictionary | `scripts/fetch_data.py`, `scripts/import_data.py`, `data/README.md` | Data Source and Cleaning |
| R3 | Backend · catalog | Application skeleton, database connection, session authentication, catalog endpoints, the API contract | `app/app.py`, `app/__init__.py`, `app/db.py`, `app/auth.py`, `app/books.py`, `docs/api-contract.md` | Technical Design |
| R4 | Backend · community and evaluation | Reviews, ratings, reading status and shelf endpoints, transaction boundaries; experiments E1 and E2 | `app/reviews.py`, `app/reading.py`, `scripts/bench_index.py`, `scripts/bench_concurrency.py` | Evaluation (E1 and E2) |
| R5 | Frontend and integration | Six pages, routing, loading and error states, styling, demo account and data; end-to-end walkthrough of the main flow | `web/`, `scripts/run_dev.py`, `run.bat`, `run.sh` | Features and Interface |
| R6 | Report and video (also coordinator) | Report skeleton and the Overview/References chapters first, then integration, layout, figures, video script and edit, README, delivery check | `README.md`, `TESTING.md`, video files | Overview, Challenges, References, Links |

## How the pieces depend on each other

The schema (R1) and the API contract (R3) are the only two artefacts the other
roles wait on. Once both are settled, the remaining four workstreams run in
parallel: R2 imports in the background, R4 writes against the schema, R5 builds
the pages against the contract with mock data, R6 starts the report.

Frontend and backend meet at `docs/api-contract.md`. A change to an endpoint
means editing that file first, then the code on both sides.
