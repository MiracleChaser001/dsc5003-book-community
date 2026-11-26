"""Build the two source archives from the git tree.

    python packaging/build_source.py --out ../packages

The source archive contains exactly the files tracked by git, so caches, the
virtual environment, node_modules and the dataset never slip in. The data
archive is the same tree plus the three Book-Crossing csv files: the two differ
only by data/raw/.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = "dsc5003-book-community/"

MANIFEST = """\
dsc5003-book-community - {variant}
Built {date} from the git tree of the course project.

WHAT IS INSIDE
  db/       9 tables, constraints, five indexes, the view, five demo queries
  app/      Flask backend, 20 endpoints, hand-written SQL, no ORM
  web/      Vue 3 + Element Plus frontend, six pages
  desktop/  portable launcher: one executable starts MySQL, the API and the UI
  packaging/ how the two distribution forms are assembled
  scripts/  data import, constraint tests, two contract test suites, E1 and E2
  data/     dataset notes, licence, field mapping{data_line}
  docs/     ER diagram, API contract, plan, roles, evaluation draft
  README.md how to install, load data, run, and run the experiments
  TESTING.md manual acceptance checklist, one expected result per step

WHAT IS NOT INSIDE
  .env                  create it from .env.example; it holds your passwords
  app/.venv, web/node_modules, web/dist, runtime/
                        created by the install commands in README.md
  database              created by db/*.sql, then filled by scripts/import_data.py

FIRST STEPS
  1. Read README.md, section "Requirements".
  2. Run the SQL files in db/ in the order listed under "Database setup".
  3. cp .env.example .env  and fill in the connection values.
  4. Install once: pip install -r requirements.txt, then cd web && npm install.
  5. Start MySQL, then run  run.bat  (macOS/Linux: ./run.sh).
     It starts the API and the frontend and opens http://localhost:5173.
"""

CSV_NAMES = [
    "data/raw/BX-Books.csv",
    "data/raw/BX-Users.csv",
    "data/raw/BX-Book-Ratings.csv",
]


def tracked_files() -> list[str]:
    result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                            capture_output=True)
    return [name for name in result.stdout.decode("utf-8").split("\0") if name]


def add(archive: zipfile.ZipFile, name: str) -> None:
    info = zipfile.ZipInfo.from_file(ROOT / name, PREFIX + name)
    info.compress_type = zipfile.ZIP_DEFLATED
    with open(ROOT / name, "rb") as handle:
        archive.writestr(info, handle.read())


def build(path: Path, variant: str, data_line: str, extra: tuple[str, ...] = ()) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        manifest = MANIFEST.format(variant=variant, date=date.today().isoformat(),
                                   data_line=data_line)
        info = zipfile.ZipInfo(PREFIX + "MANIFEST.txt")
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, manifest)
        for name in tracked_files():
            add(archive, name)
        for name in extra:
            add(archive, name)
    size = path.stat().st_size / 1048576
    print(f"{path.name:46} {size:7.1f} MB")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "dist" / "source",
                        help="folder for the two archives")
    args = parser.parse_args()
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    build(out / "dsc5003-book-community-no-data.zip",
          "source code only, no dataset", "")

    missing = [name for name in CSV_NAMES if not (ROOT / name).is_file()]
    if missing:
        print("missing dataset files: " + ", ".join(missing), file=sys.stderr)
        return 1
    build(out / "dsc5003-book-community-with-data.zip",
          "source code plus the Book-Crossing csv files",
          "\n  raw/      the three Book-Crossing csv files, already verified",
          tuple(CSV_NAMES))
    return 0


if __name__ == "__main__":
    sys.exit(main())
