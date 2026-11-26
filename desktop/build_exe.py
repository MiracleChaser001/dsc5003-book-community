"""Build the portable launcher into a single Windows executable.

    python desktop/build_exe.py

PyInstaller packs the backend, the built frontend and the SQL files into
`build/exe/BookCommunity/`. The database server is not packed: it is copied
next to the executable by `packaging/assemble_portable.py`, because a server
that large has to stay a normal folder.

Build from a copy of the project in a short, neutral path when the executable
is going to be handed to other people: the build path ends up in the archive.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
ENTRY = BUILD / "entry.py"

ENTRY_SOURCE = """\
import sys

from desktop.main import run

if __name__ == "__main__":
    sys.exit(run())
"""


def main() -> int:
    if not (ROOT / "web" / "dist" / "index.html").is_file():
        print("web/dist is missing — run `npm run build` in web/ first", file=sys.stderr)
        return 1

    BUILD.mkdir(exist_ok=True)
    ENTRY.write_text(ENTRY_SOURCE, encoding="utf-8")

    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean",
        "--onedir", "--console",
        "--name", "BookCommunity",
        "--paths", str(ROOT),
        "--add-data", f"{ROOT / 'web' / 'dist'}{os.pathsep}web/dist",
        "--add-data", f"{ROOT / 'db'}{os.pathsep}db",
        "--add-data", f"{ROOT / 'scripts' / 'import_data.py'}{os.pathsep}scripts",
        "--collect-submodules", "app",
        "--hidden-import", "pymysql",
        "--hidden-import", "dotenv",
        "--distpath", str(BUILD / "exe"),
        "--workpath", str(BUILD / "tmp"),
        "--specpath", str(BUILD),
        str(ENTRY),
    ]
    print(" ".join(command), flush=True)
    return subprocess.call(command)


if __name__ == "__main__":
    sys.exit(main())
