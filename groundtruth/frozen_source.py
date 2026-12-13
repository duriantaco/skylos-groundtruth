#!/usr/bin/env python3
"""Show that a released Skylos wheel is the code that was frozen before the draw.

``write`` lists the SHA-256 of every package file of a checkout. ``check`` compares that list with a wheel and prints
each file that differs, is missing or was added."""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

PACKAGE = "skylos/"


def checkout_files(checkout: Path) -> dict[str, str]:
    names = subprocess.run(
        ["git", "ls-files", "-z", PACKAGE], cwd=checkout, capture_output=True, text=True, check=True
    ).stdout.split("\0")
    return {name: hashlib.sha256((checkout / name).read_bytes()).hexdigest() for name in names if name}


def wheel_files(wheel: Path) -> dict[str, str]:
    with zipfile.ZipFile(wheel) as archive:
        return {
            name: hashlib.sha256(archive.read(name)).hexdigest()
            for name in archive.namelist()
            if name.startswith(PACKAGE) and not name.endswith("/")
        }


def read_list(path: Path) -> dict[str, str]:
    rows = (line.split("  ", 1) for line in path.read_text(encoding="utf-8").splitlines())
    return {name: digest for digest, name in rows}


def compare(frozen: dict[str, str], released: dict[str, str]) -> list[str]:
    rows = []
    for name in sorted(frozen.keys() | released.keys()):
        if name not in released:
            rows.append(f"not in the wheel: {name}")
        elif name not in frozen:
            rows.append(f"only in the wheel: {name}")
        elif frozen[name] != released[name]:
            rows.append(f"different: {name}")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    write = commands.add_parser("write")
    write.add_argument("checkout", type=Path)
    write.add_argument("-o", "--output", type=Path, required=True)
    check = commands.add_parser("check")
    check.add_argument("list", type=Path)
    check.add_argument("wheel", type=Path)
    args = parser.parse_args(argv)
    if args.command == "write":
        rows = sorted(checkout_files(args.checkout).items())
        args.output.write_text("".join(f"{digest}  {name}\n" for name, digest in rows), encoding="utf-8")
        return 0
    differences = compare(read_list(args.list), wheel_files(args.wheel))
    print("\n".join(differences) or "identical")
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main())
