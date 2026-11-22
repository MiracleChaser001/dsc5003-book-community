"""Public catalog and lookup endpoints, mounted under /api by create_app.

R3 owns catalog reads. Review/reading-status writes belong to R4; this module
does not add catalog administration or mutate the R1/R2 handoff data.
"""

from contextlib import contextmanager

from flask import Blueprint, jsonify, request

from . import APIError
from .db import get_connection


bp = Blueprint("books", __name__)
_SORTS = {
    "rating_desc": "b.avg_rating DESC, b.review_count DESC, b.book_id DESC",
    "year_desc": "b.publish_year DESC, b.book_id DESC",
    "title_asc": "b.title ASC, b.book_id ASC",
}
_SUMMARY = (
    "b.book_id, b.title, b.isbn, b.publisher_id, p.name AS publisher_name, "
    "b.publish_year, b.cover_url, b.avg_rating, b.review_count"
)
_BOOKS_FROM = "FROM books b JOIN publishers p ON p.publisher_id = b.publisher_id"
_DICTIONARIES = {
    "tags": "tag_id",
    "authors": "author_id",
    "publishers": "publisher_id",
}


def _invalid(message):
    raise APIError("INVALID_PARAMETER", message)


def _validate_parameters(allowed):
    if set(request.args) - set(allowed):
        _invalid("Unknown query parameter")
    if any(len(request.args.getlist(key)) != 1 for key in request.args):
        _invalid("Repeated query parameters are not allowed")


def _integer(value, name, minimum=1, maximum=None):
    if not value or not value.isascii() or not value.isdecimal():
        _invalid(f"{name} must be a decimal integer")
    try:
        number = int(value)
    except ValueError:
        _invalid(f"{name} is too large")
    if number < minimum or (maximum is not None and number > maximum):
        _invalid(f"{name} is outside the allowed range")
    return number


def _list_options():
    page = _integer(request.args.get("page", "1"), "page")
    page_size = _integer(request.args.get("page_size", "20"), "page_size", maximum=100)
    keyword = request.args.get("q", "").strip()
    if len(keyword) > 255:
        _invalid("q must contain at most 255 characters")
    return page, page_size, keyword


def _contains_pattern(keyword):
    # An explicit escape character makes backslashes literal independently of
    # MySQL's backslash SQL modes. Escape ! before escaping the LIKE wildcards.
    escaped = keyword.replace("!", "!!").replace("%", "!%").replace("_", "!_")
    return "%" + escaped + "%"


@contextmanager
def _read_cursor():
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
    except Exception:
        conn.rollback()
        raise
    finally:
        # Closing a read-only connection also ends its read transaction.
        conn.close()


def _summary(row):
    result = dict(row)
    # Flask otherwise serializes MySQL DECIMAL values as JSON strings.
    result["avg_rating"] = float(result["avg_rating"])
    return result


def _page(items, total, page, page_size):
    return jsonify(items=items, total=total, page=page, page_size=page_size)


@bp.get("/books")
def list_books():
    # tag_id remains an optional future feature and is deliberately rejected.
    _validate_parameters({"q", "year", "sort", "page", "page_size"})
    page, page_size, keyword = _list_options()
    order = "b.book_id DESC"
    if "sort" in request.args:
        sort = request.args["sort"]
        if sort not in _SORTS:
            _invalid("sort must be rating_desc, year_desc or title_asc")
        order = _SORTS[sort]

    conditions, parameters = [], []
    if keyword:
        conditions.append("b.title LIKE %s ESCAPE '!'")
        parameters.append(_contains_pattern(keyword))
    if "year" in request.args:
        year = _integer(request.args["year"], "year", minimum=1450, maximum=2100)
        conditions.append("b.publish_year = %s")
        parameters.append(year)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    offset = (page - 1) * page_size

    with _read_cursor() as cursor:
        # Count books, not author/tag join rows; use the same filters as the page.
        cursor.execute(f"SELECT COUNT(*) AS total {_BOOKS_FROM}{where}", tuple(parameters))
        total = cursor.fetchone()["total"]
        if offset >= total:
            return _page([], total, page, page_size)
        cursor.execute(
            f"SELECT {_SUMMARY} {_BOOKS_FROM}{where} ORDER BY {order} LIMIT %s OFFSET %s",
            tuple(parameters) + (page_size, offset),
        )
        items = [_summary(row) for row in cursor.fetchall()]
    return _page(items, total, page, page_size)


@bp.get("/books/<book_id>")
def book_detail(book_id):
    _validate_parameters(set())
    identity = _integer(book_id, "book_id", maximum=4294967295)
    with _read_cursor() as cursor:
        cursor.execute(f"SELECT {_SUMMARY} {_BOOKS_FROM} WHERE b.book_id = %s", (identity,))
        row = cursor.fetchone()
        if row is None:
            raise APIError("BOOK_NOT_FOUND", "Book not found", 404)
        book = _summary(row)
        # Read structured author data; do not split v_book_detail's GROUP_CONCAT.
        cursor.execute(
            "SELECT a.author_id, a.name, ba.author_order "
            "FROM book_authors ba JOIN authors a ON a.author_id = ba.author_id "
            "WHERE ba.book_id = %s ORDER BY ba.author_order ASC, a.author_id ASC",
            (identity,),
        )
        book["authors"] = cursor.fetchall()
        cursor.execute(
            "SELECT t.tag_id, t.name FROM book_tags bt "
            "JOIN tags t ON t.tag_id = bt.tag_id "
            "WHERE bt.book_id = %s ORDER BY t.tag_id ASC",
            (identity,),
        )
        book["tags"] = cursor.fetchall()
    return jsonify(book)


def _dictionary(kind):
    _validate_parameters({"q", "page", "page_size"})
    page, page_size, keyword = _list_options()
    # Identifiers come only from this fixed registry, never from request data.
    identity = _DICTIONARIES[kind]
    where = " WHERE name LIKE %s ESCAPE '!'" if keyword else ""
    parameters = (_contains_pattern(keyword),) if keyword else ()
    offset = (page - 1) * page_size
    with _read_cursor() as cursor:
        cursor.execute(f"SELECT COUNT(*) AS total FROM {kind}{where}", parameters)
        total = cursor.fetchone()["total"]
        if offset >= total:
            return _page([], total, page, page_size)
        cursor.execute(
            f"SELECT {identity}, name FROM {kind}{where} "
            f"ORDER BY name ASC, {identity} ASC LIMIT %s OFFSET %s",
            parameters + (page_size, offset),
        )
        items = cursor.fetchall()
    return _page(items, total, page, page_size)


@bp.get("/tags")
def list_tags():
    return _dictionary("tags")


@bp.get("/authors")
def list_authors():
    return _dictionary("authors")


@bp.get("/publishers")
def list_publishers():
    return _dictionary("publishers")
