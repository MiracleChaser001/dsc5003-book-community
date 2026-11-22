"""Reading-status endpoints 13-16, mounted under /api by create_app.

One row per (user, book) in `reading_records`; `status` is one of want /
reading / read, enforced by ck_rr_status. The contract states there is no
automatic link between a shelf status and a review, so this module never
writes to reviews or books - it only locks the book row before a write so
the foreign key check cannot deadlock with a concurrent review.
"""

from flask import Blueprint, jsonify, request

from . import APIError, get_json_object
from .auth import login_required
from .reviews import (
    book_summary_json,
    current_user_id,
    integer,
    invalid,
    iso_utc,
    lock_book,
    paging,
    read_cursor,
    validate_parameters,
    write_transaction,
)


bp = Blueprint("reading", __name__)

STATUSES = ("want", "reading", "read")


def status_json(book_id, row):
    """ReadingStatus; an unmarked book reports null status and null timestamp."""
    if row is None:
        return {"book_id": book_id, "status": None, "updated_at": None}
    return {
        "book_id": row["book_id"],
        "status": row["status"],
        "updated_at": iso_utc(row["updated_at"]),
    }


def read_status(cursor, user_id, book_id):
    cursor.execute(
        "SELECT book_id, status, updated_at FROM reading_records "
        "WHERE user_id = %s AND book_id = %s",
        (user_id, book_id),
    )
    return cursor.fetchone()


def require_book(cursor, book_id):
    cursor.execute("SELECT 1 FROM books WHERE book_id = %s", (book_id,))
    if cursor.fetchone() is None:
        raise APIError("BOOK_NOT_FOUND", "Book not found", 404)


def require_status():
    validate_parameters(set())
    data = get_json_object()
    unknown = set(data) - {"status"}
    if unknown:
        invalid("Unknown field(s): " + ", ".join(sorted(unknown)))
    if "status" not in data:
        invalid("status is required")
    status = data["status"]
    if status not in STATUSES:
        invalid("status must be want, reading or read")
    return status


# ---------------------------------------------------------------------
# 13 - my status for this book
# ---------------------------------------------------------------------
@bp.get("/books/<book_id>/reading-status")
@login_required
def get_reading_status(book_id):
    validate_parameters(set())
    identity = integer(book_id, "book_id")
    user_id = current_user_id()
    with read_cursor() as cursor:
        require_book(cursor, identity)
        row = read_status(cursor, user_id, identity)
    return jsonify(status_json(identity, row))


# ---------------------------------------------------------------------
# 14 - set my status (insert or overwrite)
# ---------------------------------------------------------------------
@bp.put("/books/<book_id>/reading-status")
@login_required
def set_reading_status(book_id):
    identity = integer(book_id, "book_id")
    user_id = current_user_id()
    status = require_status()

    with write_transaction() as cursor:
        lock_book(cursor, identity)
        # Assigning the same value leaves the row untouched, so updated_at is
        # not bumped and no duplicate row is created.
        cursor.execute(
            "INSERT INTO reading_records (user_id, book_id, status) "
            "VALUES (%s, %s, %s) AS new "
            "ON DUPLICATE KEY UPDATE status = new.status",
            (user_id, identity, status),
        )
        row = read_status(cursor, user_id, identity)
    return jsonify(status_json(identity, row))


# ---------------------------------------------------------------------
# 15 - remove this book from my shelf
# ---------------------------------------------------------------------
@bp.delete("/books/<book_id>/reading-status")
@login_required
def delete_reading_status(book_id):
    validate_parameters(set())
    identity = integer(book_id, "book_id")
    user_id = current_user_id()

    with write_transaction() as cursor:
        lock_book(cursor, identity)
        cursor.execute(
            "DELETE FROM reading_records WHERE user_id = %s AND book_id = %s",
            (user_id, identity),
        )
    # Removing something that is not there still reports the empty state.
    return jsonify(status_json(identity, None))


# ---------------------------------------------------------------------
# 16 - my shelf, optionally filtered by status
# ---------------------------------------------------------------------
@bp.get("/me/shelf")
@login_required
def my_shelf():
    validate_parameters({"status", "page", "page_size"})
    user_id = current_user_id()
    status = request.args.get("status")
    if status is not None and status not in STATUSES:
        invalid("status must be want, reading or read")
    page, page_size = paging()
    offset = (page - 1) * page_size

    where = "WHERE rr.user_id = %s"
    parameters = [user_id]
    if status is not None:
        where += " AND rr.status = %s"
        parameters.append(status)

    with read_cursor() as cursor:
        cursor.execute(f"SELECT COUNT(*) AS total FROM reading_records rr {where}",
                       tuple(parameters))
        total = cursor.fetchone()["total"]
        if offset >= total:
            return jsonify(items=[], total=total, page=page, page_size=page_size)
        cursor.execute(
            "SELECT rr.status, rr.updated_at, b.book_id, b.title, b.isbn, "
            "b.publisher_id, p.name AS publisher_name, b.publish_year, b.cover_url, "
            "b.avg_rating, b.review_count "
            "FROM reading_records rr "
            "JOIN books b ON b.book_id = rr.book_id "
            "JOIN publishers p ON p.publisher_id = b.publisher_id "
            f"{where} "
            "ORDER BY rr.updated_at DESC, b.book_id DESC LIMIT %s OFFSET %s",
            tuple(parameters) + (page_size, offset),
        )
        items = [
            {
                "book": book_summary_json(row),
                "status": row["status"],
                "updated_at": iso_utc(row["updated_at"]),
            }
            for row in cursor.fetchall()
        ]
    return jsonify(items=items, total=total, page=page, page_size=page_size)
