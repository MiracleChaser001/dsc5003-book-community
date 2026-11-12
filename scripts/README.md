# Scripts

| Script | Owner | Purpose |
|---|---|---|
| `import_data.py` | R2 | read `data/raw/`, clean, bulk insert. `--scale S\|L` |
| `bench_index.py` | R2 | E1: same queries with and without indexes |
| `bench_concurrency.py` | R4 | E2: two users rating the same book |

Rules

- Fixed random seed wherever randomness is involved, so numbers reproduce.
- Every script prints a summary at the end (rows read, rows inserted, rows
  dropped) — those numbers go straight into the report.
- Bulk insert in batches of 5,000 rows; do not insert row by row.
- Output goes to `scripts/out/` (gitignored).
