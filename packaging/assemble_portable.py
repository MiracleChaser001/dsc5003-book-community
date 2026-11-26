"""Assemble the portable Windows package.

    python packaging/assemble_portable.py --mysql-zip /path/mysql-8.4.3-winx64.zip
    python packaging/assemble_portable.py --mysql-zip ... --no-data

Inputs:
  build/exe/BookCommunity/     output of `python desktop/build_exe.py`
  the official MySQL zip       only a server subset is copied, see MYSQL_FILES
  data/raw/*.csv               the catalogue, imported on first run
  packaging/START-HERE.txt     the note that ships in the folder

Output: dist/portable/BookCommunity/ and dist/portable/dsc5003-book-community-portable-win64.zip
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "build" / "exe" / "BookCommunity"
OUTPUT = ROOT / "dist" / "portable"
FOLDER = "BookCommunity"

# Everything the server needs at run time. The rest of the official zip is the
# client tools, debug symbols and embedded-language dictionaries.
MYSQL_FILES = [
    "bin/mysqld.exe",
    "share/english/errmsg.sys",
    "LICENSE",
]
MYSQL_GLOBS = [
    ("bin", "*.dll"),
    ("lib/private", "**/*"),
]
MYSQL_SKIP = ("-debug.dll", ".pdb", ".lib")

CSV_NAMES = ["BX-Books.csv", "BX-Users.csv", "BX-Book-Ratings.csv"]


def copy_server(mysql_zip: Path, destination: Path) -> int:
    """Unpack the subset of the MySQL archive the server needs."""
    destination.mkdir(parents=True, exist_ok=True)
    written = 0
    with zipfile.ZipFile(mysql_zip) as archive:
        members = archive.namelist()
        prefix = members[0].split("/")[0] + "/"
        wanted: list[str] = []
        for name in members:
            relative = name[len(prefix):]
            if not relative or name.endswith("/"):
                continue
            if any(skip in relative for skip in MYSQL_SKIP):
                continue
            if relative in MYSQL_FILES:
                wanted.append(name)
                continue
            for folder, pattern in MYSQL_GLOBS:
                if relative.startswith(folder + "/") and Path(relative).match(
                        folder + "/" + pattern):
                    wanted.append(name)
                    break
        for name in wanted:
            relative = name[len(prefix):]
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as source, open(target, "wb") as sink:
                shutil.copyfileobj(source, sink)
            written += 1
    return written


def build_tree(mysql_zip: Path, with_data: bool) -> Path:
    if not (LAUNCHER / "BookCommunity.exe").is_file():
        raise SystemExit("build/exe/BookCommunity is missing — run desktop/build_exe.py first")

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    target = OUTPUT / FOLDER
    target.mkdir(parents=True)

    shutil.copytree(LAUNCHER, target, dirs_exist_ok=True)
    count = copy_server(mysql_zip, target / "runtime" / "mysql")
    print(f"server files: {count}")

    if with_data:
        raw = target / "data" / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        for name in CSV_NAMES:
            source = ROOT / "data" / "raw" / name
            if not source.is_file():
                raise SystemExit(f"missing dataset file: {source}")
            shutil.copy2(source, raw / name)

    note = ROOT / "packaging" / "START-HERE.txt"
    shutil.copy2(note, target / "START-HERE.txt")
    (target / "runtime").mkdir(exist_ok=True)
    return target


def archive_tree(target: Path) -> Path:
    zip_path = OUTPUT / "dsc5003-book-community-portable-win64.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9,
                         allowZip64=True) as archive:
        for path in sorted(target.rglob("*")):
            if path.is_file():
                archive.write(path, f"{FOLDER}/{path.relative_to(target).as_posix()}")
    return zip_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mysql-zip", required=True, type=Path,
                        help="the official mysql-8.x-winx64.zip")
    parser.add_argument("--no-data", action="store_true",
                        help="leave data/raw empty; the catalogue starts empty too")
    args = parser.parse_args()

    if not args.mysql_zip.is_file():
        raise SystemExit(f"no such file: {args.mysql_zip}")

    target = build_tree(args.mysql_zip, not args.no_data)
    size = sum(path.stat().st_size for path in target.rglob("*") if path.is_file())
    print(f"folder: {target}  ({size / 1048576:.0f} MB)")
    zip_path = archive_tree(target)
    print(f"archive: {zip_path}  ({zip_path.stat().st_size / 1048576:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
