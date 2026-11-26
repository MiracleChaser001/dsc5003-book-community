"""Entry point of the portable build: double-click and the system comes up.

The folder holding the executable is the whole installation:

    BookCommunity.exe        this program
    _internal\\               bundled Python, Flask, PyMySQL and the frontend
    runtime\\mysql\\          the database server
    runtime\\mysql-data\\     created on the first run
    runtime\\config.json      generated on the first run
    data\\raw\\*.csv          the catalogue, imported on the first run

Start-up order: pick ports, start the database, create the schema and the
application account, import the CSVs when the catalogue is empty, then serve
the API and the built frontend on one port and open the browser.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from desktop import setup_db
from desktop.mysql_server import MysqlError, MysqlServer, free_port, port_open
from desktop.server import serve

TITLE = "Book Community"
PREFERRED_HTTP_PORT = 8080


# --------------------------------------------------------------------------- #
# paths and settings
# --------------------------------------------------------------------------- #

def application_root() -> Path:
    """The folder the executable lives in, or the repository when run from source."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def bundled(relative: str) -> Path:
    """A file shipped inside the executable, or beside it when run from source."""
    if getattr(sys, "frozen", False):
        packed = Path(getattr(sys, "_MEIPASS", "")) / relative
        if packed.exists():
            return packed
    return application_root() / relative


def load_settings(path: Path) -> dict:
    """Create the local settings file on first run; it stays inside the folder."""
    if path.is_file():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    settings = {
        "db_user": "book_app",
        "db_password": setup_db.new_password(),
        "secret_key": secrets.token_hex(32),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return settings


def say(message: str = "") -> None:
    print(message, flush=True)


# --------------------------------------------------------------------------- #
# process hygiene
# --------------------------------------------------------------------------- #

def _alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True, text=True,
        )
        return str(pid) in result.stdout
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def release_stale_server(datadir: Path) -> None:
    """Kill a database server left behind by a previous run of this folder.

    Closing the console window ends the launcher abruptly, and the server can
    survive that on Windows. Its pid file is the only evidence we keep.
    """
    pid_file = datadir / "mysqld.pid"
    if not pid_file.is_file():
        return
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip() or 0)
    except (OSError, ValueError):
        pid_file.unlink(missing_ok=True)
        return
    if not _alive(pid):
        pid_file.unlink(missing_ok=True)
        return
    say("closing a database server left over from the previous run")
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.run(["kill", "-TERM", str(pid)], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    time.sleep(2)
    pid_file.unlink(missing_ok=True)


def already_running(instance_file: Path) -> int | None:
    """Return the port of a launcher that is already serving this folder."""
    if not instance_file.is_file():
        return None
    try:
        record = json.loads(instance_file.read_text(encoding="utf-8"))
        pid, port = int(record["pid"]), int(record["http_port"])
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        instance_file.unlink(missing_ok=True)
        return None
    if pid != os.getpid() and _alive(pid) and port_open(port):
        return port
    instance_file.unlink(missing_ok=True)
    return None


# --------------------------------------------------------------------------- #
# start-up
# --------------------------------------------------------------------------- #

def banner(settings_note: str = "") -> None:
    say("=" * 62)
    say(f"  {TITLE} - portable edition")
    say("=" * 62)
    if settings_note:
        say(settings_note)
        say()


def start_database(root: Path, port_hint: int | None) -> MysqlServer:
    runtime = root / "runtime"
    server = MysqlServer(
        basedir=runtime / "mysql",
        datadir=runtime / "mysql-data",
        logfile=runtime / "mysql-error.log",
    )
    release_stale_server(server.datadir)
    first_run = not server.prepared
    say("starting the database" + (" (first run, this takes a moment)" if first_run else ""))
    server.start(port_hint)
    say(f"  database ready on 127.0.0.1:{server.port}")
    return server


def prepare_database(server: MysqlServer, root: Path, settings: dict, scale: str) -> dict[str, int]:
    setup_db.prepare(
        server.port,
        bundled("db"),
        settings["db_user"],
        settings["db_password"],
    )

    if setup_db.catalogue_size(server.port) == 0:
        try:
            setup_db.import_dataset(
                server.port,
                root / "data" / "raw",
                bundled("scripts/import_data.py"),
                scale,
            )
        except FileNotFoundError as error:
            say(f"  {error}")
            say("  the site will start with an empty catalogue")
    counts = setup_db.verify(server.port, settings["db_user"], settings["db_password"])
    say("  " + ", ".join(f"{value:,} {name}" for name, value in counts.items()))
    return counts


def export_environment(server: MysqlServer, settings: dict) -> None:
    os.environ.update(
        DB_HOST="127.0.0.1",
        DB_PORT=str(server.port),
        DB_USER=settings["db_user"],
        DB_PASSWORD=settings["db_password"],
        DB_NAME="book_community",
        FLASK_SECRET_KEY=settings["secret_key"],
        SESSION_COOKIE_SECURE="false",
    )
    os.environ.pop("FRONTEND_ORIGIN", None)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=f"{TITLE} portable launcher")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser")
    parser.add_argument("--http-port", type=int, default=None, help="default: 8080, else any free port")
    parser.add_argument("--db-port", type=int, default=None, help="default: any free port")
    parser.add_argument("--scale", choices=["S", "L"], default="S",
                        help="how much of the dataset to import on first run")
    args = parser.parse_args(argv)

    root = application_root()
    runtime = root / "runtime"
    instance_file = runtime / "instance.json"

    running = already_running(instance_file)
    if running is not None:
        url = f"http://127.0.0.1:{running}"
        say(f"{TITLE} is already running: {url}")
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    banner()
    settings = load_settings(runtime / "config.json")
    server: MysqlServer | None = None
    try:
        server = start_database(root, args.db_port)
        prepare_database(server, root, settings, args.scale)
        export_environment(server, settings)

        from app import create_app

        application = create_app()
        http_port = free_port(args.http_port or PREFERRED_HTTP_PORT)
        instance_file.parent.mkdir(parents=True, exist_ok=True)
        instance_file.write_text(
            json.dumps({"pid": os.getpid(), "http_port": http_port}), encoding="utf-8"
        )

        url = f"http://127.0.0.1:{http_port}"
        say()
        say("=" * 62)
        say(f"  {TITLE} is running")
        say(f"  {url}")
        say("  Close this window or press Ctrl+C to stop everything.")
        say("=" * 62)
        say()
        if not args.no_browser:
            webbrowser.open(url)
        serve(application, http_port)
        return 0
    except MysqlError as error:
        say()
        say("The database could not start:")
        say(str(error))
        return 2
    except Exception as error:  # noqa: BLE001 - a launcher must explain, not trace
        say()
        say(f"{type(error).__name__}: {error}")
        return 1
    finally:
        instance_file.unlink(missing_ok=True)
        if server is not None:
            say("stopping the database")
            server.stop()
        say("stopped")


def run() -> None:
    """Entry point for the executable."""
    sys.exit(main())


if __name__ == "__main__":
    run()
