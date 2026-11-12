# Backend (Flask)

Owner: **R3** (`app.py`, `db.py`, `books.py`) and **R4** (`reviews.py`,
`reading.py`). Nobody else commits here.

Planned layout:

```
app/
├── app.py            create_app(), blueprint registration, session config
├── db.py             PyMySQL connection helper + transaction context manager
├── books.py          endpoints 6, 7, 8, 17, 18, 19
├── reviews.py        endpoints 9, 10, 11, 12
├── reading.py        endpoints 13, 14, 15, 16
└── requirements.txt  Flask, PyMySQL, werkzeug
```

Conventions

- No ORM. Write SQL by hand — the report shows these statements with `EXPLAIN`.
- Every write endpoint opens a transaction explicitly:
  `with get_conn() as conn: with conn.cursor() as cur: ...`
- Never return a raw exception to the client; map it to `docs/api-contract.md`
  error codes.
- `db.py` is frozen once R4 starts importing it. If it must change, tell R4 first.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python app.py
```
