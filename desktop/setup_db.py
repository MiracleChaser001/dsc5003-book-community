"""Prepare the database: schema, application account, and the dataset.

Every step is idempotent, so the launcher can call this on every start: the
schema only runs when a table is missing, the account password is reset to the
value in the local configuration file, and the import only runs when the
catalogue is empty.
"""

from __future__ import annotations

import importlib.util
import secrets
import sys
from pathlib import Path

DATABASE = "book_community"
SCHEMA_FILES = ("schema.sql", "indexes.sql", "views.sql")


def _mysql():
    import pymysql

    return pymysql


def _execute_script(connection, path: Path) -> None:
    pymysql = _mysql()
    with connection.cursor() as cursor:
        cursor.execute(
            path.read_text(encoding="utf-8"),
            args=None,
        )
        while cursor.nextset():
            pass
    connection.commit()


def _make_connection(port: int, user: str, password: str, database: str | None = None,
                     multi: bool = False):
    pymysql = _mysql()
    flags = pymysql.constants.CLIENT.MULTI_STATEMENTS if multi else 0
    return pymysql.connect(
        host="127.0.0.1",
        port=port,
        user=user,
        password=password,
        database=database,
        charset="utf8mb4",
        autocommit=not multi,
        client_flag=flags,
        connect_timeout=10,
    )


def _has_schema(connection) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = %s AND table_name = 'books'",
            (DATABASE,),
        )
        return cursor.fetchone()[0] == 1


def _count(connection, table: str) -> int:
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        return cursor.fetchone()[0]


def new_password() -> str:
    """A local-only password; kept in the folder, never hard-coded."""
    alphabet = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(24))


def prepare(port: int, sql_dir: Path, user: str, password: str, log=print) -> None:
    """Create the database, the nine tables and the application account."""
    admin = _make_connection(port, "root", "", multi=True)
    try:
        if not _has_schema(admin):
            log("creating the schema")
            for name in SCHEMA_FILES:
                _execute_script(admin, sql_dir / name)
            log(f"  {', '.join(SCHEMA_FILES)} applied")
        else:
            log("schema already present")

        with admin.cursor() as cursor:
            for host in ("localhost", "127.0.0.1"):
                cursor.execute(f"CREATE USER IF NOT EXISTS '{user}'@'{host}' IDENTIFIED BY %s",
                               (password,))
                cursor.execute(f"ALTER USER '{user}'@'{host}' IDENTIFIED BY %s", (password,))
                cursor.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {DATABASE}.* "
                               f"TO '{user}'@'{host}'")
            cursor.execute("FLUSH PRIVILEGES")
        admin.commit()
    finally:
        admin.close()


def catalogue_size(port: int) -> int:
    admin = _make_connection(port, "root", "", DATABASE)
    try:
        return _count(admin, "books")
    finally:
        admin.close()


def _load_importer(script: Path):
    spec = importlib.util.spec_from_file_location("book_community_import", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load the import script: {script}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["book_community_import"] = module
    spec.loader.exec_module(module)
    return module


def import_dataset(port: int, data_dir: Path, script: Path, scale: str = "S", log=print) -> None:
    """Load the CSV files that sit in data/raw next to the executable."""
    names = ("BX-Books.csv", "BX-Users.csv", "BX-Book-Ratings.csv")
    missing = [name for name in names if not (data_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(
            "the catalogue is empty and these files are missing from "
            f"{data_dir}: {', '.join(missing)}"
        )

    log(f"reading {data_dir}")
    importer = _load_importer(script)
    books, users, reviews, reading = importer.build(str(data_dir), scale)
    log(f"  {len(books):,} books, {len(users):,} users, "
        f"{len(reviews):,} reviews, {len(reading):,} shelf rows")

    connection = _make_connection(port, "root", "", DATABASE)
    try:
        with connection.cursor() as cursor:
            importer.write(cursor, books, users, reviews, reading)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    log("  import committed")


def verify(port: int, user: str, password: str) -> dict[str, int]:
    """Read the row counts through the account the application itself uses."""
    connection = _make_connection(port, user, password, DATABASE)
    try:
        return {table: _count(connection, table)
                for table in ("books", "users", "reviews", "reading_records")}
    finally:
        connection.close()
