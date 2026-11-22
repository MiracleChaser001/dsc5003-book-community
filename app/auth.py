"""Session authentication and shared login protection.

The application factory mounts ``bp`` under /api. Future protected routes use
``@login_required`` and read ``g.current_user`` (a public User dictionary).
``get_current_user()`` returns that dictionary or None, cached per request.
No database connection is opened at module import time.
"""

import unicodedata
from datetime import timezone
from functools import wraps

from flask import Blueprint, g, jsonify, request, session
from pymysql.err import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from . import APIError, get_json_object
from .db import get_connection


bp = Blueprint("auth", __name__)
_PUBLIC_COLUMNS = "user_id, username, email, created_at"


def _invalid(message):
    raise APIError("INVALID_PARAMETER", message)


def _no_query_parameters():
    if request.args:
        _invalid("This endpoint does not accept query parameters")


def _credentials_fields(required):
    _no_query_parameters()
    data = get_json_object()
    if set(data) != set(required):
        _invalid("Request must contain exactly: " + ", ".join(required))
    return data


def _username(value):
    if not isinstance(value, str):
        _invalid("username must be a string")
    value = value.strip()
    if not 1 <= len(value) <= 50:
        _invalid("username must contain 1 to 50 characters")
    if any(unicodedata.category(char) == "Cc" for char in value):
        _invalid("username must not contain control characters")
    return value


def _email(value):
    if not isinstance(value, str):
        _invalid("email must be a string")
    value = value.strip().lower()
    if (not 3 <= len(value) <= 255 or value.count("@") != 1
            or any(char.isspace() or unicodedata.category(char) == "Cc" for char in value)):
        _invalid("email must contain one @ and no whitespace")
    local, domain = value.split("@")
    if not local or not domain:
        _invalid("email must contain a non-empty local part and domain")
    return value


def _password(value, registering=False):
    if not isinstance(value, str):
        _invalid("password must be a string")
    minimum = 8 if registering else 1
    if not minimum <= len(value) <= 128:
        _invalid(f"password must contain {minimum} to 128 characters")
    if registering and not value.strip():
        _invalid("password must not consist only of whitespace")
    # Deliberately do not strip or normalize passwords.
    return value


def _public_user(row):
    # db.py sets MySQL's session time zone to UTC; PyMySQL returns naive
    # datetimes for TIMESTAMP columns. Never expose password_hash here.
    created = row["created_at"]
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    created = created.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return {
        "user_id": row["user_id"],
        "username": row["username"],
        "email": row["email"],
        "created_at": created,
    }


def _read_user(where, parameters, include_password=False):
    """Read one user; where is supplied only by this module's fixed SQL."""
    columns = _PUBLIC_COLUMNS + (", password_hash" if include_password else "")
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f"SELECT {columns} FROM users WHERE {where} LIMIT 1", parameters)
            return cursor.fetchone()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_current_user():
    """Return the existing session user, or None; query at most once per request."""
    if "current_user" in g:
        return g.current_user
    g.current_user = None
    user_id = session.get("user_id")
    if type(user_id) is not int or not 1 <= user_id <= 4294967295:
        if "user_id" in session:
            session.clear()
        return None
    row = _read_user("user_id = %s", (user_id,))
    if row is None:
        session.clear()
        return None
    g.current_user = _public_user(row)
    return g.current_user


def login_required(view):
    """Reject anonymous/expired/deleted users with the contract's JSON 401.

    Apply below the Blueprint route decorator. Authentication runs before
    query/body validation inside the protected view.
    """
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            raise APIError("AUTH_REQUIRED", "Authentication required", 401)
        return view(*args, **kwargs)
    return wrapped


def _raise_unique_conflict(cursor, username, email):
    # Use the actual MySQL collation for uniqueness and username precedence.
    cursor.execute("SELECT user_id FROM users WHERE username = %s LIMIT 1", (username,))
    if cursor.fetchone() is not None:
        raise APIError("USERNAME_EXISTS", "Username already exists", 409)
    cursor.execute("SELECT user_id FROM users WHERE email = %s LIMIT 1", (email,))
    if cursor.fetchone() is not None:
        raise APIError("EMAIL_EXISTS", "Email already exists", 409)


def _create_user(username, email, password):
    password_hash = generate_password_hash(password)
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            _raise_unique_conflict(cursor, username, email)
            cursor.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, email, password_hash),
            )
            cursor.execute(
                f"SELECT {_PUBLIC_COLUMNS} FROM users WHERE user_id = %s",
                (cursor.lastrowid,),
            )
            user = _public_user(cursor.fetchone())
        conn.commit()
        return user
    except IntegrityError as error:
        conn.rollback()
        if error.args and error.args[0] == 1062:
            # A concurrent registration can win after our pre-check. Rollback
            # first to discard the old read snapshot, then classify the conflict.
            with conn.cursor() as cursor:
                _raise_unique_conflict(cursor, username, email)
        raise
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@bp.post("/auth/register")
def register():
    data = _credentials_fields(("username", "email", "password"))
    username = _username(data["username"])
    email = _email(data["email"])
    password = _password(data["password"], registering=True)
    # Registration never signs the browser into the newly created account.
    return jsonify(_create_user(username, email, password)), 201


@bp.post("/auth/login")
def login():
    data = _credentials_fields(("username", "password"))
    username = _username(data["username"])
    password = _password(data["password"])
    row = _read_user("username = %s", (username,), include_password=True)
    valid = False
    if row is not None:
        try:
            valid = check_password_hash(row["password_hash"], password)
        except (ValueError, TypeError, OverflowError):
            # Imported demo placeholders/unsupported hashes are not passwords.
            valid = False
    if not valid:
        raise APIError("INVALID_CREDENTIALS", "Invalid username or password", 401)
    user = _public_user(row)
    session.clear()
    session["user_id"] = user["user_id"]
    g.current_user = user
    return jsonify(user)


@bp.get("/auth/session")
def session_status():
    _no_query_parameters()
    user = get_current_user()
    return jsonify(authenticated=user is not None, user_id=user["user_id"] if user else None)


@bp.get("/me")
@login_required
def me():
    _no_query_parameters()
    return jsonify(g.current_user)


@bp.post("/auth/logout")
def logout():
    _no_query_parameters()
    session.clear()
    g.current_user = None
    return jsonify(message="Logged out")
