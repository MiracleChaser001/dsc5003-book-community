"""Run the MySQL server that ships beside the executable.

The server is fully self-contained: a private data directory, a private port
picked at start-up, and a loopback-only listener. Nothing here touches an
already installed MySQL, and nothing is written outside the folder the
executable lives in.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path


class MysqlError(RuntimeError):
    """Raised when the server cannot be initialised or reached."""


def free_port(preferred: int | None = None) -> int:
    """Return a loopback port that nothing is listening on."""
    candidates = [preferred] if preferred else []
    candidates.append(0)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        for port in candidates:
            try:
                sock.bind(("127.0.0.1", port))
                return sock.getsockname()[1]
            except OSError:
                continue
    raise MysqlError("no free TCP port on the loopback interface")


def port_open(port: int, timeout: float = 0.3) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _hidden_flags() -> dict:
    """Keep the console window free of a second window for the server."""
    if os.name != "nt":
        return {}
    return {"creationflags": subprocess.CREATE_NO_WINDOW}


def tail(path: Path, lines: int = 12) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(text[-lines:])


class MysqlServer:
    """A MySQL server rooted in the application folder."""

    def __init__(self, basedir: Path, datadir: Path, logfile: Path, port: int | None = None):
        self.basedir = basedir
        self.datadir = datadir
        self.logfile = logfile
        self.port = port or 0
        self.process: subprocess.Popen | None = None
        self.binary = basedir / "bin" / ("mysqld.exe" if os.name == "nt" else "mysqld")

    # -- lifecycle ---------------------------------------------------------

    @property
    def prepared(self) -> bool:
        return (self.datadir / "mysql").is_dir()

    def _run(self, extra: list[str], timeout: int = 300) -> None:
        result = subprocess.run(
            [str(self.binary), "--no-defaults", f"--basedir={self.basedir}", *extra],
            capture_output=True,
            text=True,
            timeout=timeout,
            **_hidden_flags(),
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()
            raise MysqlError(f"mysqld failed ({result.returncode}): {detail[:600]}")

    def initialise(self) -> None:
        """Create the data directory. Runs once, on the first start."""
        self.datadir.mkdir(parents=True, exist_ok=True)
        if self.logfile.exists():
            self.logfile.unlink()
        self._run([
            f"--datadir={self.datadir}",
            "--initialize-insecure",
            f"--log-error={self.logfile}",
        ])
        if not self.prepared:
            raise MysqlError("mysqld did not create a data directory:\n" + tail(self.logfile))

    def start(self, port: int | None = None) -> int:
        if not self.binary.exists():
            raise MysqlError(f"the bundled server is missing: {self.binary}")
        if not self.prepared:
            self.initialise()

        self.port = port or free_port()
        self.process = subprocess.Popen(
            [
                str(self.binary),
                "--no-defaults",
                f"--basedir={self.basedir}",
                f"--datadir={self.datadir}",
                f"--port={self.port}",
                "--bind-address=127.0.0.1",
                "--mysqlx=OFF",
                "--character-set-server=utf8mb4",
                "--collation-server=utf8mb4_0900_ai_ci",
                f"--log-error={self.logfile}",
                f"--pid-file={self.datadir / 'mysqld.pid'}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **_hidden_flags(),
        )

        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if port_open(self.port):
                return self.port
            if self.process.poll() is not None:
                raise MysqlError(
                    f"the database server stopped during start-up ({self.process.returncode}):\n"
                    + tail(self.logfile)
                )
            time.sleep(0.3)
        raise MysqlError("the database server did not accept connections:\n" + tail(self.logfile))

    def stop(self) -> None:
        """Ask the server to shut down, then make sure it actually did."""
        try:
            import pymysql

            connection = pymysql.connect(
                host="127.0.0.1", port=self.port, user="root", password="",
                autocommit=True, connect_timeout=5,
            )
            with connection.cursor() as cursor:
                cursor.execute("SHUTDOWN")
            connection.close()
        except Exception:  # noqa: BLE001 - never let cleanup mask the real error
            pass

        if self.process is not None:
            try:
                self.process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.port = 0

    # -- access ------------------------------------------------------------

    def admin(self):
        """Root connection, for schema work and the import."""
        import pymysql

        return pymysql.connect(
            host="127.0.0.1", port=self.port, user="root", password="",
            charset="utf8mb4", autocommit=True, connect_timeout=10,
        )
