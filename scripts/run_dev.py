#!/usr/bin/env python
"""Start the API and the frontend together and open the application.

    python scripts/run_dev.py                 # both servers, then the browser
    python scripts/run_dev.py --no-browser    # keep the browser closed
    python scripts/run_dev.py --api-only      # backend on its own
    python scripts/run_dev.py --web-only      # frontend on its own

Both servers share this console. Ctrl+C stops them; a server that dies on its
own takes the other one down with it, so a half-running stack is never left
behind.

The database is checked before anything starts. MySQL is not launched from
here, because the port, the socket and the account are per machine: start it
the way you normally do and put the connection details in `.env`.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
API_URL = "http://127.0.0.1:5000"
WEB_URL = "http://localhost:5173"

IS_WINDOWS = os.name == "nt"


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #

def say(message: str) -> None:
    print(f"[run] {message}", flush=True)


def load_env() -> dict[str, str]:
    """Read the project .env, falling back to a minimal parser."""
    values: dict[str, str] = {}
    env_file = ROOT / ".env"
    if not env_file.exists():
        return values
    try:
        from dotenv import dotenv_values  # type: ignore

        values = {k: v for k, v in dotenv_values(env_file).items() if v is not None}
    except ImportError:
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip().strip("'\"")
    return values


def http_ok(url: str) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return 200 <= response.status < 400, response.read(400).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return False, f"HTTP {error.code}"
    except Exception as error:  # noqa: BLE001 - any failure means "not up yet"
        return False, type(error).__name__


def fetch_json(url: str) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def wait_for(url: str, label: str, seconds: int = 45) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        ok, _ = http_ok(url)
        if ok:
            return True
        time.sleep(0.4)
    say(f"{label} did not answer within {seconds}s: {url}")
    return False


def port_busy(port: int) -> bool:
    """True if something accepts connections, on IPv4 or on IPv6 localhost.

    Vite binds `localhost`, which on Windows can mean ::1 only, so a plain
    127.0.0.1 probe would miss a server that is already up.
    """
    import socket

    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as sock:
                sock.settimeout(0.4)
                if sock.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            continue
    return False


def check_database(env: dict[str, str]) -> bool:
    settings = {
        "host": env.get("DB_HOST", "127.0.0.1"),
        "port": int(env.get("DB_PORT", "3306")),
        "user": env.get("DB_USER", "book_user"),
        "password": env.get("DB_PASSWORD", ""),
        "database": env.get("DB_NAME", "book_community"),
    }
    label = f"{settings['user']}@{settings['host']}:{settings['port']}/{settings['database']}"
    try:
        import pymysql
    except ImportError:
        say("PyMySQL is missing — activate the virtual environment and run "
            "`pip install -r requirements.txt` first.")
        return False

    try:
        connection = pymysql.connect(charset="utf8mb4", connect_timeout=5, **settings)
    except Exception as error:  # noqa: BLE001
        first_line = str(error).splitlines()[0]
        say(f"cannot reach the database as {label}")
        say(f"  {first_line}")
        say("  start MySQL, and check DB_HOST / DB_PORT / DB_USER / DB_PASSWORD in .env")
        say("  the schema and the data have to be imported before the first run")
        return False

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM books")
            books = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM users")
            users = cursor.fetchone()[0]
    finally:
        connection.close()

    say(f"database ok — {books:,} books, {users:,} users")
    if books == 0:
        say("the tables are empty: run `python scripts/import_data.py --scale S` first")
    return True


# --------------------------------------------------------------------------- #
# processes
# --------------------------------------------------------------------------- #

def spawn(command, cwd: Path) -> subprocess.Popen:
    environment = os.environ.copy()
    environment["PYTHONUNBUFFERED"] = "1"
    return subprocess.Popen(
        command,
        cwd=str(cwd),
        env=environment,
        shell=isinstance(command, str),
    )


def stop(process: subprocess.Popen | None, name: str) -> None:
    if process is None or process.poll() is not None:
        return
    say(f"stopping {name}")
    if IS_WINDOWS:
        # npm.cmd spawns node; kill the whole tree, not just the wrapper
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()


def start_api() -> subprocess.Popen | None:
    if port_busy(5000):
        ok, _ = http_ok(f"{API_URL}/api/health")
        if ok:
            say("API already running on port 5000 — reusing it")
            return None
        say("port 5000 is taken by something else; free it and run again")
        sys.exit(1)

    say("starting the API on 5000")
    process = spawn([sys.executable, "-m", "app.app"], cwd=ROOT)
    if not wait_for(f"{API_URL}/api/health", "API", seconds=45):
        stop(process, "API")
        sys.exit(1)

    # /api/health only reports liveness, so ask a query that has to touch MySQL
    catalog = fetch_json(f"{API_URL}/api/books?page=1&page_size=1")
    if not catalog or "total" not in catalog:
        say("the API is up but cannot read the database — check .env and the schema")
        stop(process, "API")
        sys.exit(1)
    say(f"API ready — {catalog['total']:,} books in the catalog")
    return process


def start_web() -> subprocess.Popen | None:
    if port_busy(5173):
        ok, _ = http_ok(WEB_URL)
        if ok:
            say("frontend already running on port 5173 — reusing it")
            return None
        say("port 5173 is taken by something else; free it and run again")
        sys.exit(1)

    if shutil.which("npm") is None:
        say("npm was not found on PATH — install Node.js 18 or newer")
        sys.exit(1)

    if not (WEB / "node_modules").exists():
        say("installing frontend dependencies (first run only)")
        install = subprocess.run("npm install", cwd=str(WEB), shell=True)
        if install.returncode != 0:
            say("npm install failed")
            sys.exit(1)

    say("starting the frontend on 5173")
    process = spawn("npm run dev", cwd=WEB)
    if not wait_for(WEB_URL, "frontend", seconds=90):
        stop(process, "frontend")
        sys.exit(1)
    say("frontend ready")
    return process


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser")
    parser.add_argument("--skip-db-check", action="store_true", help="start without probing MySQL")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--api-only", action="store_true")
    group.add_argument("--web-only", action="store_true")
    args = parser.parse_args()

    env = load_env()
    if not (ROOT / ".env").exists():
        say("no .env in the project root — copy .env.example and fill it in")
        return 1

    if not args.web_only and not args.skip_db_check and not check_database(env):
        return 1

    api: subprocess.Popen | None = None
    web: subprocess.Popen | None = None
    try:
        if not args.web_only:
            api = start_api()
        if not args.api_only:
            web = start_web()

        print()
        say(f"open {WEB_URL}  (Ctrl+C stops everything)")
        print()
        if not args.no_browser and not args.api_only:
            webbrowser.open(WEB_URL)

        while True:
            if api is not None and api.poll() is not None:
                say(f"the API exited with code {api.returncode}")
                return 1
            if web is not None and web.poll() is not None:
                say(f"the frontend exited with code {web.returncode}")
                return 1
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        return 0
    finally:
        stop(web, "frontend")
        stop(api, "API")


if __name__ == "__main__":
    sys.exit(main())
