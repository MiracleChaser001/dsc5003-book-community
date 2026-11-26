"""Flask application factory and shared API error helpers.

Business modules export ``bp = Blueprint(...)`` with paths relative to /api,
for example /auth/login in auth.py and /books in books.py. They can import
APIError and get_json_object from this package without importing the app
instance. Database connections/transactions remain owned by business code.
"""

import os
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from flask import Blueprint, Flask, abort, jsonify, request, redirect, send_from_directory
from werkzeug.exceptions import BadRequest, HTTPException


# A production build of the frontend, when present, is served by this process,
# so one port is enough and no Node installation is needed at run time.
DIST_DIR = Path(__file__).resolve().parent.parent / "web" / "dist"


def _built_frontend():
    return DIST_DIR if (DIST_DIR / "index.html").is_file() else None


class APIError(Exception):
    """An intentional, client-safe error; never pass raw database errors here."""

    def __init__(self, code, message, status_code=400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def get_json_object():
    """Read a JSON object with the contract's 415/400 error semantics.

    Routes must authenticate before calling this helper for protected writes,
    then validate their own required/unknown fields and value ranges.
    """
    if not request.is_json:
        raise APIError("UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json", 415)
    try:
        value = request.get_json()
    except BadRequest:
        raise APIError("INVALID_JSON", "Request body must contain valid JSON") from None
    if not isinstance(value, dict):
        raise APIError("INVALID_JSON", "Request body must be a JSON object")
    return value


def _origin(value):
    """Return a comparable HTTP origin, rejecting malformed Origin headers."""
    try:
        parsed = urlsplit(value)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            return None
        port = parsed.port
        if port is None:
            port = 443 if parsed.scheme == "https" else 80
        return parsed.scheme, parsed.hostname.lower(), port
    except (ValueError, TypeError):
        return None


def create_app(test_config=None):
    """Create an independent application without opening a database connection.

    .env is loaded from the project root; existing environment variables win.
    FLASK_SECRET_KEY must be configured. Optional SESSION_COOKIE_SECURE accepts
    true/false (or 1/0), defaulting to false for local HTTP development. Set it
    to true when deploying over HTTPS. FRONTEND_ORIGIN optionally supplies the
    browser-facing origin when a development proxy changes the backend Host,
    e.g. http://localhost:5173. Otherwise request.host_url is used.

    test_config is an optional Flask configuration mapping, applied last.
    DB_* configuration remains consumed exclusively by app.db.get_connection.
    """
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False, encoding="utf-8")
    app = Flask(__name__, static_folder=None)
    secure_text = os.getenv("SESSION_COOKIE_SECURE", "false").strip().lower()
    if secure_text not in ("true", "false", "1", "0"):
        raise ValueError("SESSION_COOKIE_SECURE must be true, false, 1 or 0")
    app.config.from_mapping(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY"),
        DEBUG=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=secure_text in ("true", "1"),
        SESSION_COOKIE_PATH="/",
        FRONTEND_ORIGIN=os.getenv("FRONTEND_ORIGIN") or None,
    )
    if test_config is not None:
        app.config.update(test_config)

    secret = app.config["SECRET_KEY"]
    if (not isinstance(secret, str) or not secret.strip()
            or secret.strip() == "replace_with_a_random_secret"):
        raise ValueError("FLASK_SECRET_KEY must be set to a non-placeholder secret")
    frontend_origin = app.config["FRONTEND_ORIGIN"]
    if frontend_origin is not None and _origin(frontend_origin) is None:
        raise ValueError("FRONTEND_ORIGIN must be a valid http:// or https:// origin")

    @app.errorhandler(APIError)
    def handle_api_error(error):
        return jsonify(error={"code": error.code, "message": error.message}), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        errors = {
            400: ("INVALID_PARAMETER", "Invalid request parameters"),
            401: ("AUTH_REQUIRED", "Authentication required"),
            403: ("FORBIDDEN", "Operation not permitted"),
            404: ("NOT_FOUND", "Resource not found"),
            405: ("METHOD_NOT_ALLOWED", "Method not allowed"),
            415: ("UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json"),
            500: ("INTERNAL_ERROR", "Internal server error"),
        }
        code, message = errors.get(error.code, (error.name.upper().replace(" ", "_"), error.name))
        # Preserve status and protocol headers such as Allow on a 405 response.
        response = error.get_response()
        response.set_data(app.json.dumps({"error": {"code": code, "message": message}}))
        response.content_type = "application/json"
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled request error")
        return jsonify(error={"code": "INTERNAL_ERROR", "message": "Internal server error"}), 500

    @app.before_request
    def check_write_origin():
        # Do not override routing errors (e.g. 404/405) with an origin error.
        if request.routing_exception is not None:
            return None
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        supplied = request.headers.get("Origin")
        if supplied is not None:
            allowed = _origin(app.config["FRONTEND_ORIGIN"] or request.host_url)
            if _origin(supplied) is None or _origin(supplied) != allowed:
                raise APIError("ORIGIN_NOT_ALLOWED", "Request origin is not allowed", 403)
        return None

    @app.get("/")
    def index():
        built = _built_frontend()
        if built is not None:
            return send_from_directory(built, "index.html")
        return redirect("/api/health")

    @app.get("/<path:requested>")
    def built_frontend(requested):
        """Serve `web/dist` when the frontend was built, with SPA fallback.

        Without a build this route does not exist in practice: every unknown
        path still has to answer 404. `/api/...` is never handled here, so a
        wrong API path keeps returning the JSON error envelope.
        """
        built = _built_frontend()
        if built is None or requested == "api" or requested.startswith("api/"):
            abort(404)
        if (built / requested).is_file():
            return send_from_directory(built, requested)
        if "." in requested.rsplit("/", 1)[-1]:
            abort(404)
        return send_from_directory(built, "index.html")

    @app.get("/api/health")
    def health():
        if request.args:
            raise APIError("INVALID_PARAMETER", "This endpoint does not accept query parameters")
        return jsonify(status="ok")

    # Empty/missing modules are expected during staged implementation. Existing
    # modules are imported normally so missing dependencies and code errors fail
    # startup instead of silently hiding a broken feature.
    for name in ("auth", "books", "reviews", "reading"):
        module_name = f"{__name__}.{name}"
        if find_spec(module_name) is None:
            app.logger.info("Business module %s is not implemented yet", name)
            continue
        module = import_module(module_name)
        blueprint = getattr(module, "bp", None)
        if blueprint is None:
            app.logger.warning("Business module %s has no bp; its routes are not registered", name)
            continue
        if not isinstance(blueprint, Blueprint):
            raise TypeError(f"{module_name}.bp must be a Flask Blueprint")
        app.register_blueprint(blueprint, url_prefix="/api")

    return app
