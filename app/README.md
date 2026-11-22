# Backend (Flask)

Owner: **R3** (`__init__.py`, `app.py`, `db.py`, `auth.py`, `books.py`) and
**R4** (`reviews.py`, `reading.py`). Nobody else commits here.

```
app/
├── __init__.py   create_app(), APIError, get_json_object, endpoint 1 (health)
├── app.py        entry point: `python -m app.app`
├── db.py         PyMySQL connection factory (reads the project-root .env)
├── auth.py       endpoints 2–5, 20 (register / login / session / me / logout)
├── books.py      endpoints 6, 7, 17, 18, 19 (catalog + dictionaries)
├── reviews.py    endpoints 8–12 (review list and the three writes)
└── reading.py    endpoints 13–16 (reading status and the personal shelf)
```

Conventions

- No ORM. Write SQL by hand — the report shows these statements with `EXPLAIN`.
- Every module exports `bp`; `create_app()` mounts whatever it finds under
  `/api`, so a module that does not exist yet is skipped instead of breaking
  startup.
- Business code owns its own connection and transaction:
  `conn = get_connection()` … `conn.commit()` / `conn.rollback()` /
  `conn.close()` in a `finally`.
- Never return a raw exception to the client; raise `APIError` with a code from
  `docs/api-contract.md`.
- Configuration comes from the project-root `.env`; `db.py` is the only module
  that reads `DB_*`.

```bash
# from the repository root
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                             # then fill in the values
python -m app.app                                # http://127.0.0.1:5000/api/health
```
