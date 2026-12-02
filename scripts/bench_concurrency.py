"""E2 - can two people rating the same book at the same time corrupt the
aggregate?

The home page sorts by `books.avg_rating` and shows `books.review_count`,
so those two columns must always agree with the `reviews` table. This
script makes the disagreement happen on purpose, then shows what fixes it.

Three write strategies are compared on the same workload: N readers each
post one review of the same book, all released at the same instant.

    A  read-modify-write    SELECT the counters, compute the new values in
                            Python, UPDATE them back. No lock, no
                            recomputation. This is the classic lost update.

    B  row lock             Same arithmetic, but the SELECT takes the book
                            row with FOR UPDATE, so writers queue up.

    C  recompute            One UPDATE derives both columns from the
                            reviews table in a single statement. This is
                            what app/reviews.py does.

After each round the script compares the stored counters with
`COUNT(*)` and `AVG(rating)` computed straight from `reviews`. Whatever
differs is the corruption the strategy failed to prevent.

Usage
-----
    python scripts/bench_concurrency.py
    python scripts/bench_concurrency.py --users 30 --rounds 5

Output
------
    scripts/out/e2_concurrency_<LABEL>.csv
    scripts/out/fig-e2-lost-update-<LABEL>.png  (when matplotlib is installed)
"""

import argparse
import csv
import random
import sys
import threading
import time
from pathlib import Path

def find_repo_root():
    """Locate the repository root by its db/schema.sql marker.

    Walking up until the marker appears keeps the script working no matter
    where it is invoked from.
    """
    for parent in Path(__file__).resolve().parents:
        if (parent / "db" / "schema.sql").exists():
            return parent
    raise SystemExit("cannot find the repository root (no db/schema.sql above this script)")


ROOT = find_repo_root()
sys.path.insert(0, str(ROOT))  # `from app.db import ...` resolves as a package

from app.db import get_connection  # noqa: E402
OUT_DIR = ROOT / "scripts" / "out"
DEMO_PASSWORD_HASH = "pbkdf2:sha256:benchmark-placeholder"
BOOK_TITLE = "R4-BENCH-E2 — concurrency probe"


def parse_args():
    ap = argparse.ArgumentParser(description="E2 lost-update experiment")
    ap.add_argument("--users", type=int, default=20, help="concurrent readers (default 20)")
    ap.add_argument("--rounds", type=int, default=3, help="repeat the whole thing (default 3)")
    ap.add_argument("--high", type=int, default=5, help="rating given by the first half")
    ap.add_argument("--low", type=int, default=1, help="rating given by the second half")
    ap.add_argument("--label", default="S", help="data scale tag written to the CSV (default S)")
    ap.add_argument("--keep", action="store_true", help="leave the probe rows in the database")
    return ap.parse_args()


# ---------------------------------------------------------------------
# fixture
# ---------------------------------------------------------------------
def create_fixture(conn, user_count):
    """One probe book plus N probe users, all freshly created."""
    with conn.cursor() as cur:
        # `books.publisher_id` is NOT NULL in the current schema, so the
        # probe book borrows an existing publisher; if the column is
        # nullable the fixture inserts NULL instead.
        cur.execute(
            "SELECT IS_NULLABLE FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'books' "
            "AND COLUMN_NAME = 'publisher_id'"
        )
        col = cur.fetchone()
        publisher_id = None
        if col is not None and col["IS_NULLABLE"] == "NO":
            cur.execute("SELECT publisher_id FROM publishers ORDER BY publisher_id LIMIT 1")
            row = cur.fetchone()
            if row is None:
                raise SystemExit("no publisher rows: import data before running E2")
            publisher_id = row["publisher_id"]

        cur.execute(
            "INSERT INTO books (title, publisher_id, publish_year) VALUES (%s, %s, %s)",
            (BOOK_TITLE, publisher_id, 2026),
        )
        book_id = cur.lastrowid

        user_ids = []
        stamp = int(time.time() * 1000)
        for i in range(user_count):
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (f"r4bench{stamp}_{i}", f"r4bench{stamp}_{i}@bench.local", DEMO_PASSWORD_HASH),
            )
            user_ids.append(cur.lastrowid)
    conn.commit()
    return book_id, user_ids


def drop_fixture(conn, book_id, user_ids):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM reviews WHERE book_id = %s", (book_id,))
        cur.execute("DELETE FROM reading_records WHERE book_id = %s", (book_id,))
        cur.execute("DELETE FROM books WHERE book_id = %s", (book_id,))
        cur.executemany("DELETE FROM users WHERE user_id = %s", [(u,) for u in user_ids])
    conn.commit()


def reset_counters(conn, book_id):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM reviews WHERE book_id = %s", (book_id,))
        cur.execute(
            "UPDATE books SET avg_rating = 0.00, review_count = 0 WHERE book_id = %s",
            (book_id,),
        )
    conn.commit()


# ---------------------------------------------------------------------
# the three write strategies
# ---------------------------------------------------------------------
def write_lost_update(conn, book_id, user_id, rating):
    """A: read, compute in the client, write back. No lock, no recompute.

    The UPDATE comes before the INSERT on purpose. Inserting a child row
    makes InnoDB take a shared lock on the parent, so inserting first and
    updating second deadlocks instead of losing an update - and a deadlock
    is a different failure to demonstrate than a lost update.
    """
    cur = conn.cursor()
    try:
        cur.execute("SELECT avg_rating, review_count FROM books WHERE book_id = %s", (book_id,))
        row = cur.fetchone()
        count = row["review_count"]
        avg = float(row["avg_rating"])
        new_count = count + 1
        new_avg = round((avg * count + rating) / new_count, 2)

        cur.execute(
            "UPDATE books SET avg_rating = %s, review_count = %s WHERE book_id = %s",
            (new_avg, new_count, book_id),
        )
        cur.execute(
            "INSERT INTO reviews (book_id, user_id, rating) VALUES (%s, %s, %s)",
            (book_id, user_id, rating),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def write_with_lock(conn, book_id, user_id, rating):
    """B: same arithmetic, but the book row is locked for the whole write."""
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT avg_rating, review_count FROM books WHERE book_id = %s FOR UPDATE",
            (book_id,),
        )
        row = cur.fetchone()
        count = row["review_count"]
        avg = float(row["avg_rating"])
        new_count = count + 1
        new_avg = round((avg * count + rating) / new_count, 2)

        cur.execute(
            "INSERT INTO reviews (book_id, user_id, rating) VALUES (%s, %s, %s)",
            (book_id, user_id, rating),
        )
        cur.execute(
            "UPDATE books SET avg_rating = %s, review_count = %s WHERE book_id = %s",
            (new_avg, new_count, book_id),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def write_recompute(conn, book_id, user_id, rating):
    """C: derive both columns from the source table in one statement.

    It still takes the book row first. The aggregate itself cannot go
    wrong - a single UPDATE derives both columns from `reviews` - but the
    foreign key check on the INSERT needs the parent row anyway, so taking
    it exclusively up front is what keeps concurrent writers from
    deadlocking on the lock upgrade.
    """
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT book_id FROM books WHERE book_id = %s FOR UPDATE", (book_id,)
        )
        cur.execute(
            "INSERT INTO reviews (book_id, user_id, rating) VALUES (%s, %s, %s)",
            (book_id, user_id, rating),
        )
        cur.execute(
            """
            UPDATE books b
            SET b.avg_rating = COALESCE(
                    (SELECT ROUND(AVG(r.rating), 2)
                       FROM reviews r WHERE r.book_id = b.book_id), 0.00),
                b.review_count = (SELECT COUNT(*)
                                    FROM reviews r WHERE r.book_id = b.book_id)
            WHERE b.book_id = %s
            """,
            (book_id,),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


STRATEGIES = {
    "A_read_modify_write": write_lost_update,
    "B_row_lock": write_with_lock,
    "C_recompute": write_recompute,
}


# ---------------------------------------------------------------------
# one round
# ---------------------------------------------------------------------
def run_round(book_id, user_ids, ratings, strategy):
    """Release every writer at the same instant and wait for all of them."""
    barrier = threading.Barrier(len(user_ids))
    errors = []

    def worker(user_id, rating):
        conn = get_connection()
        try:
            barrier.wait(timeout=30)
            strategy(conn, book_id, user_id, rating)
        except Exception as exc:  # noqa: BLE001 - reported in the summary
            errors.append(f"{type(exc).__name__}: {exc}")
        finally:
            conn.close()

    threads = [
        threading.Thread(target=worker, args=(uid, rating), daemon=True)
        for uid, rating in zip(user_ids, ratings)
    ]
    started = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    return elapsed_ms, errors


def read_state(conn, book_id):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS n, ROUND(AVG(rating), 2) AS a FROM reviews WHERE book_id = %s",
            (book_id,),
        )
        truth = cur.fetchone()
        cur.execute(
            "SELECT avg_rating, review_count FROM books WHERE book_id = %s", (book_id,)
        )
        stored = cur.fetchone()
    return {
        "expected_count": truth["n"],
        "expected_avg": float(truth["a"]) if truth["a"] is not None else 0.0,
        "stored_count": stored["review_count"],
        "stored_avg": float(stored["avg_rating"]),
    }


def plot_review_counts(rows, label):
    """Plot stored and committed counts from the first measured round."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return

    first_round = [row for row in rows if row["round"] == 1]
    positions = range(len(first_round))
    fig, ax = plt.subplots(figsize=(6.8, 3.6), dpi=150)
    ax.bar([i - 0.18 for i in positions], [row["stored_count"] for row in first_round],
           width=0.36, label="Stored count")
    ax.bar([i + 0.18 for i in positions], [row["expected_count"] for row in first_round],
           width=0.36, label="Committed reviews")
    ax.set_xticks(list(positions), [row["variant"].split("_", 1)[0] for row in first_round])
    ax.set_xlabel("Write strategy")
    ax.set_ylabel("Reviews")
    ax.set_title(f"Concurrent review counts, round 1 (scale {label})")
    ax.legend()
    fig.tight_layout()
    path = OUT_DIR / f"fig-e2-lost-update-{label}.png"
    fig.savefig(path)
    plt.close(fig)
    print(f"figure -> {path}")


def main():
    args = parse_args()
    if args.users < 2:
        sys.exit("--users must be at least 2")
    if args.high == args.low:
        sys.exit("--high and --low must differ, otherwise a wrong average hides itself")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    setup = get_connection()
    book_id, user_ids = create_fixture(setup, args.users)
    print(f"probe book {book_id}, {len(user_ids)} probe users")

    half = len(user_ids) // 2
    ratings = [args.high] * half + [args.low] * (len(user_ids) - half)
    random.Random(42).shuffle(ratings)

    rows = []
    try:
        for round_no in range(1, args.rounds + 1):
            for name, strategy in STRATEGIES.items():
                reset_counters(setup, book_id)
                elapsed_ms, errors = run_round(book_id, user_ids, ratings, strategy)
                state = read_state(setup, book_id)

                row = {
                    "round": round_no,
                    "variant": name,
                    "writers": len(user_ids),
                    "expected_count": state["expected_count"],
                    "stored_count": state["stored_count"],
                    "count_delta": state["expected_count"] - state["stored_count"],
                    "expected_avg": state["expected_avg"],
                    "stored_avg": state["stored_avg"],
                    "avg_delta": round(abs(state["expected_avg"] - state["stored_avg"]), 2),
                    "elapsed_ms": round(elapsed_ms, 1),
                    "errors": len(errors),
                }
                rows.append(row)

                verdict = "OK" if row["count_delta"] == 0 and row["avg_delta"] == 0 else "WRONG"
                print(
                    f"  round {round_no}  {name:22s} "
                    f"count {state['stored_count']:>3}/{state['expected_count']:<3} "
                    f"avg {state['stored_avg']:.2f}/{state['expected_avg']:.2f}  "
                    f"{verdict}"
                    + (f"  ({len(errors)} errors)" if errors else "")
                )
    finally:
        if args.keep:
            print(f"\nprobe rows kept: book {book_id}")
        else:
            drop_fixture(setup, book_id, user_ids)
            print("\nprobe rows removed")
        setup.close()

    path = OUT_DIR / f"e2_concurrency_{args.label}.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print("\n=== E2 summary ===")
    print(f"{'strategy':22s} {'avg count error':>16s} {'avg rating error':>17s} {'fails':>7s}")
    for name in STRATEGIES:
        subset = [r for r in rows if r["variant"] == name]
        bad = sum(1 for r in subset if r["count_delta"] != 0 or r["avg_delta"] != 0)
        mean_count = sum(abs(r["count_delta"]) for r in subset) / len(subset)
        mean_avg = sum(r["avg_delta"] for r in subset) / len(subset)
        print(f"{name:22s} {mean_count:16.2f} {mean_avg:17.3f} {bad:>3}/{len(subset)}")

    print(f"\nraw -> {path}")
    plot_review_counts(rows, args.label)


if __name__ == "__main__":
    main()
