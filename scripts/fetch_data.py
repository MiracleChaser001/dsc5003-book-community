#!/usr/bin/env python3
"""
Fetch the Book-Crossing CSV dump into data/raw/ (R2).

The dataset is released for research use only and may not be redistributed, so
it is not part of this repository. This script downloads it once, proves the
copy is complete, and leaves it where import_data.py looks for it.

    python scripts/fetch_data.py                # download, then verify
    python scripts/fetch_data.py --verify-only  # check what is already there
    python scripts/fetch_data.py --force        # re-download a broken copy

Truncated mirrors are common: BX-Books.csv in particular is widely published
with the last few thousand records cut off. A download is accepted only when
the row count matches the expected value, so a bad copy is deleted instead of
being imported. See data/README.md section 1.

Standard library only — this runs before the project's dependencies matter.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import urllib.error
import urllib.request

csv.field_size_limit(10 ** 9)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DIR = os.path.join(ROOT, "data", "raw")

# name -> (expected bytes, expected data rows, rows including the header)
#
# The row count is the hard check: it survives a line-ending conversion, which
# would shift the byte count without losing a record. The byte count is
# reported so a copy from a different mirror is obvious at a glance.
FILES = {
    "BX-Books.csv": (77_516_059, 271_379),
    "BX-Users.csv": (12_005_298, 278_858),
    "BX-Book-Ratings.csv": (29_532_495, 1_149_780),
}

MIRROR = (
    "https://raw.githubusercontent.com/ashwanidv100/"
    "Recommendation-System---Book-Crossing-Dataset/master/BX-CSV-Dump"
)


def count_rows(path: str) -> int:
    """Number of data rows, header excluded."""
    with open(path, encoding="latin-1", newline="") as fh:
        reader = csv.reader(fh, delimiter=";")
        next(reader, None)
        return sum(1 for _ in reader)


def check(path: str, expected_rows: int):
    """Return (ok, message) for a file on disk."""
    rows = count_rows(path)
    size = os.path.getsize(path)
    if rows != expected_rows:
        return False, f"{rows:,} data rows, expected {expected_rows:,}"
    expected_size = FILES[os.path.basename(path)][0]
    if size == expected_size:
        return True, f"{rows:,} rows, {size:,} bytes"
    return True, f"{rows:,} rows, {size:,} bytes (reference {expected_size:,}; line endings differ)"


def download(name: str, target: str) -> None:
    """Stream one file to target, showing progress. Raises on network failure."""
    url = f"{MIRROR}/{name}"
    request = urllib.request.Request(url, headers={"User-Agent": "dsc5003-import/1.0"})
    partial = target + ".part"
    print(f"      {url}")
    with urllib.request.urlopen(request, timeout=60) as response:
        total = int(response.headers.get("Content-Length") or 0)
        received = 0
        with open(partial, "wb") as fh:
            while True:
                chunk = response.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
                received += len(chunk)
                if total:
                    print(
                        f"\r      {received / total:6.1%}  "
                        f"{received / 1e6:7.1f} / {total / 1e6:.1f} MB",
                        end="",
                        flush=True,
                    )
        if total:
            print()
    os.replace(partial, target)


def fail_advice() -> str:
    return (
        "    Could not complete the download. If this machine cannot reach\n"
        "    raw.githubusercontent.com, copy the three CSVs from a team member\n"
        f"    into {DEFAULT_DIR} and run:\n\n"
        "        python scripts/fetch_data.py --verify-only\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch and verify the Book-Crossing CSVs")
    parser.add_argument("--data-dir", default=DEFAULT_DIR, help="where the CSVs should live")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="check files already present; download nothing",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="download again even when a complete copy is already present",
    )
    args = parser.parse_args()

    os.makedirs(args.data_dir, exist_ok=True)
    print(f"[1/2] target directory: {args.data_dir}")

    for name, (_, expected_rows) in FILES.items():
        target = os.path.join(args.data_dir, name)
        present = os.path.exists(target)

        if present and not args.force:
            ok, detail = check(target, expected_rows)
            if ok:
                print(f"      ok      {name:22} {detail}")
                continue
            print(f"      bad     {name:22} {detail}")
            if args.verify_only:
                print("\n[x] a file on disk is incomplete; run without --verify-only to re-download it.")
                sys.exit(1)
            os.remove(target)
            present = False

        if args.verify_only:
            print(f"      missing {name:22} not present")
            sys.exit(1)

        print(f"      get     {name:22}")
        try:
            download(name, target)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"\n[x] {name}: {exc}")
            print(fail_advice())
            sys.exit(1)

        ok, detail = check(target, expected_rows)
        if not ok:
            os.remove(target)
            print(f"\n[x] {name} is incomplete: {detail}")
            print("    The mirror served a truncated file, so it was deleted.")
            print("    data/README.md section 1 explains how to recognise a good copy.")
            sys.exit(1)
        print(f"      ok      {name:22} {detail}")

    print("[2/2] all three files verified — run: python scripts/import_data.py --scale S")


if __name__ == "__main__":
    main()
