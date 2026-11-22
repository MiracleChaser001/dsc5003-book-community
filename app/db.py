"""Shared MySQL connection factory for the R3 and R4 backend modules.

No database connection is opened at import time. Callers own the returned
connection: commit successful writes, roll back failed transactions, and
always close the connection in a finally block. Do not share connections
between requests or threads.
"""

import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor


def get_connection():
    """Return a new dictionary-cursor connection with autocommit disabled.

    Read .env from the project root, regardless of the working directory.
    Existing process environment variables take precedence. DB_PORT defaults
    to 3306; the other DB_* settings must be explicitly supplied. An explicitly
    empty DB_PASSWORD is allowed for a local account with no password.

    Invalid configuration raises ValueError before any network connection.
    PyMySQL errors propagate so the caller can handle/log them appropriately;
    API responses must not expose those raw errors or connection settings.
    """
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(dotenv_path=env_path, override=False, encoding="utf-8")

    settings = {}
    for key in ("DB_HOST", "DB_USER", "DB_NAME"):
        value = os.getenv(key)
        if value is None or not value.strip():
            raise ValueError(f"{key} must be set in the environment or project .env")
        settings[key] = value.strip()

    password = os.getenv("DB_PASSWORD")
    if password is None:
        raise ValueError("DB_PASSWORD must be explicitly set; an empty value is allowed")
    if password == "replace_with_your_local_mysql_password":
        raise ValueError("DB_PASSWORD must be replaced with the local account password")

    port_text = os.getenv("DB_PORT", "3306").strip()
    if not port_text.isascii() or not port_text.isdecimal():
        raise ValueError("DB_PORT must be an integer between 1 and 65535")
    port = int(port_text)
    if not 1 <= port <= 65535:
        raise ValueError("DB_PORT must be an integer between 1 and 65535")

    return pymysql.connect(
        host=settings["DB_HOST"],
        port=port,
        user=settings["DB_USER"],
        password=password,
        database=settings["DB_NAME"],
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=5,
        read_timeout=30,
        write_timeout=30,
        init_command="SET time_zone = '+00:00'",
    )



# --------------------------------------------------
# Database connection test
# --------------------------------------------------
#
# if __name__ == "__main__":
#     conn = None
#
#     try:
#         print("\nTesting MySQL database connection...")
#
#         conn = get_connection()
#
#         # Execute a simple query to verify the connection
#         with conn.cursor() as cursor:
#             cursor.execute("SELECT 1 AS connection_test")
#             result = cursor.fetchone()
#
#         print("\n[SUCCESS] Database connection successful!")
#         print(f"Test query result: {result}")
#
#     except Exception as exc:
#         print("\n[FAILED] Database connection failed!")
#         print(f"Error type: {type(exc).__name__}")
#         print(f"Error details: {exc}")
#
#         raise SystemExit(1)
#
#     finally:
#         if conn is not None:
#             conn.close()
#             print("\nDatabase connection closed.")
