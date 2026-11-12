"""Flask entry point.

Minimal scaffold: only /api/health exists right now.
R3 extends this file with the catalog endpoints (books, tags, authors,
publishers) and registers the blueprints that R4 writes in reviews.py
and reading.py. See docs/api-contract.md for the full contract.
"""

import os

from dotenv import load_dotenv
from flask import Flask, jsonify

load_dotenv()


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "dev-only-not-for-production")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
