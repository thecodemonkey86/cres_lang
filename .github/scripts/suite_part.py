#!/usr/bin/env python3
"""Write one part of the conformance suite to a folder of its own, for a CI job that runs only this part.

    python .github/scripts/suite_part.py K/N OUT
    crescc test OUT

Part K of N takes every N-th test of each folder (chapter and accepted, rejected or runtime), in the order
of the names, so that all parts grow alike. What is not a test, such as the C libraries of chapter 15, is in
every part. The tests are copied, because crescc test does not follow symbolic links."""

from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
KINDS = ("accepted", "rejected", "runtime")


def tests(suite):
    """The tests of each folder: files and projects, in the order of their names."""
    return {folder: sorted(folder.iterdir(), key=lambda p: p.name)
            for chapter in sorted(suite.glob("ch*")) for folder in (chapter / kind for kind in KINDS)
            if folder.is_dir()}


def main():
    try:
        part, parts = map(int, sys.argv[1].split("/"))
        out = Path(sys.argv[2])
        if len(sys.argv) != 3 or not 1 <= part <= parts:
            raise ValueError
    except (ValueError, IndexError):
        sys.exit("usage: suite_part.py K/N OUT")
    suite = ROOT / "conformance"
    skipped, taken, total = set(), 0, 0
    for found in tests(suite).values():
        total += len(found)
        for i, test in enumerate(found):
            if i % parts == part - 1:
                taken += 1
            else:
                skipped.add(test)
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(suite, out / "conformance",
                    ignore=lambda folder, names: [n for n in names if Path(folder) / n in skipped])
    copied = sum(len(found) for found in tests(out / "conformance").values())
    if copied != taken or not taken:
        sys.exit(f"suite_part: {copied} tests copied, expected {taken}")
    print(f"suite_part: part {part} of {parts}, {taken} of {total} tests in {out}")


if __name__ == "__main__":
    main()
