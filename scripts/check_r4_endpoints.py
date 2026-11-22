"""Contract checks for R4's endpoints (docs/api-contract.md #8-#16).

Runs Flask's test client against the real application factory, so routing,
session authentication, JSON handling and SQL are the ones a browser would
hit - no server is started and no request leaves the machine.

    python scripts/check_r4_endpoints.py

The script creates one publisher, two readers and two books, walks every
rule of #8-#16 (success path, validation, ownership, aggregates), then
deletes everything it created even when a check fails. Exit code 0 means
all checks passed.
"""

import argparse
import sys
import traceback
from pathlib import Path


def find_repo_root():
    for parent in Path(__file__).resolve().parents:
        if (parent / "db" / "schema.sql").exists():
            return parent
    raise SystemExit("cannot find the repository root (no db/schema.sql above this script)")


ROOT = find_repo_root()
sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.db import get_connection  # noqa: E402

PUBLISHER = "R4 check press"
TITLE_A = "R4 check book one"
TITLE_B = "R4 check book two"


class Report:
    def __init__(self):
        self.records = []

    def check(self, case_id, title, condition, detail=""):
        self.records.append({"id": case_id, "title": title,
                             "status": "PASS" if condition else "FAIL",
                             "detail": "" if condition else str(detail)})

    def equal(self, case_id, title, actual, expected):
        self.check(case_id, title, actual == expected, f"expected {expected!r}, got {actual!r}")

    def error(self, case_id, title, response, status, code=None):
        body = response.get_json(silent=True) or {}
        got_code = (body.get("error") or {}).get("code")
        ok = response.status_code == status and (code is None or got_code == code)
        self.check(case_id, title, ok,
                   f"expected HTTP {status}/{code}, got {response.status_code}/{got_code}")

    @property
    def failed(self):
        return [r for r in self.records if r["status"] == "FAIL"]


# ---------------------------------------------------------------------
# fixtures
# ---------------------------------------------------------------------
def placeholders(count):
    return ", ".join(["%s"] * count)


def discard_previous_run(cur):
    """Remove rows a previous interrupted run may have left behind.

    Without this the second run dies on uk_publishers_name, which would make
    the script fail for a reason that has nothing to do with the endpoints.
    """
    cur.execute("SELECT book_id FROM books WHERE title IN (%s, %s)", (TITLE_A, TITLE_B))
    book_ids = [row["book_id"] for row in cur.fetchall()]
    cur.execute("SELECT user_id FROM users WHERE username IN (%s, %s)",
                ("r4check_a", "r4check_b"))
    user_ids = [row["user_id"] for row in cur.fetchall()]

    if book_ids:
        marks = placeholders(len(book_ids))
        cur.execute(f"DELETE FROM reviews WHERE book_id IN ({marks})", book_ids)
        cur.execute(f"DELETE FROM reading_records WHERE book_id IN ({marks})", book_ids)
        cur.execute(f"DELETE FROM books WHERE book_id IN ({marks})", book_ids)
    if user_ids:
        marks = placeholders(len(user_ids))
        cur.execute(f"DELETE FROM reviews WHERE user_id IN ({marks})", user_ids)
        cur.execute(f"DELETE FROM reading_records WHERE user_id IN ({marks})", user_ids)
        cur.execute(f"DELETE FROM users WHERE user_id IN ({marks})", user_ids)
    cur.execute("DELETE FROM publishers WHERE name = %s", (PUBLISHER,))


def seed():
    """Create the rows the checks need; return their ids."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            discard_previous_run(cur)
            cur.execute("INSERT INTO publishers (name) VALUES (%s)", (PUBLISHER,))
            publisher_id = cur.lastrowid
            # One statement per row: with a multi-row INSERT, LAST_INSERT_ID()
            # is the id of the FIRST row, which silently shifts every id the
            # checks and the cleanup rely on.
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                ("r4check_a", "r4check_a@test.local", "not-used"),
            )
            user_a = cur.lastrowid
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                ("r4check_b", "r4check_b@test.local", "not-used"),
            )
            user_b = cur.lastrowid
            cur.execute(
                "INSERT INTO books (title, publisher_id, publish_year) VALUES (%s, %s, 2001)",
                (TITLE_A, publisher_id),
            )
            book_a = cur.lastrowid
            cur.execute(
                "INSERT INTO books (title, publisher_id, publish_year) VALUES (%s, %s, 2002)",
                (TITLE_B, publisher_id),
            )
            book_b = cur.lastrowid
        conn.commit()
        return {
            "publisher_id": publisher_id,
            "user_a": user_a,
            "user_b": user_b,
            "book_a": book_a,
            "book_b": book_b,
        }
    finally:
        conn.close()


def cleanup(ids):
    """Remove every row this run owns, child first.

    Reviews and shelf rows are matched by book as well as by user: a failed
    request may have written to a book before its transaction aborted.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            users = (ids["user_a"], ids["user_b"])
            books = (ids["book_a"], ids["book_b"])
            cur.execute("DELETE FROM reviews WHERE user_id IN (%s, %s) OR book_id IN (%s, %s)",
                        users + books)
            cur.execute(
                "DELETE FROM reading_records WHERE user_id IN (%s, %s) OR book_id IN (%s, %s)",
                users + books)
            cur.execute("DELETE FROM books WHERE book_id IN (%s, %s)", books)
            cur.execute("DELETE FROM users WHERE user_id IN (%s, %s)", users)
            cur.execute("DELETE FROM publishers WHERE publisher_id = %s",
                        (ids["publisher_id"],))
        conn.commit()
    finally:
        conn.close()


def stored_aggregate(book_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT avg_rating, review_count FROM books WHERE book_id = %s",
                        (book_id,))
            return cur.fetchone()
    finally:
        conn.close()


def true_aggregate(book_id):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COALESCE(ROUND(AVG(rating), 2), 0) AS avg_rating, "
                "COUNT(*) AS review_count FROM reviews WHERE book_id = %s",
                (book_id,),
            )
            return cur.fetchone()
    finally:
        conn.close()


# ---------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------
def as_user(client, user_id):
    with client.session_transaction() as session:
        session["user_id"] = user_id


def as_anonymous(client):
    with client.session_transaction() as session:
        session.clear()


def with_session(client, user_id, call):
    """Run one call with a hand-made session, then restore the anonymous state."""
    as_user(client, user_id)
    try:
        return call(client)
    finally:
        as_anonymous(client)


def run(report, client, ids):
    a, b = ids["user_a"], ids["user_b"]
    book_a, book_b = ids["book_a"], ids["book_b"]
    reviews = f"/api/books/{book_a}/reviews"
    status_path = f"/api/books/{book_a}/reading-status"

    # --- authentication ------------------------------------------------
    as_anonymous(client)
    report.equal("AUTH-01", "public review list needs no session",
                 client.get(reviews).status_code, 200)
    report.error("AUTH-02", "writing a review needs a session",
                 client.post(reviews, json={"rating": 5}), 401, "AUTH_REQUIRED")
    report.error("AUTH-03", "editing a review needs a session",
                 client.put("/api/reviews/1", json={"rating": 5}), 401, "AUTH_REQUIRED")
    report.error("AUTH-04", "deleting a review needs a session",
                 client.delete("/api/reviews/1"), 401, "AUTH_REQUIRED")
    report.error("AUTH-05", "my reviews need a session",
                 client.get("/api/me/reviews"), 401, "AUTH_REQUIRED")
    report.error("AUTH-06", "reading status needs a session",
                 client.get(status_path), 401, "AUTH_REQUIRED")
    report.error("AUTH-07", "setting reading status needs a session",
                 client.put(status_path, json={"status": "read"}), 401, "AUTH_REQUIRED")
    report.error("AUTH-08", "removing reading status needs a session",
                 client.delete(status_path), 401, "AUTH_REQUIRED")
    report.error("AUTH-09", "my shelf needs a session",
                 client.get("/api/me/shelf"), 401, "AUTH_REQUIRED")
    report.error("AUTH-10", "a stale session id is rejected",
                 with_session(client, 4294967295, lambda c: c.get("/api/me/reviews")),
                 401, "AUTH_REQUIRED")

    # --- request body handling -----------------------------------------
    as_user(client, a)
    report.error("BODY-01", "a non-JSON content type is rejected",
                 client.post(reviews, data="rating=5", content_type="text/plain"),
                 415, "UNSUPPORTED_MEDIA_TYPE")
    report.error("BODY-02", "broken JSON is rejected",
                 client.post(reviews, data="{", content_type="application/json"),
                 400, "INVALID_JSON")
    report.error("BODY-03", "a JSON array is rejected",
                 client.post(reviews, json=[{"rating": 5}]), 400, "INVALID_JSON")
    report.error("BODY-04", "rating is required",
                 client.post(reviews, json={"content": "no rating"}), 400, "INVALID_PARAMETER")
    for case, value in (("05", 0), ("06", 6), ("07", "5"), ("08", 4.5), ("09", True)):
        report.error(f"BODY-{case}", f"rating {value!r} is rejected",
                     client.post(reviews, json={"rating": value}), 400, "INVALID_PARAMETER")
    report.error("BODY-10", "an unknown field is rejected",
                 client.post(reviews, json={"rating": 5, "stars": 5}), 400, "INVALID_PARAMETER")
    report.error("BODY-11", "content over 10000 characters is rejected",
                 client.post(reviews, json={"rating": 5, "content": "x" * 10001}),
                 400, "INVALID_PARAMETER")
    report.error("BODY-12", "content that is not a string is rejected",
                 client.post(reviews, json={"rating": 5, "content": 7}),
                 400, "INVALID_PARAMETER")
    report.error("BODY-13", "unknown query parameters are rejected",
                 client.post(reviews + "?user_id=2", json={"rating": 5}),
                 400, "INVALID_PARAMETER")
    report.error("BODY-14", "a review of a missing book is 404",
                 client.post("/api/books/4294967295/reviews", json={"rating": 5}),
                 404, "BOOK_NOT_FOUND")

    # --- query parameters ----------------------------------------------
    report.error("PARAM-01", "page 0 is rejected", client.get(reviews + "?page=0"),
                 400, "INVALID_PARAMETER")
    report.error("PARAM-02", "page_size over 100 is rejected",
                 client.get(reviews + "?page_size=101"), 400, "INVALID_PARAMETER")
    report.error("PARAM-03", "a repeated parameter is rejected",
                 client.get(reviews + "?page=1&page=1"), 400, "INVALID_PARAMETER")
    report.error("PARAM-04", "a non-numeric book id is rejected",
                 client.get("/api/books/abc/reviews"), 400, "INVALID_PARAMETER")
    report.error("PARAM-05", "an unknown parameter is rejected",
                 client.get(reviews + "?sort=new"), 400, "INVALID_PARAMETER")
    report.error("PARAM-06", "a missing book has no review list",
                 client.get("/api/books/4294967295/reviews"), 404, "BOOK_NOT_FOUND")

    # --- create, overwrite, aggregate ----------------------------------
    response = client.post(reviews, json={"rating": 5, "content": "  first  "})
    body = response.get_json()
    review_a = body.get("review", {})
    report.equal("POST-01", "first review returns 201", response.status_code, 201)
    report.equal("POST-02", "content is trimmed", review_a.get("content"), "first")
    report.equal("POST-03", "rating is stored as given", review_a.get("rating"), 5)
    report.equal("POST-04", "review carries the author's username",
                 review_a.get("username"), "r4check_a")
    report.check("POST-05", "created_at is UTC with a Z suffix",
                 str(review_a.get("created_at", "")).endswith("Z"), review_a.get("created_at"))
    report.check("POST-06", "updated_at is UTC with a Z suffix",
                 str(review_a.get("updated_at", "")).endswith("Z"), review_a.get("updated_at"))
    report.equal("POST-07", "book_rating.review_count is 1",
                 body.get("book_rating", {}).get("review_count"), 1)
    report.equal("POST-08", "book_rating.avg_rating is 5.0",
                 body.get("book_rating", {}).get("avg_rating"), 5.0)
    report.check("POST-09", "the response hides the email",
                 "email" not in review_a, review_a.keys())
    review_a_id = review_a.get("review_id")
    review_a_created = review_a.get("created_at")

    response = client.post(reviews, json={"rating": 3})
    body = response.get_json()
    report.equal("POST-10", "a second post overwrites and returns 200",
                 response.status_code, 200)
    report.equal("POST-11", "the review_id is kept",
                 body.get("review", {}).get("review_id"), review_a_id)
    report.equal("POST-12", "omitted content is stored as null",
                 body.get("review", {}).get("content"), None)
    report.equal("POST-13", "review_count stays 1",
                 body.get("book_rating", {}).get("review_count"), 1)
    report.equal("POST-14", "avg_rating follows the new value",
                 body.get("book_rating", {}).get("avg_rating"), 3.0)

    # --- public list ----------------------------------------------------
    listing = client.get(reviews).get_json()
    report.equal("LIST-01", "the list holds one review", listing.get("total"), 1)
    report.equal("LIST-02", "paging metadata is echoed", listing.get("page_size"), 20)
    report.check("LIST-03", "items carry the username and no email",
                 bool(listing["items"]) and "email" not in listing["items"][0],
                 listing.get("items"))
    report.equal("LIST-04", "a page past the end is empty",
                 client.get(reviews + "?page=2").get_json().get("items"), [])

    # --- ownership ------------------------------------------------------
    as_user(client, b)
    report.error("OWN-01", "editing someone else's review is 403",
                 client.put(f"/api/reviews/{review_a_id}", json={"rating": 1}),
                 403, "FORBIDDEN")
    report.error("OWN-02", "deleting someone else's review is 403",
                 client.delete(f"/api/reviews/{review_a_id}"), 403, "FORBIDDEN")
    report.error("OWN-03", "editing a missing review is 404",
                 client.put("/api/reviews/4294967295", json={"rating": 1}),
                 404, "REVIEW_NOT_FOUND")
    report.error("OWN-04", "deleting a missing review is 404",
                 client.delete("/api/reviews/4294967295"), 404, "REVIEW_NOT_FOUND")

    # --- PUT ------------------------------------------------------------
    as_user(client, a)
    response = client.put(f"/api/reviews/{review_a_id}", json={"rating": 4, "content": "edit"})
    body = response.get_json()
    report.equal("PUT-01", "own review update returns 200", response.status_code, 200)
    report.equal("PUT-02", "created_at is preserved",
                 body.get("review", {}).get("created_at"), review_a_created)
    report.equal("PUT-03", "rating is updated", body.get("review", {}).get("rating"), 4)
    report.equal("PUT-04", "content is updated", body.get("review", {}).get("content"), "edit")
    report.equal("PUT-05", "the aggregate follows",
                 body.get("book_rating", {}).get("avg_rating"), 4.0)
    report.error("PUT-06", "PUT validates its body",
                 client.put(f"/api/reviews/{review_a_id}", json={"rating": 9}),
                 400, "INVALID_PARAMETER")

    # --- two reviews, then my reviews ----------------------------------
    as_user(client, b)
    response = client.post(reviews, json={"rating": 2})
    report.equal("AGG-01", "a second reader creates a second review",
                 response.status_code, 201)
    body = response.get_json()
    report.equal("AGG-02", "review_count becomes 2",
                 body.get("book_rating", {}).get("review_count"), 2)
    report.equal("AGG-03", "avg_rating is the mean of both",
                 body.get("book_rating", {}).get("avg_rating"), 3.0)
    listing = client.get(reviews).get_json()
    report.equal("AGG-04", "the list shows both", listing.get("total"), 2)
    report.equal("AGG-05", "newest review first",
                 listing["items"][0]["review_id"], body["review"]["review_id"])

    mine = client.get("/api/me/reviews").get_json()
    report.equal("MINE-01", "my reviews only lists my own", mine.get("total"), 1)
    item = mine["items"][0]
    report.equal("MINE-02", "each item embeds its book",
                 item.get("book", {}).get("book_id"), book_a)
    report.equal("MINE-03", "the embedded book is a BookSummary",
                 sorted(item.get("book", {})), sorted([
                     "book_id", "title", "isbn", "publisher_id", "publisher_name",
                     "publish_year", "cover_url", "avg_rating", "review_count"]))
    report.equal("MINE-04", "the book carries its publisher name",
                 item["book"].get("publisher_name"), PUBLISHER)
    report.equal("MINE-05", "a page past the end is empty",
                 client.get("/api/me/reviews?page=2").get_json().get("items"), [])
    report.error("MINE-06", "unknown parameters are rejected",
                 client.get("/api/me/reviews?status=read"), 400, "INVALID_PARAMETER")

    # --- delete ---------------------------------------------------------
    as_user(client, a)
    response = client.delete(f"/api/reviews/{review_a_id}")
    body = response.get_json()
    report.equal("DEL-01", "deleting my review returns 200", response.status_code, 200)
    report.equal("DEL-02", "the response names the deleted review",
                 body.get("deleted_review_id"), review_a_id)
    report.equal("DEL-03", "review_count drops to 1",
                 body.get("book_rating", {}).get("review_count"), 1)
    report.equal("DEL-04", "avg_rating falls back to the remaining review",
                 body.get("book_rating", {}).get("avg_rating"), 2.0)
    report.error("DEL-05", "deleting it twice is 404",
                 client.delete(f"/api/reviews/{review_a_id}"), 404, "REVIEW_NOT_FOUND")

    # --- reading status -------------------------------------------------
    report.equal("READ-01", "an unmarked book reports null status",
                 client.get(status_path).get_json(),
                 {"book_id": book_a, "status": None, "updated_at": None})
    response = client.put(status_path, json={"status": "want"})
    body = response.get_json()
    report.equal("READ-02", "setting a status returns 200", response.status_code, 200)
    report.equal("READ-03", "the status is echoed", body.get("status"), "want")
    report.check("READ-04", "updated_at is UTC with a Z suffix",
                 str(body.get("updated_at", "")).endswith("Z"), body.get("updated_at"))
    first_stamp = body.get("updated_at")
    again = client.put(status_path, json={"status": "want"}).get_json()
    report.equal("READ-05", "re-setting the same status does not bump updated_at",
                 again.get("updated_at"), first_stamp)
    changed = client.put(status_path, json={"status": "reading"}).get_json()
    report.equal("READ-06", "a different status overwrites", changed.get("status"), "reading")
    report.error("READ-07", "an unknown status is rejected",
                 client.put(status_path, json={"status": "finished"}),
                 400, "INVALID_PARAMETER")
    report.error("READ-08", "status is required",
                 client.put(status_path, json={}), 400, "INVALID_PARAMETER")
    report.error("READ-09", "unknown fields are rejected",
                 client.put(status_path, json={"status": "read", "x": 1}),
                 400, "INVALID_PARAMETER")
    report.error("READ-10", "a missing book is 404",
                 client.put("/api/books/4294967295/reading-status", json={"status": "read"}),
                 404, "BOOK_NOT_FOUND")
    report.error("READ-11", "a missing book has no status",
                 client.get("/api/books/4294967295/reading-status"), 404, "BOOK_NOT_FOUND")
    client.put(f"/api/books/{book_b}/reading-status", json={"status": "read"})

    shelf = client.get("/api/me/shelf").get_json()
    report.equal("SHELF-01", "the shelf holds both marked books", shelf.get("total"), 2)
    entry = shelf["items"][0]
    report.equal("SHELF-02", "an entry is book + status + updated_at",
                 sorted(entry), ["book", "status", "updated_at"])
    report.equal("SHELF-03", "the entry embeds a BookSummary",
                 sorted(entry["book"]), sorted([
                     "book_id", "title", "isbn", "publisher_id", "publisher_name",
                     "publish_year", "cover_url", "avg_rating", "review_count"]))
    report.equal("SHELF-04", "filtering by status narrows the shelf",
                 client.get("/api/me/shelf?status=read").get_json().get("total"), 1)
    report.equal("SHELF-05", "the filter is reflected in the items",
                 client.get("/api/me/shelf?status=want").get_json().get("total"), 0)
    report.error("SHELF-06", "an unknown status filter is rejected",
                 client.get("/api/me/shelf?status=finished"), 400, "INVALID_PARAMETER")
    report.error("SHELF-07", "unknown parameters are rejected",
                 client.get("/api/me/shelf?sort=new"), 400, "INVALID_PARAMETER")

    response = client.delete(status_path)
    body = response.get_json()
    report.equal("SHELF-08", "removing a marking returns 200", response.status_code, 200)
    report.equal("SHELF-09", "the removed status is reported as null",
                 body.get("status"), None)
    report.equal("SHELF-10", "removing it twice is still 200",
                 client.delete(status_path).status_code, 200)
    report.equal("SHELF-11", "the shelf shrinks to one book",
                 client.get("/api/me/shelf").get_json().get("total"), 1)

    # --- stored aggregates equal the reviews table ----------------------
    for book_id in (book_a, book_b):
        stored = stored_aggregate(book_id)
        truth = true_aggregate(book_id)
        report.check(f"AGG-{book_id}",
                     f"stored aggregate equals the truth for book {book_id}",
                     float(stored["avg_rating"]) == float(truth["avg_rating"])
                     and int(stored["review_count"]) == int(truth["review_count"]),
                     f"stored {stored} vs truth {truth}")


def main():
    parser = argparse.ArgumentParser(description="R4 endpoint contract checks")
    parser.add_argument("--keep", action="store_true", help="leave the fixture rows behind")
    args = parser.parse_args()

    app = create_app({"TESTING": True})
    client = app.test_client()
    report = Report()

    ids = seed()
    try:
        run(report, client, ids)
    except Exception:
        report.check("RUN", "the check script itself completed", False, traceback.format_exc())
    finally:
        if not args.keep:
            cleanup(ids)

    for record in report.records:
        line = f"  [{record['status']}] {record['id']:<9} {record['title']}"
        if record["detail"]:
            line += f"\n         {record['detail']}"
        print(line)
    failed = report.failed
    print(f"\n{len(report.records) - len(failed)}/{len(report.records)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
