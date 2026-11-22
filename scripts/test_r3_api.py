"""R3 live-HTTP regression checks; creates and removes its own test users.

Run from the project virtual environment: python scripts/test_r3_api.py
The script starts a separate local Flask server on an available port, uses
the project's .env/MySQL data, and writes a credential-free JSON report.
It does not rebuild the database or change application/handoff files.
"""

import argparse
import base64
import json
import os
import socket
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener


class Client:
    def __init__(self, base):
        self.base = base
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies))

    def call(self, path, method="GET", body=None, status=200, code=None,
             raw=None, content_type="application/json", headers=None):
        data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
        request = Request(self.base + path, data=data, method=method, headers=headers or {})
        if data is not None:
            request.add_header("Content-Type", content_type)
        try:
            response = self.opener.open(request, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            if response.status != status:
                raise AssertionError(f"Expected HTTP {status}; received {response.status}")
            if response.headers.get_content_type() != "application/json":
                raise AssertionError("Response is not JSON")
            result = json.load(response)
            if code is not None:
                if result.get("error", {}).get("code") != code:
                    raise AssertionError("Unexpected error code")
                if not isinstance(result["error"].get("message"), str):
                    raise AssertionError("Error message is missing")
            return result, response.headers


def require(condition, message="Response does not match the test expectation"):
    if not condition:
        raise AssertionError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--report", type=Path, help="Default: scripts/out/r3-test-report.json")
    args = parser.parse_args()
    root = args.project_root.resolve()
    report_path = (args.report or root / "scripts/out/r3-test-report.json").resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(root))
    from app.db import get_connection
    from werkzeug.security import check_password_hash

    records, owned, server = [], [], None
    token = uuid.uuid4().hex[:16]
    username, password = "r3test_" + token, "R3TestPass123!"
    email = username + "@example.com"
    started = datetime.now(timezone.utc).isoformat()

    def read(sql, values=()):
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute(sql, values)
                return list(cursor.fetchall())
        finally:
            conn.close()

    def delete_owned(name, address):
        conn = get_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM users WHERE username = %s AND email = %s", (name, address))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def case(case_id, title, operation):
        try:
            operation()
            records.append({"id": case_id, "title": title, "status": "PASS"})
            print(f"PASS {case_id} {title}")
        except Exception as error:
            # Never include HTTP bodies, passwords, cookies, hashes or raw SQL
            # exceptions in reports. Controlled assertion messages are safe.
            detail = str(error) if isinstance(error, AssertionError) else type(error).__name__
            records.append({"id": case_id, "title": title, "status": "FAIL", "detail": detail})
            print(f"FAIL {case_id} {title}: {detail}")

    try:
        rows = read("SELECT DATABASE() AS db_name, @@session.time_zone AS time_zone")
        require(rows[0]["time_zone"] == "+00:00", "Database session must use UTC")
        total = read("SELECT COUNT(*) AS total FROM books")[0]["total"]
        require(total > 0, "Import the catalog before running R3 checks")
        sample = read("SELECT book_id, title, publish_year FROM books ORDER BY book_id DESC LIMIT 1")[0]

        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        base = f"http://127.0.0.1:{port}/api"
        client, anonymous = Client(base), Client(base)
        server_log = report_path.with_name(report_path.stem + "-server.log")
        with server_log.open("w", encoding="utf-8") as log:
            options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
            server = subprocess.Popen(
                [sys.executable, "-B", "-m", "flask", "--app", "app.app", "run", "--host", "127.0.0.1", "--port", str(port)],
                cwd=root, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", FLASK_DEBUG="0"),
                stdout=log, stderr=subprocess.STDOUT, **options,
            )
            deadline = time.monotonic() + 15
            while True:
                try:
                    client.call("/health")
                    break
                except URLError:
                    if server.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError("Temporary Flask service failed to start; inspect the server log")
                    time.sleep(0.1)

        case("ENV-01", "health", lambda: require(client.call("/health")[0] == {"status": "ok"}))
        case("ENV-02", "database UTC and imported data", lambda: require(rows[0]["time_zone"] == "+00:00" and total > 0))
        case("AUTH-01", "anonymous session", lambda: require(anonymous.call("/auth/session")[0] == {"authenticated": False, "user_id": None}))
        case("AUTH-02", "anonymous protected route", lambda: anonymous.call("/me", status=401, code="AUTH_REQUIRED"))

        def register_flow():
            owned.append((username, email))
            user, _ = client.call("/auth/register", "POST", {"username": " " + username + " ", "email": " " + email.upper() + " ", "password": password}, 201)
            require(set(user) == {"user_id", "username", "email", "created_at"})
            require(user["username"] == username and user["email"] == email and user["created_at"].endswith("Z"))
            require(client.call("/auth/session")[0]["authenticated"] is False)
            client.call("/me", status=401, code="AUTH_REQUIRED")
        case("AUTH-03", "registration normalization and no auto-login", register_flow)

        def hash_check():
            stored = read("SELECT password_hash FROM users WHERE username = %s AND email = %s", (username, email))
            require(len(stored) == 1)
            require(stored[0]["password_hash"] != password and check_password_hash(stored[0]["password_hash"], password))
        case("AUTH-04", "password hash in database", hash_check)

        for identity, payload, expected_code in [
            ("AUTH-05", {"username": username.upper(), "email": "different_" + email, "password": password}, "USERNAME_EXISTS"),
            ("AUTH-06", {"username": "other_" + token, "email": email.upper(), "password": password}, "EMAIL_EXISTS"),
            ("AUTH-07", {"username": username.upper(), "email": email.upper(), "password": password}, "USERNAME_EXISTS"),
        ]:
            case(identity, "unique conflict " + expected_code, lambda p=payload, c=expected_code: client.call("/auth/register", "POST", p, 409, c))

        valid = {"username": username, "email": email, "password": password}
        invalid = [
            ("username", ""), ("username", " " * 3), ("username", "x" * 51), ("username", "bad\nname"), ("username", True),
            ("email", "missing-at"), ("email", "@example.com"), ("email", "a@"), ("email", "a@@example.com"),
            ("email", "a b@example.com"), ("email", "x" * 256), ("email", None),
            ("password", "x" * 7), ("password", " " * 8), ("password", "x" * 129), ("password", True),
        ]
        for index, (field, value) in enumerate(invalid, 1):
            case(f"REG-{index:02}", "invalid registration " + field, lambda f=field, v=value: client.call("/auth/register", "POST", {**valid, f: v}, 400, "INVALID_PARAMETER"))
        for index, field in enumerate(valid, 17):
            case(f"REG-{index:02}", "missing registration " + field, lambda f=field: client.call("/auth/register", "POST", {k: v for k, v in valid.items() if k != f}, 400, "INVALID_PARAMETER"))
        case("REG-20", "unknown registration field", lambda: client.call("/auth/register", "POST", {**valid, "user_id": 99}, 400, "INVALID_PARAMETER"))

        def boundary_registration():
            for count, name, address in [
                (8, ("boundary_" + token).ljust(50, "x"), ("mail_" + token).ljust(243, "x") + "@example.com"),
                (128, "maxpass_" + token, "maxpass_" + token + "@example.com"),
            ]:
                owned.append((name, address))
                client.call("/auth/register", "POST", {"username": name, "email": address, "password": "P" * count}, 201)
                Client(base).call("/auth/login", "POST", {"username": name, "password": "P" * count})
        case("AUTH-08", "valid username/email/password boundaries", boundary_registration)

        case("AUTH-09", "wrong password", lambda: client.call("/auth/login", "POST", {"username": username, "password": "wrong-password"}, 401, "INVALID_CREDENTIALS"))
        case("AUTH-10", "nonexistent username", lambda: client.call("/auth/login", "POST", {"username": "missing_" + token, "password": password}, 401, "INVALID_CREDENTIALS"))
        case("AUTH-11", "login SQL injection input", lambda: client.call("/auth/login", "POST", {"username": "' OR 1=1 --", "password": password}, 401, "INVALID_CREDENTIALS"))

        def login_flow():
            user, headers = client.call("/auth/login", "POST", {"username": " " + username.upper() + " ", "password": password})
            require(user["username"] == username and "password_hash" not in user)
            require("HttpOnly" in headers.get("Set-Cookie", "") and "SameSite=Lax" in headers.get("Set-Cookie", ""))
            state = client.call("/auth/session")[0]
            require(state == {"authenticated": True, "user_id": user["user_id"]})
            require(client.call("/me")[0] == user)
            anonymous.call("/me", status=401, code="AUTH_REQUIRED")
            cookie = next(c.value for c in client.cookies if c.name == "session")
            payload = cookie.split(".")[0]
            require(bool(payload), "Unexpected compressed session; inspect identity payload manually")
            data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            require(data == {"user_id": user["user_id"]}, "Session must contain identity only")
        case("AUTH-12", "login, cookie flags, identity payload, me and isolation", login_flow)
        case("AUTH-13", "protected query validation", lambda: client.call("/me?user_id=99", status=400, code="INVALID_PARAMETER"))

        def tampered_cookie():
            cookie = next(c.value for c in client.cookies if c.name == "session")
            Client(base).call("/me", status=401, code="AUTH_REQUIRED", headers={"Cookie": "session=" + cookie + "tampered"})
        case("AUTH-14", "tampered cookie", tampered_cookie)

        def password_spaces():
            name, address = "spaces_" + token, "spaces_" + token + "@example.com"
            owned.append((name, address))
            client.call("/auth/register", "POST", {"username": name, "email": address, "password": " " + password + " "}, 201)
            browser = Client(base)
            browser.call("/auth/login", "POST", {"username": name, "password": password}, 401, "INVALID_CREDENTIALS")
            browser.call("/auth/login", "POST", {"username": name, "password": " " + password + " "})
            delete_owned(name, address)
            browser.call("/me", status=401, code="AUTH_REQUIRED")
            require(browser.call("/auth/session")[0] == {"authenticated": False, "user_id": None})
        case("AUTH-15", "password spaces and deleted-user session", password_spaces)

        case("HTTP-01", "wrong JSON media type", lambda: client.call("/auth/login", "POST", raw=b"{}", content_type="text/plain", status=415, code="UNSUPPORTED_MEDIA_TYPE"))
        case("HTTP-02", "malformed JSON", lambda: client.call("/auth/login", "POST", raw=b"{", status=400, code="INVALID_JSON"))
        case("HTTP-03", "JSON array", lambda: client.call("/auth/register", "POST", body=[], status=400, code="INVALID_JSON"))
        case("HTTP-04", "foreign write origin", lambda: client.call("/auth/logout", "POST", status=403, code="ORIGIN_NOT_ALLOWED", headers={"Origin": "https://untrusted.example"}))
        case("HTTP-05", "unknown route", lambda: client.call("/not-exist", status=404, code="NOT_FOUND"))

        def method_error():
            _, headers = client.call("/health", "POST", status=405, code="METHOD_NOT_ALLOWED")
            require("GET" in headers.get("Allow", ""))
        case("HTTP-06", "wrong method and Allow header", method_error)
        case("HTTP-07", "duplicate query", lambda: client.call("/books?q=a&q=b", status=400, code="INVALID_PARAMETER"))
        case("HTTP-08", "health unknown query", lambda: client.call("/health?extra=1", status=400, code="INVALID_PARAMETER"))

        def list_and_pages():
            first = anonymous.call("/books?page_size=3")[0]
            require(first["total"] == total and first["page"] == 1 and first["page_size"] == 3)
            expected = read("SELECT book_id FROM books ORDER BY book_id DESC LIMIT 3")
            require([v["book_id"] for v in first["items"]] == [v["book_id"] for v in expected])
            require(all(isinstance(v["avg_rating"], (int, float)) and (v["isbn"] is None or isinstance(v["isbn"], str)) for v in first["items"]))
            second = anonymous.call("/books?page=2&page_size=3")[0]
            expected = read("SELECT book_id FROM books ORDER BY book_id DESC LIMIT 3 OFFSET 3")
            require([v["book_id"] for v in second["items"]] == [v["book_id"] for v in expected])
        case("BOOK-01", "anonymous list, DB count, paging and field types", list_and_pages)

        def search():
            keyword = sample["title"].strip()[:20]
            result = anonymous.call("/books?" + urlencode({"q": " " + keyword + " ", "page_size": 100}))[0]
            expected = read("SELECT COUNT(*) AS total FROM books WHERE LOCATE(%s,title)>0", (keyword,))[0]["total"]
            require(result["total"] == expected and expected > 0)
        case("BOOK-02", "trimmed substring search matches DB", search)
        for index, keyword in enumerate(("%", "_", "\\", "!", "' OR 1=1 --"), 3):
            def literal(value=keyword):
                actual = anonymous.call("/books?" + urlencode({"q": value, "page_size": 1}))[0]["total"]
                expected = read("SELECT COUNT(*) AS total FROM books WHERE LOCATE(%s,title)>0", (value,))[0]["total"]
                require(actual == expected)
            case(f"BOOK-{index:02}", "literal search character " + str(index - 2), literal)
        case("BOOK-08", "empty search keyword", lambda: require(anonymous.call("/books?q=%20%20")[0]["total"] == total))
        case("BOOK-09", "no search results", lambda: require(anonymous.call("/books?q=nomatch_" + uuid.uuid4().hex)[0] == {"items": [], "total": 0, "page": 1, "page_size": 20}))
        case("BOOK-10", "page beyond end", lambda: require(anonymous.call("/books?page=999999999999999999999999")[0]["items"] == []))

        def year_filter():
            year = read("SELECT publish_year FROM books WHERE publish_year IS NOT NULL LIMIT 1")[0]["publish_year"]
            actual = anonymous.call("/books?" + urlencode({"year": year, "page_size": 100}))[0]
            expected = read("SELECT COUNT(*) AS total FROM books WHERE publish_year=%s", (year,))[0]["total"]
            require(actual["total"] == expected and all(v["publish_year"] == year for v in actual["items"]))
            result = anonymous.call("/books?" + urlencode({"q": sample["title"].strip()[:20], "year": year}))[0]
            expected = read("SELECT COUNT(*) AS total FROM books WHERE LOCATE(%s,title)>0 AND publish_year=%s", (sample["title"].strip()[:20], year))[0]["total"]
            require(result["total"] == expected)
        case("BOOK-11", "year and combined AND filters", year_filter)

        for index, (sort, order) in enumerate([
            ("rating_desc", "avg_rating DESC,review_count DESC,book_id DESC"),
            ("year_desc", "publish_year DESC,book_id DESC"),
            ("title_asc", "title ASC,book_id ASC"),
        ], 12):
            def sorting(value=sort, sql_order=order):
                actual = anonymous.call("/books?sort=" + value + "&page_size=20")[0]
                expected = read("SELECT book_id FROM books ORDER BY " + sql_order + " LIMIT 20")
                require([v["book_id"] for v in actual["items"]] == [v["book_id"] for v in expected])
            case(f"BOOK-{index:02}", "sort " + sort, sorting)

        def detail():
            actual = anonymous.call("/books/" + str(sample["book_id"]))[0]
            require(actual["book_id"] == sample["book_id"])
            expected = read("SELECT a.author_id,a.name,ba.author_order FROM book_authors ba JOIN authors a ON a.author_id=ba.author_id WHERE ba.book_id=%s ORDER BY ba.author_order,a.author_id", (sample["book_id"],))
            require(actual["authors"] == expected)
            expected = read("SELECT t.tag_id,t.name FROM book_tags bt JOIN tags t ON t.tag_id=bt.tag_id WHERE bt.book_id=%s ORDER BY t.tag_id", (sample["book_id"],))
            require(actual["tags"] == expected)
            require("reviews" not in actual and "password_hash" not in actual)
        case("BOOK-15", "detail author/tag arrays match DB", detail)
        case("BOOK-16", "missing book", lambda: anonymous.call("/books/4294967295", status=404, code="BOOK_NOT_FOUND"))

        invalid_queries = ["page=0", "page=-1", "page=1.5", "page=", "page_size=0", "page_size=101", "page_size=", "year=1449", "year=2101", "year=", "sort=invalid", "sort=", "tag_id=1", "extra=1", "q=" + "x" * 256]
        for index, query in enumerate(invalid_queries, 1):
            case(f"PARAM-{index:02}", "reject " + query.split("=", 1)[0], lambda q=query: anonymous.call("/books?" + q, status=400, code="INVALID_PARAMETER"))
        for index, identity in enumerate(("0", "-1", "abc", "1.5", "4294967296"), 16):
            case(f"PARAM-{index:02}", "invalid detail ID", lambda value=identity: anonymous.call("/books/" + value, status=400, code="INVALID_PARAMETER"))
        case("PARAM-21", "detail rejects query", lambda: anonymous.call("/books/" + str(sample["book_id"]) + "?page=1", status=400, code="INVALID_PARAMETER"))

        for index, (kind, key) in enumerate((("tags", "tag_id"), ("authors", "author_id"), ("publishers", "publisher_id")), 1):
            def dictionary(table=kind, identity=key):
                actual = anonymous.call("/" + table + "?page_size=3")[0]
                expected = read(f"SELECT {identity},name FROM {table} ORDER BY name,{identity} LIMIT 3")
                require(actual["items"] == expected)
                require(actual["total"] == read(f"SELECT COUNT(*) AS total FROM {table}")[0]["total"])
                missing = anonymous.call("/" + table + "?q=nomatch_" + uuid.uuid4().hex)[0]
                require(missing["items"] == [] and missing["total"] == 0)
                anonymous.call("/" + table + "?q=a&q=b", status=400, code="INVALID_PARAMETER")
            case(f"DICT-{index:02}", "dictionary " + kind, dictionary)

        def logout_flow():
            require(client.call("/auth/logout", "POST")[0] == {"message": "Logged out"})
            client.call("/me", status=401, code="AUTH_REQUIRED")
            require(client.call("/auth/session")[0] == {"authenticated": False, "user_id": None})
            client.call("/auth/logout", "POST")
        case("AUTH-16", "logout, revocation and repeated logout", logout_flow)
    except Exception as error:
        records.append({"id": "SETUP", "title": "test prerequisites/server", "status": "FAIL", "detail": type(error).__name__})
        print("FAIL SETUP: " + type(error).__name__ + "; check MySQL, .env and server log")
    finally:
        cleanup_failed = []
        for name, address in owned:
            try:
                delete_owned(name, address)
                require(not read("SELECT user_id FROM users WHERE username=%s AND email=%s", (name, address)))
            except Exception:
                cleanup_failed.append({"username": name})
        records.append({"id": "CLEAN-01", "title": "remove only run-owned accounts", "status": "FAIL" if cleanup_failed else "PASS"})
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        failed = sum(row["status"] == "FAIL" for row in records)
        report = {"started_at": started, "finished_at": datetime.now(timezone.utc).isoformat(),
                  "passed": len(records) - failed, "failed": failed, "cleanup_attention": cleanup_failed,
                  "scope": "R3 live HTTP and local MySQL; manual checks remain in docs/r3-test-cases.md", "cases": records}
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nPASS={report['passed']} FAIL={failed}; report: {report_path}")
        if cleanup_failed:
            print("Cleanup needs attention; see cleanup_attention in report (no passwords stored).")
    return 1 if any(row["status"] == "FAIL" for row in records) else 0


if __name__ == "__main__":
    raise SystemExit(main())
