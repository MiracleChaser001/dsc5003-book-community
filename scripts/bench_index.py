"""E1 - does the index actually pay off?

For each benchmarked query, measure the same statement on the same data in
two states:

    no_index   ->  the indexes E1 cares about have been dropped
    indexed    ->  db/indexes.sql state, i.e. what the application runs on

Each side gets a warm-up phase and then N timed runs; the reported number
is the mean of the timed runs, plus the EXPLAIN `type` / `rows` that
explains WHY the numbers moved. The schema is restored with its indexes
before the script exits, even if it fails half way.

One honest limitation
---------------------
`reviews.book_id` carries a foreign key and InnoDB refuses to leave a
foreign key without a supporting index (error 1553). So "reviews with no
index on book_id" is not a state this schema can be put into. For that one
query the baseline is the floor InnoDB forces: a single-column index on
`book_id`, which still has to sort by `created_at`. The comparison then
answers the question the second index column actually makes: does carrying
`created_at` in the index remove the sort?

Usage
-----
    python scripts/bench_index.py                    # S-scale data
    python scripts/bench_index.py --runs 30 --label L
    python scripts/bench_index.py --queries q1,q4    # subset

Needs an account allowed to run DDL, because dropping and recreating
indexes is not something the application account may do. Put the admin
credentials in app/.env as DB_ADMIN_USER / DB_ADMIN_PASSWORD; without them
the script falls back to DB_USER / DB_PASSWORD and fails on the first DROP.

Output
------
    scripts/out/e1_index_<LABEL>.csv      one row per timed run
    scripts/out/e1_summary_<LABEL>.csv    one row per (query, variant)
    scripts/out/fig-e1-index-<LABEL>.png  only when matplotlib is installed

The label is part of the file name because E1 is meant to be run at both
scales; without it the S run silently overwrites the L run.
"""

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

import os

import pymysql
from pymysql.cursors import DictCursor


def find_repo_root():
    """Locate the repository root by its db/schema.sql marker.

    These scripts also run from R4_Task/scripts before the files are
    copied into their final place, so walking up until the marker appears
    is more reliable than assuming a fixed depth.
    """
    for parent in Path(__file__).resolve().parents:
        if (parent / "db" / "schema.sql").exists():
            return parent
    raise SystemExit("cannot find the repository root (no db/schema.sql above this script)")


ROOT = find_repo_root()
sys.path.insert(0, str(ROOT))  # `from app.db import ...` resolves as a package


def load_env():
    """Read the project .env the same way app/db.py does."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    for candidate in (ROOT / ".env", ROOT / "app" / ".env"):
        if candidate.exists():
            load_dotenv(candidate, override=False)
            break


def admin_connection():
    """DDL needs an account allowed to drop indexes; the app account is not.

    DB_ADMIN_USER / DB_ADMIN_PASSWORD from .env, falling back to DB_USER /
    DB_PASSWORD for a single-account local setup. Kept local instead of
    widening app/db.py, which belongs to R3 and must stay read-only for DDL.
    """
    load_env()
    user = os.getenv("DB_ADMIN_USER") or os.getenv("DB_USER")
    password = os.getenv("DB_ADMIN_PASSWORD")
    if password is None:
        password = os.getenv("DB_PASSWORD")
    if not user or password is None:
        sys.exit("set DB_USER / DB_PASSWORD (or DB_ADMIN_*) in .env before running E1")
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=user,
        password=password,
        database=os.getenv("DB_NAME", "book_community"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=5,
        init_command="SET time_zone = '+00:00'",
    )

OUT_DIR = ROOT / "scripts" / "out"
PAGE_SIZE = 20

# Create statements, kept in sync with db/indexes.sql (owned by R1).
# The script checks at start-up that all three already exist, so a rename
# in indexes.sql fails loudly here instead of silently measuring nothing.
INDEX_DDL = {
    "idx_books_year_rating": "CREATE INDEX idx_books_year_rating ON books (publish_year, avg_rating)",
    "idx_reviews_book": "CREATE INDEX idx_reviews_book ON reviews (book_id, created_at)",
    "idx_rr_user_status": "CREATE INDEX idx_rr_user_status ON reading_records (user_id, status)",
}

INDEX_DROP = {
    "idx_books_year_rating": "DROP INDEX idx_books_year_rating ON books",
    "idx_reviews_book": "DROP INDEX idx_reviews_book ON reviews",
    "idx_rr_user_status": "DROP INDEX idx_rr_user_status ON reading_records",
}

# Indexes InnoDB will not let go of, and the stand-in it accepts.
FLOOR_INDEX = {
    "idx_reviews_book": (
        "CREATE INDEX tmp_e1_reviews_book ON reviews (book_id)",
        "DROP INDEX tmp_e1_reviews_book ON reviews",
    )
}

# The three statements E1 measures. They mirror Q1 / Q4 / Q5 in
# db/queries.sql, so the report can point at one place for the SQL text.
QUERIES = {
    "q1": {
        "label": "home list: year filter + rating order",
        "sql": """
            SELECT book_id, title, publish_year, avg_rating, review_count
            FROM books
            WHERE publish_year = %s
            ORDER BY avg_rating DESC, book_id DESC
            LIMIT %s OFFSET 0
        """,
        "index": "idx_books_year_rating",
    },
    "q4": {
        "label": "detail page: review list of one book",
        "sql": """
            SELECT r.review_id, r.rating, r.content, r.created_at, u.username
            FROM reviews r
            JOIN users u ON u.user_id = r.user_id
            WHERE r.book_id = %s
            ORDER BY r.created_at DESC
            LIMIT %s OFFSET 0
        """,
        "index": "idx_reviews_book",
    },
    "q5": {
        "label": "my shelf: one user filtered by status",
        "sql": """
            SELECT b.book_id, b.title, b.avg_rating, rr.status, rr.updated_at
            FROM reading_records rr
            JOIN books b ON b.book_id = rr.book_id
            WHERE rr.user_id = %s AND rr.status = %s
            ORDER BY rr.updated_at DESC
            LIMIT %s OFFSET 0
        """,
        "index": "idx_rr_user_status",
    },
}


def parse_args():
    ap = argparse.ArgumentParser(description="E1 index benefit benchmark")
    ap.add_argument("--runs", type=int, default=20, help="timed runs per variant (default 20)")
    ap.add_argument("--warmup", type=int, default=3, help="discarded warm-up runs (default 3)")
    ap.add_argument("--label", default="S", help="data scale tag written to the CSV (default S)")
    ap.add_argument("--queries", default="q1,q4,q5", help="subset of q1,q4,q5")
    ap.add_argument(
        "--no-ddl",
        action="store_true",
        help="measure the current index state only, never touch the schema",
    )
    return ap.parse_args()


# ---------------------------------------------------------------------
# schema handling
# ---------------------------------------------------------------------
def exec_ddl(conn, statement):
    with conn.cursor() as cur:
        cur.execute(statement)
    conn.commit()


def existing_indexes(conn):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT INDEX_NAME FROM information_schema.STATISTICS "
            "WHERE TABLE_SCHEMA = DATABASE()"
        )
        return {row["INDEX_NAME"] for row in cur.fetchall()}


def refresh_stats(conn, tables=("books", "reviews", "reading_records")):
    """Re-sample the optimizer statistics before measuring.

    Right after a bulk import InnoDB still believes these tables hold one
    row, which produces absurd plans (a full scan "estimated" at one row)
    and meaningless EXPLAIN output. Analysing first is what makes the two
    variants comparable in the first place.
    """
    for table in tables:
        exec_ddl(conn, f"ANALYZE TABLE {table}")


def go_to_floor(conn, index_names):
    """Drop the indexes E1 measures. Returns the undo actions."""
    undo = []
    for name in index_names:
        if name in FLOOR_INDEX:
            create_stand_in, drop_stand_in = FLOOR_INDEX[name]
            exec_ddl(conn, create_stand_in)
            undo.append(("drop", drop_stand_in))
            print(f"  stand-in created for the foreign key: {name}")
        try:
            exec_ddl(conn, INDEX_DROP[name])
            undo.append(("create", INDEX_DDL[name]))
            print(f"  dropped {name}")
        except pymysql.err.OperationalError as exc:
            sys.exit(f"cannot drop {name}: {exc}")
    return undo


def restore_indexes(conn, undo):
    for action, statement in reversed(undo):
        try:
            exec_ddl(conn, statement)
        except pymysql.err.OperationalError as exc:
            print(f"  restore step failed: {statement} -> {exc}")


# ---------------------------------------------------------------------
# measurement
# ---------------------------------------------------------------------
def pick_parameters(conn):
    """Choose parameters that actually have rows, so the scan is real.

    Hard-coding a year or a book id would silently measure an empty result
    set on somebody else's dataset.
    """
    params = {}
    with conn.cursor() as cur:
        cur.execute(
            "SELECT publish_year FROM books WHERE publish_year IS NOT NULL "
            "GROUP BY publish_year ORDER BY COUNT(*) DESC LIMIT 1"
        )
        row = cur.fetchone()
        if row is None:
            sys.exit("books table has no publish_year values - import data first")
        params["q1"] = (row["publish_year"], PAGE_SIZE)

        cur.execute(
            "SELECT book_id FROM reviews GROUP BY book_id ORDER BY COUNT(*) DESC LIMIT 1"
        )
        row = cur.fetchone()
        if row is None:
            sys.exit("reviews table is empty - import data before running E1")
        params["q4"] = (row["book_id"], PAGE_SIZE)

        cur.execute(
            "SELECT user_id, status FROM reading_records "
            "GROUP BY user_id, status ORDER BY COUNT(*) DESC LIMIT 1"
        )
        row = cur.fetchone()
        if row is None:
            sys.exit("reading_records table is empty - import data before running E1")
        params["q5"] = (row["user_id"], row["status"], PAGE_SIZE)

    return params


def explain(conn, sql, params, index_name=None):
    """Summarise the plan: the widest scan, which index it could use, and
    whether the index under test was actually chosen.

    `index_used` matters more than the timing: if the optimizer keeps the
    primary key in both variants, any millisecond difference is noise, not
    an index effect.
    """
    with conn.cursor() as cur:
        cur.execute("EXPLAIN " + sql, params)
        rows = cur.fetchall()
    worst = max(rows, key=lambda r: r.get("rows") or 0)
    keys = sorted({r.get("key") for r in rows if r.get("key")})
    extra = sorted({e for r in rows for e in (r.get("Extra") or "").split("; ") if e})
    return {
        "explain_type": worst.get("type"),
        "explain_rows": worst.get("rows"),
        "explain_key": ",".join(keys) if keys else "NULL",
        "explain_extra": " | ".join(extra),
        "index_used": bool(index_name) and index_name in keys,
    }


def measure(conn, sql, params, runs, warmup):
    """Return the timed samples in milliseconds."""
    samples = []
    with conn.cursor() as cur:
        for _ in range(warmup):
            cur.execute(sql, params)
            cur.fetchall()
        for _ in range(runs):
            started = time.perf_counter()
            cur.execute(sql, params)
            cur.fetchall()
            samples.append((time.perf_counter() - started) * 1000.0)
    return samples


def maybe_plot(summary, path, label):
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("  (matplotlib not installed - CSV written, figure skipped)")
        return

    queries = sorted({r["query"] for r in summary})
    if len({r["variant"] for r in summary}) < 2:
        return

    def mean_for(query, variant):
        return next(
            r["mean_ms"] for r in summary if r["query"] == query and r["variant"] == variant
        )

    without = [mean_for(q, "no_index") for q in queries]
    with_idx = [mean_for(q, "indexed") for q in queries]

    x = range(len(queries))
    width = 0.36
    fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=150)
    ax.bar([i - width / 2 for i in x], without, width, label="without the index")
    ax.bar([i + width / 2 for i in x], with_idx, width, label="with the index")
    ax.set_xticks(list(x))
    ax.set_xticklabels([q.upper() for q in queries])
    ax.set_ylabel("mean latency (ms)")
    ax.set_title(f"E1 - index benefit per query (scale {label})")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path)
    print(f"  figure -> {path}")


# ---------------------------------------------------------------------
def main():
    args = parse_args()
    wanted = [q.strip().lower() for q in args.queries.split(",") if q.strip()]
    unknown = [q for q in wanted if q not in QUERIES]
    if unknown:
        sys.exit(f"unknown query id(s): {', '.join(unknown)}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    conn = admin_connection()
    refresh_stats(conn)
    params = pick_parameters(conn)

    present = existing_indexes(conn)
    missing = [n for n in INDEX_DDL if n not in present]
    if missing:
        sys.exit(f"missing index(es): {', '.join(missing)} - run db/indexes.sql first")

    raw_rows = []
    summary_rows = []

    def run_variant(variant):
        for qid in wanted:
            spec = QUERIES[qid]
            bound = params[qid]
            plan = explain(conn, spec["sql"], bound, spec["index"])
            samples = measure(conn, spec["sql"], bound, args.runs, args.warmup)

            for i, ms in enumerate(samples, 1):
                raw_rows.append(
                    {
                        "scale": args.label,
                        "query": qid,
                        "variant": variant,
                        **plan,
                        "run": i,
                        "elapsed_ms": round(ms, 3),
                    }
                )

            summary_rows.append(
                {
                    "scale": args.label,
                    "query": qid,
                    "variant": variant,
                    **plan,
                    "runs": args.runs,
                    "mean_ms": round(statistics.mean(samples), 3),
                    "median_ms": round(statistics.median(samples), 3),
                    "stdev_ms": round(statistics.stdev(samples), 3) if len(samples) > 1 else 0.0,
                    "min_ms": round(min(samples), 3),
                    "max_ms": round(max(samples), 3),
                }
            )
            print(
                f"  {qid.upper()} mean {summary_rows[-1]['mean_ms']:8.2f} ms  "
                f"sd {summary_rows[-1]['stdev_ms']:6.2f}  "
                f"type={plan['explain_type'] or '-':<8} rows={plan['explain_rows'] or '-':<8} "
                f"key={plan['explain_key']:<24} {plan['explain_extra']}"
            )

    undo = []
    try:
        if not args.no_ddl:
            print("\n--- dropping the measured indexes ---")
            undo = go_to_floor(conn, [QUERIES[q]["index"] for q in wanted])
            print("\n[variant no_index]")
            run_variant("no_index")

            print("\n--- restoring ---")
            restore_indexes(conn, undo)
            undo = []

        print("\n[variant indexed]")
        run_variant("indexed")
    finally:
        if undo:
            print("\n--- restoring after the run (cleanup) ---")
            restore_indexes(conn, undo)
        conn.close()

    raw_path = OUT_DIR / f"e1_index_{args.label}.csv"
    with raw_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(raw_rows[0].keys()))
        writer.writeheader()
        writer.writerows(raw_rows)

    summary_path = OUT_DIR / f"e1_summary_{args.label}.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    if len({r["variant"] for r in summary_rows}) == 2:
        print("\n=== E1 summary ===")
        print(
            f"{'query':6s} {'no index (ms)':>14s} {'indexed (ms)':>13s} "
            f"{'speed-up':>10s}  verdict"
        )
        for qid in wanted:
            without = next(
                r for r in summary_rows if r["query"] == qid and r["variant"] == "no_index"
            )
            with_idx = next(
                r for r in summary_rows if r["query"] == qid and r["variant"] == "indexed"
            )
            gain = without["mean_ms"] / with_idx["mean_ms"] if with_idx["mean_ms"] else float("inf")
            # A difference smaller than twice the larger standard deviation is
            # inside the noise band of repeating the exact same measurement,
            # so it is reported as "no change" rather than as a speed-up or a
            # regression.
            noise = 2 * max(without["stdev_ms"], with_idx["stdev_ms"])
            diff = without["mean_ms"] - with_idx["mean_ms"]
            if not with_idx["index_used"]:
                verdict = "index not used by the optimizer"
            elif abs(diff) <= noise:
                verdict = f"no significant change (+-{noise:.2f} ms)"
            elif diff > 0:
                verdict = f"{gain:.1f}x faster"
            else:
                verdict = f"{gain:.2f}x slower (regression)"
            print(
                f"{qid.upper():6s} {without['mean_ms']:14.2f} {with_idx['mean_ms']:13.2f} "
                f"{gain:9.2f}x  {verdict}"
            )
        maybe_plot(summary_rows, OUT_DIR / f"fig-e1-index-{args.label}.png", args.label)

    print(f"\nraw     -> {raw_path}")
    print(f"summary -> {summary_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
