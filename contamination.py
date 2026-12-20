#!/usr/bin/env python3
"""List every GitHub repository the Skylos source tree refers to at a release tag.

Skylos may have been tuned on any repository its own repo mentions (benchmark
corpora, regression fixtures, cleanup-PR ledgers, docs). Those repositories are
excluded from every benchmark track. The list is derived mechanically from the
public tag, so anyone can regenerate it and diff it against the published copy.
"""
from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

_URL_RE = re.compile(r"github\.com[/:]([A-Za-z0-9_.-]{1,39})/([A-Za-z0-9_.-]{1,100})")
_JSON_REPO_RE = re.compile(r'"(?:repo|repository|repo_slug|full_name)"\s*:\s*"([A-Za-z0-9_.-]{1,39})/([A-Za-z0-9_.-]{1,100})"')
_NOT_OWNERS = frozenset({
    "advisories", "orgs", "features", "settings", "apps", "marketplace", "sponsors", "topics", "login",
    "user-attachments", "notifications", "collections", "explore", "search", "pricing", "enterprise",
    "security", "about", "site", "contact", "readme", "codespaces", "new",
})
_SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv", "target", "dist", "build"})
_MAX_FILE_BYTES = 4_000_000


def _clean(owner: str, name: str) -> str | None:
    name = name.rstrip(".").removesuffix(".git").rstrip(".")
    if not name or owner.lower() in _NOT_OWNERS or name in {".", ".."}:
        return None
    return f"{owner}/{name}".lower()


def referenced_repos(root: Path) -> set[str]:
    found: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for filename in filenames:
            path = Path(dirpath) / filename
            try:
                if path.is_symlink() or path.stat().st_size > _MAX_FILE_BYTES:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            if b"\x00" in data[:4096]:
                continue
            text = data.decode("utf-8", errors="ignore")
            for regex in (_URL_RE, _JSON_REPO_RE):
                for owner, name in regex.findall(text):
                    slug = _clean(owner, name)
                    if slug:
                        found.add(slug)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("skylos_checkout", help="Checkout of duriantaco/skylos at the release tag")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args(argv)
    slugs = sorted(referenced_repos(Path(args.skylos_checkout)))
    Path(args.output).write_text("".join(f"{s}\n" for s in slugs), encoding="utf-8")
    print(f"{len(slugs)} referenced repositories -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
