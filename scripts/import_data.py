#!/usr/bin/env python3
"""
Book Community Management System — data import (R2).

Reads the Book-Crossing CSV dump and loads it into the 9-table schema
created by db/schema.sql.

    python scripts/import_data.py --scale S          # 5,000 books  (dev / demo)
    python scripts/import_data.py --scale L          # everything   (E1 experiment)
    python scripts/import_data.py --scale S --dry-run  # parse only, no database

Source : Book-Crossing (C.-N. Ziegler, 2004), research use only.
         See data/README.md for the licence and the download mirror.

Rules implemented (proposal §4.2):
  1. source / licence recorded in data/README.md
  2. ISBN de-duplicated, one row per ISBN
  3. bad publication years -> NULL, counted
  4. rating 1-10 -> 1-5 stars; rating 0 -> reading_records only
  5. unlinkable rows skipped, counted
  6. cover from covers.openlibrary.org, falls back to the source URL
  7. one command rebuilds the database, S and L, repeatable
"""

from __future__ import annotations

import argparse
import csv
import html
import os
import random
import sys
import unicodedata
from collections import defaultdict
from datetime import datetime

csv.field_size_limit(10 ** 9)

SEED = 5003                 # fixed seed: S scale must be byte-identical every run
SCALES = {"S": (5000, 1000, 50000), "L": (None, None, None)}
UNKNOWN_PUBLISHER = "Unknown"
MIN_YEAR, MAX_YEAR = 1450, 2100
CHUNK = 5000

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Credentials come from the same .env the application uses (proposal 6.5: one
# place holds the connection settings), so importing needs no second
# undocumented variable. The repository-root .env is what app/db.py reads;
# app/.env is still accepted for an older local layout. CLI flags win.
try:
    from dotenv import load_dotenv

    for _candidate in (os.path.join(ROOT, ".env"), os.path.join(ROOT, "app", ".env")):
        if os.path.exists(_candidate):
            load_dotenv(_candidate)
            break
except ImportError:  # dotenv is optional for a dry run
    pass

# Column widths taken from db/schema.sql (R1). MySQL runs in strict mode, so a
# longer value aborts the whole chunk instead of being cut silently; cutting it
# here keeps the run reproducible and makes the loss countable.
MAX_TITLE = 255

# Where the three CSVs may live, most specific first.
DATA_DIR_CANDIDATES = (
    os.path.join(ROOT, "data", "raw"),          # repository convention
    os.path.join(ROOT, "data-raw"),             # R2's local layout
    os.path.join(os.path.dirname(ROOT), "data-raw"),
)

# 20 subject words used to tag books by title keyword (proposal §4.3)
TAG_RULES = {
    "Fiction": ("novel", "fiction", "story", "tales"),
    "Fantasy": ("fantasy", "dragon", "magic", "wizard"),
    "Science Fiction": ("science fiction", "sci-fi", "space", "robot"),
    "Mystery": ("mystery", "detective", "murder", "crime"),
    "Romance": ("romance", "love story", "passion"),
    "Horror": ("horror", "ghost", "vampire", "haunted"),
    "History": ("history", "historical", "war", "empire"),
    "Biography": ("biography", "autobiography", "memoir", "life of"),
    "Poetry": ("poems", "poetry", "verse"),
    "Drama": ("play", "drama", "theatre", "shakespeare"),
    "Children": ("children", "kids", "juvenile", "fairy"),
    "Young Adult": ("young adult", "teen"),
    "Comics": ("comic", "graphic novel", "manga"),
    "Computer Science": ("computer", "programming", "software", "python", "java", "database", "algorithm"),
    "Mathematics": ("mathematics", "algebra", "calculus", "geometry", "statistics"),
    "Business": ("business", "management", "marketing", "finance", "economics"),
    "Self Help": ("self-help", "self help", "how to", "guide to"),
    "Religion": ("bible", "religion", "god", "church", "spiritual"),
    "Cooking": ("cook", "recipe", "cuisine", "kitchen"),
    "Travel": ("travel", "journey", "guidebook"),
}

stats = defaultdict(int)


# --------------------------------------------------------------------------
# parsing helpers
# --------------------------------------------------------------------------

def split_authors(raw: str) -> list[str]:
    """Book-Crossing stores exactly one author string per book.

    There is no reliable multi-author separator: the 11 records that contain
    ';' are broken encodings (e.g. 'William Goldi;Ng' for William Golding),
    and '&amp;' itself contains a semicolon. So each book gets one author and
    book_authors.author_order is always 1 — documented in data/README.md.
    """
    name = html.unescape(raw or "").strip()
    return [name] if name else []


def clean_year(raw: str):
    """Return a valid year, or None. Counts every drop (rule 3)."""
    raw = (raw or "").strip()
    if not raw.isdigit():
        stats["year_dropped_non_numeric"] += 1
        return None
    year = int(raw)
    if year < MIN_YEAR or year > MAX_YEAR:
        stats["year_dropped_out_of_range"] += 1
        return None
    if year > datetime.now().year:
        stats["year_dropped_in_future"] += 1
        return None
    return year


def cover_url(isbn: str | None, source: str | None):
    if isbn:
        return f"https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg"
    return source or None


def read_rows(path: str):
    """Yield dict rows. Skips physically broken lines and counts them."""
    with open(path, encoding="latin-1", newline="") as fh:
        reader = csv.reader(fh, delimiter=";", quotechar='"')
        header = next(reader)
        header = [h.strip() for h in header]
        for row in reader:
            if len(row) < len(header):
                stats["broken_lines"] += 1
                continue
            yield dict(zip(header, row))


def name_key(text: str) -> str:
    """Collation key: what MySQL's utf8mb4_0900_ai_ci considers "the same".

    The unique indexes are accent-insensitive, so 'Honoré de Balzac' and
    'Honore de Balzac' collide even though the strings differ. Casefold alone
    is not enough - the L scale import fails on exactly that pair (error 1062)
    - so accents are stripped before folding.
    """
    decomposed = unicodedata.normalize("NFKD", text)
    without_marks = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return without_marks.casefold()


def dedupe_ci(names) -> list[str]:
    """Keeps one spelling per collation key.

    The unique indexes use a case-insensitive, accent-insensitive collation,
    so 'HarperCollins' / 'harpercollins' / 'Harpercollíns' are one publisher.
    """
    first: dict[str, str] = {}
    for name in sorted(names):
        first.setdefault(name_key(name), name)
    return list(first.values())


# --------------------------------------------------------------------------
# build the in-memory model
# --------------------------------------------------------------------------

def build(data_dir: str, scale: str):
    books_path = os.path.join(data_dir, "BX-Books.csv")
    users_path = os.path.join(data_dir, "BX-Users.csv")
    ratings_path = os.path.join(data_dir, "BX-Book-Ratings.csv")
    missing = [p for p in (books_path, users_path, ratings_path) if not os.path.exists(p)]
    if missing:
        target = os.path.join(ROOT, "data", "raw")
        sys.exit(
            "[x] raw data files are missing.\n\n"
            "    The Book-Crossing CSVs are research-only, so they are not part\n"
            "    of this repository and have to be fetched once. Run either\n\n"
            "        python scripts/fetch_data.py\n\n"
            "    or place the three files in:\n\n"
            f"        {target}\n"
            "            BX-Books.csv\n"
            "            BX-Users.csv\n"
            "            BX-Book-Ratings.csv\n\n"
            "    Another folder works too: --data-dir <folder>.\n"
            "    data/README.md section 1 lists the mirror, the licence and the\n"
            "    byte and row counts that prove a download is complete.\n\n"
            f"    Not found: {', '.join(missing)}"
        )

    n_books, n_users, n_inter = SCALES[scale]

    # ---- interactions first ----------------------------------------------
    # We must know which books are actually rated before choosing books:
    # ratings are heavily concentrated on a few popular titles, so a random
    # sample of 5,000 books would carry almost no ratings.
    #
    # Every ISBN goes through name_key() here and in the book stage below.
    # `uk_books_isbn` is case-insensitive, so '000225669X' and '000225669x'
    # are the same book to MySQL; keying both sides the same way de-duplicates
    # them AND still links the ratings of one spelling to the other's row.
    raw_interactions = []
    per_isbn: dict[str, int] = defaultdict(int)
    for row in read_rows(ratings_path):
        stats["ratings_read"] += 1
        raw_id = (row.get("User-ID") or "").strip()
        isbn = (row.get("ISBN") or "").strip()
        raw_rating = (row.get("Book-Rating") or "").strip()
        if not raw_id.isdigit() or not raw_rating.isdigit() or not isbn:
            stats["ratings_skipped_bad_row"] += 1
            continue
        key = name_key(isbn)
        raw_interactions.append((int(raw_id), key, int(raw_rating)))
        per_isbn[key] += 1

    # ---- books, de-duplicated by ISBN ------------------------------------
    by_isbn: dict[str, dict] = {}
    no_isbn: list[dict] = []
    for row in read_rows(books_path):
        stats["books_read"] += 1
        isbn = (row.get("ISBN") or "").strip() or None
        title = html.unescape((row.get("Book-Title") or "")).strip()
        if not title:
            stats["books_skipped_no_title"] += 1
            continue
        # titles VARCHAR(255): one row in Book-Crossing is 256 characters long
        if len(title) > MAX_TITLE:
            title = title[:MAX_TITLE].rstrip()
            stats["title_truncated"] += 1
        rec = {
            "isbn": isbn,
            "key": name_key(isbn) if isbn else None,
            "title": title,
            "authors": split_authors(row.get("Book-Author") or ""),
            "year": clean_year(row.get("Year-Of-Publication")),
            "publisher": html.unescape((row.get("Publisher") or "")).strip() or UNKNOWN_PUBLISHER,
            "cover": cover_url(isbn, row.get("Image-URL-M")),
        }
        if isbn:
            if rec["key"] in by_isbn:
                stats["isbn_duplicates"] += 1
                continue
            by_isbn[rec["key"]] = rec
        else:
            no_isbn.append(rec)

    all_books = sorted(by_isbn.values(), key=lambda r: r["key"]) + no_isbn
    if scale == "S":
        # keep the most-rated books so the demo has real ratings to average
        known_isbn = set(by_isbn)
        ranked_isbn = sorted((i for i in per_isbn if i in known_isbn),
                             key=lambda i: (-per_isbn[i], i))
        keep_isbns = set(ranked_isbn[:n_books])
        book_list = [b for b in all_books if b["key"] in keep_isbns]
        stats["books_dropped_no_ratings"] = len(all_books) - len(book_list)
    else:
        book_list = all_books
    book_list.sort(key=lambda r: r["key"] or "zzz")
    stats["books_kept"] = len(book_list)

    kept_isbns = {b["key"] for b in book_list if b["key"]}

    # ---- users -----------------------------------------------------------
    # Only users that interact with a kept book are useful; rank by activity
    # so S scale gets users who actually have a shelf.
    known_users = {int((row.get("User-ID") or "0").strip())
                   for row in read_rows(users_path)
                   if (row.get("User-ID") or "").strip().isdigit()}
    stats["users_read"] = len(known_users)

    linked = [r for r in raw_interactions if r[1] in kept_isbns and r[0] in known_users]
    stats["ratings_skipped_unknown_book"] = len(raw_interactions) - len(linked)

    per_user: dict[int, int] = defaultdict(int)
    for uid, _, _ in linked:
        per_user[uid] += 1
    ranked_users = sorted(per_user, key=lambda u: (-per_user[u], u))
    kept_users = sorted(ranked_users[:n_users] if n_users else ranked_users)
    kept_user_set = set(kept_users)

    interactions = [r for r in linked if r[0] in kept_user_set]
    interactions.sort(key=lambda r: (r[0], r[1]))
    if n_inter is not None and len(interactions) > n_inter:
        interactions = random.Random(SEED).sample(interactions, n_inter)
        interactions.sort(key=lambda r: (r[0], r[1]))

    stats["users_kept"] = len(kept_users)
    stats["interactions_kept"] = len(interactions)

    # ---- split interactions into reviews / reading_records ----------------
    # reading_records has PK (user_id, book_id): a user who rated a book twice
    # in the source must still produce exactly one shelf row.
    reviews, seen_pairs = [], set()
    shelf: dict[tuple[int, str], str] = {}
    for user_id, isbn, rating in interactions:
        pair = (user_id, isbn)
        if rating == 0:
            shelf.setdefault(pair, "read")
            stats["rating_zero_to_reading"] += 1
            continue
        stars = max(1, min(5, round(rating / 2)))
        if pair in seen_pairs:
            stats["reviews_deduplicated"] += 1
            continue
        seen_pairs.add(pair)
        reviews.append((user_id, isbn, stars))
        shelf.setdefault(pair, "read" if stars >= 3 else "reading")

    reading = [(u, i, s) for (u, i), s in shelf.items()]
    stats["reviews"] = len(reviews)
    stats["reading_records"] = len(reading)
    return book_list, kept_users, reviews, reading


# --------------------------------------------------------------------------
# database writer
# --------------------------------------------------------------------------

def _fail_on_access_error(exc, user):
    """Replace the four access errors an import can hit with a usable message.

    Reading is fine for the application account, but the import truncates every
    table and rebuilds the aggregates, which needs DDL rights. The account in
    .env.example (DB_USER) is CRUD-only on purpose, so a run that forgets
    DB_ADMIN_USER stops at the first TRUNCATE with a bare MySQL error.
    """
    args = getattr(exc, "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    reasons = {
        1044: "this account cannot access the database",
        1045: "the password was rejected",
        1142: "this account cannot TRUNCATE the tables",
        1227: "this account lacks a privilege the import needs",
    }
    if code not in reasons:
        return
    sys.exit(
        f"[x] MySQL {code}: {reasons[code]}.\n\n"
        f"    The import ran as '{user}'. It truncates all nine tables and\n"
        "    recomputes the rating aggregates, so it needs an account with DDL\n"
        "    rights. Set DB_ADMIN_USER and DB_ADMIN_PASSWORD in the project\n"
        "    .env (see .env.example) or pass --user.\n"
        "    data/README.md section 7 shows the expected configuration."
    )


def connect(args):
    """Open one connection for the build.

    The import truncates tables and writes as the owner of the schema, so it
    uses the admin account (DB_ADMIN_USER / DB_ADMIN_PASSWORD, falling back to
    root) rather than the application account, which is limited to CRUD on
    purpose. Same rule as the E1 script.
    """
    import pymysql

    admin_user = os.getenv("DB_ADMIN_USER")
    if args.user:
        user = args.user
    else:
        user = admin_user or os.getenv("DB_USER") or "root"

    if admin_user and user == admin_user:
        password = os.getenv("DB_ADMIN_PASSWORD", "")
    else:
        password = os.getenv("DB_PASSWORD", "")

    try:
        return pymysql.connect(
            host=args.host or os.getenv("DB_HOST", "127.0.0.1"),
            port=args.port or int(os.getenv("DB_PORT", "3306")),
            user=user,
            password=password,
            database=args.database or os.getenv("DB_NAME", "book_community"),
            charset="utf8mb4",
            autocommit=False,
        )
    except pymysql.err.OperationalError as exc:
        _fail_on_access_error(exc, user)
        raise


def wipe(cur):
    cur.execute("SET FOREIGN_KEY_CHECKS=0")
    for t in ("reading_records", "reviews", "book_tags", "book_authors",
              "books", "tags", "authors", "publishers", "users"):
        cur.execute(f"TRUNCATE TABLE {t}")
    cur.execute("SET FOREIGN_KEY_CHECKS=1")


def insert_chunked(cur, sql, rows):
    """Send multi-row INSERTs in bounded batches.

    At the L scale a single executemany is 271k rows in one statement, which
    can exceed the server's max_allowed_packet. Chunking keeps every
    statement small and the memory flat.
    """
    for i in range(0, len(rows), CHUNK):
        cur.executemany(sql, rows[i:i + CHUNK])


def write(cur, book_list, kept_users, reviews, reading):
    wipe(cur)

    # publishers
    # INSERT IGNORE: dedupe_ci collapses by our own collation key, but MySQL
    # may still fold two names we kept apart, so the database has the final
    # say instead of failing the whole import on one pair.
    pub_names = dedupe_ci(b["publisher"] for b in book_list)
    pub_names = [UNKNOWN_PUBLISHER] + [n for n in pub_names if n != UNKNOWN_PUBLISHER]
    insert_chunked(cur, "INSERT IGNORE INTO publishers (name) VALUES (%s)",
                   [(n,) for n in pub_names])
    cur.execute("SELECT publisher_id, name FROM publishers")
    pub_id = {name_key(name): pid for pid, name in cur.fetchall()}
    stats["publishers"] = len(pub_id)

    # authors + book_authors
    author_names = dedupe_ci(a for b in book_list for a in b["authors"])
    insert_chunked(cur, "INSERT IGNORE INTO authors (name) VALUES (%s)",
                   [(n,) for n in author_names])
    cur.execute("SELECT author_id, name FROM authors")
    author_id = {name_key(name): aid for aid, name in cur.fetchall()}
    stats["authors"] = len(author_id)

    # books
    buffer = [(b["title"], b["isbn"], pub_id[name_key(b["publisher"])],
               b["year"], b["cover"]) for b in book_list]
    insert_chunked(
        cur,
        "INSERT INTO books (title, isbn, publisher_id, publish_year, cover_url) "
        "VALUES (%s, %s, %s, %s, %s)",
        buffer)
    # The table was truncated, so ids run 1..n in the same order as book_list.
    cur.execute("SELECT book_id FROM books ORDER BY book_id")
    book_ids = [r[0] for r in cur.fetchall()]
    if len(book_ids) != len(book_list):
        raise RuntimeError("book_id count does not match the parsed book count")
    isbn_to_book_id = {b["key"]: bid for b, bid in zip(book_list, book_ids) if b["key"]}
    stats["books"] = len(book_ids)

    # book_authors
    ba = []
    for b, bid in zip(book_list, book_ids):
        for order, name in enumerate(b["authors"], start=1):
            ba.append((bid, author_id[name_key(name)], order))
    if ba:
        insert_chunked(
            cur,
            "INSERT INTO book_authors (book_id, author_id, author_order) VALUES (%s, %s, %s)",
            ba)
    stats["book_authors"] = len(ba)

    # users
    insert_chunked(
        cur,
        "INSERT INTO users (user_id, username, email, password_hash) VALUES (%s, %s, %s, %s)",
        [(u, f"user{u}", f"user{u}@example.com", "demo_hash_not_a_real_password")
         for u in kept_users])
    stats["users"] = len(kept_users)

    # reviews
    rv = []
    for user_id, isbn, stars in reviews:
        bid = isbn_to_book_id[isbn]
        rv.append((bid, user_id, stars))
    insert_chunked(
        cur,
        "INSERT INTO reviews (book_id, user_id, rating) VALUES (%s, %s, %s)",
        rv)
    stats["reviews"] = len(rv)

    # reading_records
    rr = [(u, isbn_to_book_id[i], s) for u, i, s in reading]
    insert_chunked(
        cur,
        "INSERT INTO reading_records (user_id, book_id, status) VALUES (%s, %s, %s)",
        rr)
    stats["reading_records"] = len(rr)

    # tags by title keyword
    cur.executemany("INSERT INTO tags (name) VALUES (%s)", [(t,) for t in TAG_RULES])
    cur.execute("SELECT tag_id, name FROM tags")
    tag_id = {name: tid for tid, name in cur.fetchall()}
    bt, hit = [], set()
    for b, bid in zip(book_list, book_ids):
        title = b["title"].lower()
        for tag, words in TAG_RULES.items():
            if any(w in title for w in words):
                bt.append((bid, tag_id[tag]))
                hit.add(bid)
    insert_chunked(cur, "INSERT INTO book_tags (book_id, tag_id) VALUES (%s, %s)", bt)
    stats["book_tags"] = len(bt)
    stats["tagged_books"] = len(hit)

    # cached aggregates
    cur.execute("""
        UPDATE books b
        LEFT JOIN (
            SELECT book_id, ROUND(AVG(rating), 2) AS a, COUNT(*) AS c
            FROM reviews GROUP BY book_id
        ) r ON b.book_id = r.book_id
        SET b.avg_rating = COALESCE(r.a, 0), b.review_count = COALESCE(r.c, 0)
    """)


def main():
    ap = argparse.ArgumentParser(description="Import Book-Crossing into book_community")
    ap.add_argument("--scale", choices=["S", "L"], default="S")
    ap.add_argument("--data-dir", default=None, help="folder holding BX-*.csv")
    ap.add_argument("--host", default=None, help="default: DB_HOST in the project .env")
    ap.add_argument("--port", type=int, default=None, help="default: DB_PORT in the project .env")
    ap.add_argument("--user", default=None, help="default: DB_ADMIN_USER, else DB_USER, else root")
    ap.add_argument("--database", default=None, help="default: DB_NAME in the project .env")
    ap.add_argument("--dry-run", action="store_true", help="parse only, do not touch MySQL")
    args = ap.parse_args()

    data_dir = args.data_dir
    if not data_dir:
        data_dir = next((d for d in DATA_DIR_CANDIDATES if os.path.isdir(d)), DATA_DIR_CANDIDATES[0])

    print(f"[1/3] parsing {data_dir}  (scale={args.scale})")
    books, users, reviews, reading = build(data_dir, args.scale)
    print(f"      books={len(books):,}  users={len(users):,}  "
          f"reviews={len(reviews):,}  reading_records={len(reading):,}")

    if args.dry_run:
        print("[2/3] dry run — database untouched")
    else:
        user = args.user or os.getenv("DB_ADMIN_USER") or os.getenv("DB_USER") or "root"
        conn = connect(args)
        print(
            "[2/3] writing to "
            f"{user}@"
            f"{args.host or os.getenv('DB_HOST', '127.0.0.1')}:"
            f"{args.port or int(os.getenv('DB_PORT', '3306'))}/"
            f"{args.database or os.getenv('DB_NAME', 'book_community')}"
        )
        try:
            with conn.cursor() as cur:
                write(cur, books, users, reviews, reading)
            conn.commit()
        except Exception as exc:
            conn.rollback()
            _fail_on_access_error(exc, user)
            raise
        finally:
            conn.close()

    print("[3/3] summary")
    for k in sorted(stats):
        print(f"      {k:34} {stats[k]:>10,}")


if __name__ == "__main__":
    main()
