"""Review endpoints 8-12, mounted under /api by create_app.

Covers the public review list, the three owner-only writes, and the
"reviews I wrote" list. Reading status lives in reading.py.

Two rules this module follows, both from docs/api-contract.md:

* a book's aggregate columns are recomputed inside the same transaction that
  writes the review, so `books.avg_rating` / `books.review_count` cannot drift
  from the reviews table (E2 in the report measures the alternative);
* every write locks the `books` row with SELECT ... FOR UPDATE before it
  touches `reviews`. The insert needs a shared lock on the parent row for its
  foreign key, and upgrading that shared lock to exclusive later is what
  deadlocks two concurrent writers, so the exclusive lock is taken first.
"""

from contextlib import contextmanager
from datetime import timezone

from flask import Blueprint, jsonify, request
from pymysql.err import IntegrityError

from . import APIError, get_json_object
from .auth import get_current_user, login_required
from .db import get_connection


bp = Blueprint("reviews", __name__)

PAGE_SIZE_DEFAULT = 20
PAGE_SIZE_MAX = 100
RATING_MIN, RATING_MAX = 1, 5
CONTENT_MAX = 10000
ID_MAX = 4294967295

_REVIEW_COLUMNS = (
    "r.review_id, r.book_id, r.user_id, u.username, r.rating, r.content, "
    "r.created_at, r.updated_at"
)
_REVIEW_FROM = "FROM reviews r JOIN users u ON u.user_id = r.user_id"

_RECOMPUTE = (
    "UPDATE books SET "
    "avg_rating = COALESCE((SELECT ROUND(AVG(rating), 2) FROM reviews "
    "WHERE book_id = %s), 0), "
    "review_count = (SELECT COUNT(*) FROM reviews WHERE book_id = %s) "
    "WHERE book_id = %s"
)


# ---------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------
def invalid(message):
    raise APIError("INVALID_PARAMETER", message)


def validate_parameters(allowed):
    """Reject unknown or repeated query parameters, as the contract requires."""
    if set(request.args) - set(allowed):
        invalid("Unknown query parameter")
    if any(len(request.args.getlist(key)) != 1 for key in request.args):
        invalid("Repeated query parameters are not allowed")


def integer(value, name, minimum=1, maximum=ID_MAX):
    if not value or not value.isascii() or not value.isdecimal():
        invalid(f"{name} must be a decimal integer")
    try:
        number = int(value)
    except ValueError:
        invalid(f"{name} is too large")
    if number < minimum or (maximum is not None and number > maximum):
        invalid(f"{name} is outside the allowed range")
    return number


def paging():
    """page / page_size with the contract's defaults and bounds."""
    page = integer(request.args.get("page", "1"), "page")
    page_size = integer(request.args.get("page_size", str(PAGE_SIZE_DEFAULT)),
                        "page_size", maximum=PAGE_SIZE_MAX)
    return page, page_size


def iso_utc(value):
    """TIMESTAMP is stored in UTC (db.py pins the session zone); emit `Z`."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


@contextmanager
def read_cursor():
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def write_transaction():
    """Connection whose work is committed only if the block returns normally."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def current_user_id():
    user = get_current_user()
    if user is None:  # login_required already raised; kept for direct callers
        raise APIError("AUTH_REQUIRED", "Authentication required", 401)
    return user["user_id"]


def review_json(row):
    return {
        "review_id": row["review_id"],
        "book_id": row["book_id"],
        "user_id": row["user_id"],
        "username": row["username"],
        "rating": int(row["rating"]),
        "content": row["content"],
        "created_at": iso_utc(row["created_at"]),
        "updated_at": iso_utc(row["updated_at"]),
    }


def book_summary_json(row):
    """BookSummary as defined in the contract; fields are listed explicitly so
    a joined row can never leak review columns into the nested object."""
    return {
        "book_id": row["book_id"],
        "title": row["title"],
        "isbn": row["isbn"],
        "publisher_id": row["publisher_id"],
        "publisher_name": row["publisher_name"],
        "publish_year": row["publish_year"],
        "cover_url": row["cover_url"],
        "avg_rating": float(row["avg_rating"]),
        "review_count": int(row["review_count"]),
    }


def read_book_rating(cursor, book_id):
    cursor.execute("SELECT book_id, avg_rating, review_count FROM books WHERE book_id = %s",
                   (book_id,))
    row = cursor.fetchone()
    return {
        "book_id": row["book_id"],
        "avg_rating": float(row["avg_rating"]),
        "review_count": int(row["review_count"]),
    }


def lock_book(cursor, book_id):
    """Take the exclusive parent lock first; 404 when the book is gone."""
    cursor.execute("SELECT book_id FROM books WHERE book_id = %s FOR UPDATE", (book_id,))
    if cursor.fetchone() is None:
        raise APIError("BOOK_NOT_FOUND", "Book not found", 404)


def review_fields():
    """Read {rating, content} with the contract's validation rules."""
    validate_parameters(set())
    data = get_json_object()
    unknown = set(data) - {"rating", "content"}
    if unknown:
        invalid("Unknown field(s): " + ", ".join(sorted(unknown)))
    if "rating" not in data:
        invalid("rating is required")

    rating = data["rating"]
    # bool is an int subclass in Python, so True would silently become 1.
    if type(rating) is not int or not RATING_MIN <= rating <= RATING_MAX:
        invalid("rating must be an integer between 1 and 5")

    content = data.get("content")
    if content is not None:
        if not isinstance(content, str):
            invalid("content must be a string or null")
        content = content.strip()
        if len(content) > CONTENT_MAX:
            invalid(f"content must contain at most {CONTENT_MAX} characters")
        if not content:
            content = None
    return rating, content


def owned_review(cursor, review_id, user_id):
    """Return the review row, raising the contract's 404 / 403."""
    cursor.execute(
        "SELECT review_id, book_id, user_id FROM reviews WHERE review_id = %s",
        (review_id,),
    )
    row = cursor.fetchone()
    if row is None:
        raise APIError("REVIEW_NOT_FOUND", "Review not found", 404)
    if row["user_id"] != user_id:
        raise APIError("FORBIDDEN", "Operation not permitted", 403)
    return row


# ---------------------------------------------------------------------
# 8 - public review list
# ---------------------------------------------------------------------
@bp.get("/books/<book_id>/reviews")
def list_reviews(book_id):
    validate_parameters({"page", "page_size"})
    identity = integer(book_id, "book_id")
    page, page_size = paging()
    offset = (page - 1) * page_size

    with read_cursor() as cursor:
        cursor.execute("SELECT 1 FROM books WHERE book_id = %s", (identity,))
        if cursor.fetchone() is None:
            raise APIError("BOOK_NOT_FOUND", "Book not found", 404)
        cursor.execute("SELECT COUNT(*) AS total FROM reviews WHERE book_id = %s", (identity,))
        total = cursor.fetchone()["total"]
        if offset >= total:
            return jsonify(items=[], total=total, page=page, page_size=page_size)
        cursor.execute(
            f"SELECT {_REVIEW_COLUMNS} {_REVIEW_FROM} WHERE r.book_id = %s "
            "ORDER BY r.created_at DESC, r.review_id DESC LIMIT %s OFFSET %s",
            (identity, page_size, offset),
        )
        items = [review_json(row) for row in cursor.fetchall()]
    return jsonify(items=items, total=total, page=page, page_size=page_size)


# ---------------------------------------------------------------------
# 9 - create or overwrite my review of this book
# ---------------------------------------------------------------------
@bp.post("/books/<book_id>/reviews")
@login_required
def upsert_review(book_id):
    identity = integer(book_id, "book_id")
    user_id = current_user_id()
    rating, content = review_fields()

    with write_transaction() as cursor:
        lock_book(cursor, identity)
        cursor.execute(
            "SELECT review_id FROM reviews WHERE user_id = %s AND book_id = %s",
            (user_id, identity),
        )
        existing = cursor.fetchone()
        try:
            if existing is None:
                cursor.execute(
                    "INSERT INTO reviews (book_id, user_id, rating, content) "
                    "VALUES (%s, %s, %s, %s)",
                    (identity, user_id, rating, content),
                )
                review_id = cursor.lastrowid
                created = True
            else:
                review_id = existing["review_id"]
                cursor.execute(
                    "UPDATE reviews SET rating = %s, content = %s WHERE review_id = %s",
                    (rating, content, review_id),
                )
                created = False
        except IntegrityError as error:
            # Two requests of the same user can pass the read above at the
            # same time; uk_reviews_user_book rejects the second insert.
            if error.args and error.args[0] == 1062:
                raise APIError("REVIEW_EXISTS", "Review already exists for this book",
                               409) from None
            raise

        cursor.execute(_RECOMPUTE, (identity, identity, identity))
        cursor.execute(f"SELECT {_REVIEW_COLUMNS} {_REVIEW_FROM} WHERE r.review_id = %s",
                       (review_id,))
        review = review_json(cursor.fetchone())
        book_rating = read_book_rating(cursor, identity)

    return jsonify(review=review, book_rating=book_rating), 201 if created else 200


# ---------------------------------------------------------------------
# 10 - edit one of my reviews
# ---------------------------------------------------------------------
@bp.put("/reviews/<review_id>")
@login_required
def update_review(review_id):
    identity = integer(review_id, "review_id")
    user_id = current_user_id()
    rating, content = review_fields()

    with write_transaction() as cursor:
        row = owned_review(cursor, identity, user_id)
        book_id = row["book_id"]
        # Same lock order as the create path: parent first, then the child row.
        lock_book(cursor, book_id)
        cursor.execute("SELECT review_id FROM reviews WHERE review_id = %s FOR UPDATE",
                       (identity,))
        if cursor.fetchone() is None:
            raise APIError("REVIEW_NOT_FOUND", "Review not found", 404)
        cursor.execute("UPDATE reviews SET rating = %s, content = %s WHERE review_id = %s",
                       (rating, content, identity))
        cursor.execute(_RECOMPUTE, (book_id, book_id, book_id))
        cursor.execute(f"SELECT {_REVIEW_COLUMNS} {_REVIEW_FROM} WHERE r.review_id = %s",
                       (identity,))
        review = review_json(cursor.fetchone())
        book_rating = read_book_rating(cursor, book_id)

    return jsonify(review=review, book_rating=book_rating)


# ---------------------------------------------------------------------
# 11 - delete one of my reviews
# ---------------------------------------------------------------------
@bp.delete("/reviews/<review_id>")
@login_required
def delete_review(review_id):
    identity = integer(review_id, "review_id")
    user_id = current_user_id()
    validate_parameters(set())

    with write_transaction() as cursor:
        row = owned_review(cursor, identity, user_id)
        book_id = row["book_id"]
        lock_book(cursor, book_id)
        cursor.execute("DELETE FROM reviews WHERE review_id = %s", (identity,))
        if cursor.rowcount == 0:
            raise APIError("REVIEW_NOT_FOUND", "Review not found", 404)
        cursor.execute(_RECOMPUTE, (book_id, book_id, book_id))
        book_rating = read_book_rating(cursor, book_id)

    return jsonify(deleted_review_id=identity, book_rating=book_rating)


# ---------------------------------------------------------------------
# 12 - reviews I wrote, newest first
# ---------------------------------------------------------------------
@bp.get("/me/reviews")
@login_required
def my_reviews():
    validate_parameters({"page", "page_size"})
    user_id = current_user_id()
    page, page_size = paging()
    offset = (page - 1) * page_size

    with read_cursor() as cursor:
        cursor.execute("SELECT COUNT(*) AS total FROM reviews WHERE user_id = %s", (user_id,))
        total = cursor.fetchone()["total"]
        if offset >= total:
            return jsonify(items=[], total=total, page=page, page_size=page_size)
        cursor.execute(
            f"SELECT {_REVIEW_COLUMNS}, b.book_id AS summary_book_id, b.title, b.isbn, "
            "b.publisher_id, p.name AS publisher_name, b.publish_year, b.cover_url, "
            "b.avg_rating, b.review_count "
            f"{_REVIEW_FROM} JOIN books b ON b.book_id = r.book_id "
            "JOIN publishers p ON p.publisher_id = b.publisher_id "
            "WHERE r.user_id = %s "
            "ORDER BY r.updated_at DESC, r.review_id DESC LIMIT %s OFFSET %s",
            (user_id, page_size, offset),
        )
        items = []
        for row in cursor.fetchall():
            item = review_json(row)
            summary = dict(row)
            summary["book_id"] = row["summary_book_id"]
            item["book"] = book_summary_json(summary)
            items.append(item)
    return jsonify(items=items, total=total, page=page, page_size=page_size)
