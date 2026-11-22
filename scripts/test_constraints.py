"""Test the database constraints with data MySQL must reject.

Run right after db/data_insert.sql, because the cases rely on that demo data
(one user named alice, one book with a known ISBN, one existing shelf row).

    python scripts/test_constraints.py

Ported from R1's hand-in to PyMySQL, the driver the project already uses;
the seven cases and the expected error numbers are unchanged. Credentials
come from the project .env (DB_*), so no second copy of the password lives
in the repository.
"""

import os
import sys
from pathlib import Path

import pymysql
from pymysql.err import MySQLError

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv

    for _candidate in (ROOT / ".env", ROOT / "app" / ".env"):
        if _candidate.exists():
            load_dotenv(_candidate)
            break
except ImportError:
    pass

passed_tests = 0
failed_tests = 0


def connect():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_ADMIN_USER") or os.getenv("DB_USER", "root"),
        password=(os.getenv("DB_ADMIN_PASSWORD") if os.getenv("DB_ADMIN_USER")
                  else os.getenv("DB_PASSWORD", "")),
        database=os.getenv("DB_NAME", "book_community"),
        charset="utf8mb4",
        autocommit=False,
    )


def run_constraint_test(connection, name, sql, params, expected_error):
    """Verify that MySQL rejects invalid data with the expected error."""
    global passed_tests, failed_tests

    cursor = connection.cursor()
    try:
        cursor.execute(sql, params)
        print(f"[FAIL] {name}: Invalid data was accepted.")
        failed_tests += 1
    except MySQLError as error:
        errno = error.args[0] if error.args else None
        if errno == expected_error:
            print(f"[PASS] {name}: MySQL rejected invalid data.")
            print(f"       Error code: {errno}")
            passed_tests += 1
        else:
            print(f"[FAIL] {name}: Unexpected database error.")
            print(f"       Expected error code: {expected_error}")
            print(f"       Actual error code: {errno}")
            print(f"       Message: {error}")
            failed_tests += 1
    finally:
        # Every case must leave the demo data untouched.
        connection.rollback()
        cursor.close()


def check_demo_rows(connection):
    """Fail loudly when db/data_insert.sql has not been loaded.

    Three of the seven cases assert on rows that file creates (alice, ISBN
    9781449355739, the shelf row for user 1 / book 1). Without this guard
    they report "invalid data was accepted", which looks like a broken
    constraint instead of a database that was simply imported over.
    """
    probes = {
        "user 'alice'": "SELECT 1 FROM users WHERE username = 'alice'",
        "ISBN 9781449355739": "SELECT 1 FROM books WHERE isbn = '9781449355739'",
        "user 1": "SELECT 1 FROM users WHERE user_id = 1",
        "shelf row (user 1, book 1)":
            "SELECT 1 FROM reading_records WHERE user_id = 1 AND book_id = 1",
    }
    missing = []
    with connection.cursor() as cursor:
        for label, sql in probes.items():
            cursor.execute(sql)
            if cursor.fetchone() is None:
                missing.append(label)

    if missing:
        print("[ERROR] the demo rows this script asserts on are missing:")
        for label in missing:
            print(f"        - {label}")
        print("        load db/data_insert.sql first; import_data.py replaces it.")
        return False
    return True


def main():
    connection = None
    try:
        connection = connect()
        print("=" * 55)
        print("DATABASE CONSTRAINT TESTS")
        print("=" * 55)

        if not check_demo_rows(connection):
            return 2

        run_constraint_test(
            connection, "Unique username",
            "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
            ("alice", "constraint_test@example.com", "test_hash"), 1062,
        )
        run_constraint_test(
            connection, "Unique ISBN",
            "INSERT INTO books (title, isbn, publisher_id) VALUES (%s, %s, %s)",
            ("Duplicate ISBN Test", "9781449355739", 1), 1062,
        )
        run_constraint_test(
            connection, "Book publisher foreign key",
            "INSERT INTO books (title, publisher_id) VALUES (%s, %s)",
            ("Invalid Publisher Test", 4294967295), 1452,
        )
        run_constraint_test(
            connection, "Review rating CHECK",
            "INSERT INTO reviews (book_id, user_id, rating, content) VALUES (%s, %s, %s, %s)",
            (1, 3, 6, "Invalid rating"), 3819,
        )
        run_constraint_test(
            connection, "Publication year CHECK",
            "INSERT INTO books (title, publisher_id, publish_year) VALUES (%s, %s, %s)",
            ("Invalid Year Test", 1, 1400), 3819,
        )
        run_constraint_test(
            connection, "Reading status CHECK",
            "INSERT INTO reading_records (user_id, book_id, status) VALUES (%s, %s, %s)",
            (3, 1, "finished"), 3819,
        )
        run_constraint_test(
            connection, "Reading records composite primary key",
            "INSERT INTO reading_records (user_id, book_id, status) VALUES (%s, %s, %s)",
            (1, 1, "read"), 1062,
        )

        print("=" * 55)
        print("TEST SUMMARY")
        print("=" * 55)
        print(f"Passed: {passed_tests}")
        print(f"Failed: {failed_tests}")
        print(f"Total:  {passed_tests + failed_tests}")
        print("RESULT: ALL CONSTRAINT TESTS PASSED" if failed_tests == 0
              else "RESULT: SOME CONSTRAINT TESTS FAILED")
    except MySQLError as error:
        print(f"[ERROR] Database connection failed: {error}")
        return 1
    finally:
        if connection is not None:
            connection.close()
    return 0 if failed_tests == 0 and passed_tests else 1


if __name__ == "__main__":
    sys.exit(main())
