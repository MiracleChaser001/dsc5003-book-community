# Scripts

| Script | Owner | Purpose |
|---|---|---|
| `run_dev.py` | R5 | start the API and the frontend together, wait for both, open the browser. Called by `run.bat` / `run.sh` |
| `fetch_data.py` | R2 | download the three CSVs into `data/raw/` and verify the row counts. `--verify-only`, `--force` |
| `import_data.py` | R2 | read `data/raw/`, clean, bulk insert. `--scale S\|L`, `--dry-run` |
| `verify_db.sql` | R1 / R2 | post-build checklist: tables, row counts, constraints, indexes, view |
| `test_constraints.py` | R1 | seven negative tests, one per constraint that must reject bad data |
| `test_r3_api.py` | R3 | live HTTP regression: starts its own server, 87 checks, JSON report |
| `check_r4_endpoints.py` | R4 | 98 contract checks over endpoints 8–16, Flask test client |
| `bench_index.py` | R4 | E1: the same statements with and without the five indexes |
| `bench_concurrency.py` | R4 | E2: twenty readers rating the same book at once |

Rules

- Fixed random seed wherever randomness is involved, so numbers reproduce.
- Every script prints a summary at the end (rows read, rows inserted, rows
  dropped) — those numbers go straight into the report.
- Bulk insert in batches of 5,000 rows; do not insert row by row.
- Output goes to `scripts/out/` (gitignored).
- Connection settings come from the project-root `.env` (copy `.env.example`),
  the same file `app/db.py` reads. Nothing here defaults to a hard-coded
  password, and nothing needs a `MYSQL_PASSWORD` environment variable.
- Scripts that change the schema or replace table contents (`import_data.py`,
  `bench_index.py`) read the admin account (`DB_ADMIN_USER` /
  `DB_ADMIN_PASSWORD`), falling back to `DB_USER` / `DB_PASSWORD`. The
  application account is CRUD-only on purpose and cannot drop an index.

Order matters for the two validation scripts:

```bash
python scripts/fetch_data.py              # once: download + verify the CSVs

mysql -u root -p < db/00_reset.sql        # optional: start from empty
mysql -u root -p < db/schema.sql
mysql -u root -p < db/indexes.sql
mysql -u root -p < db/views.sql
mysql -u root -p < db/data_insert.sql     # demo rows
python scripts/test_constraints.py        # 7/7 on the demo rows
mysql -u root -p < scripts/verify_db.sql  # row counts and constraints

python scripts/import_data.py --scale S   # replaces the contents of every table
python scripts/check_r4_endpoints.py      # 98/98
python scripts/test_r3_api.py             # 87/87
```
