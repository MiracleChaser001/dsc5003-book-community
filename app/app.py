"""Flask entry point.

Minimal scaffold: only /api/health exists right now.
R3 extends this file with the catalog endpoints (books, tags, authors,
publishers) and registers the blueprints that R4 writes in reviews.py
and reading.py. See docs/api-contract.md for the full contract.
"""

import os

import pymysql
from dotenv import load_dotenv
from flask import Flask, jsonify

load_dotenv()


def db_settings():
    """Connection settings for the app account (never root)."""
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "book_user"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "book_community"),
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
    }


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-only-not-for-production")
    app.config["DB"] = db_settings()

    @app.get("/api/health")
    def health():
        """Returns 200 when Flask and MySQL are both reachable, 503 otherwise.

        The object count proves the schema is loaded, which makes this a
        one-second smoke test during development and a clean first frame
        for the video demonstration.
        """
        cfg = app.config["DB"]
        try:
            conn = pymysql.connect(**cfg)
        except pymysql.MySQLError as exc:
            return (
                jsonify({"status": "degraded", "database": {"connected": False, "error": str(exc)}}),
                503,
            )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) AS n FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = %s",
                    (cfg["database"],),
                )
                objects = cur.fetchone()["n"]
        finally:
            conn.close()
        return jsonify({"status": "ok", "database": {"connected": True, "objects": objects}})

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
