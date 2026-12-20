#!/usr/bin/env python3
"""Save the GitHub releases to site/releases.json, so the page can show what each round locked and when.

Since 2026-12-20 the releases come from two repositories. The public one holds the page, the scores and the labels'
hashes. The private one holds the releases made before then, which carry the labels; they are marked private.

Run before site/build.py whenever a release is added. Needs the GitHub CLI (`gh`), signed in as the maintainer, so the
private releases can be read. Without access to them the private releases already listed are kept as they are.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO = "duriantaco/skylos-groundtruth"
PRIVATE = "duriantaco/skylos-groundtruth-labels"
OUT = Path(__file__).resolve().parent / "releases.json"


def fetch(repo: str) -> list[dict] | None:
    done = subprocess.run(["gh", "api", "--paginate", f"repos/{repo}/releases?per_page=100"], capture_output=True, text=True)
    if done.returncode != 0:
        return None
    pages = json.loads("[" + done.stdout.replace("]\n[", "],[").replace("][", "],[") + "]")
    return [{
        "tag": release["tag_name"],
        "published": release["published_at"],
        "immutable": bool(release.get("immutable")),
        "commit": release.get("target_commitish", ""),
        "assets": sorted(({"name": a["name"], "size": a["size"], "sha256": str(a.get("digest") or "").removeprefix("sha256:")}
                          for a in release.get("assets") or []), key=lambda a: a["name"]),
        **({"private": True} if repo == PRIVATE else {}),
    } for page in pages for release in page]


def main() -> int:
    public = fetch(REPO)
    if public is None:
        raise SystemExit(f"cannot read the releases of {REPO}")
    private = fetch(PRIVATE)
    if private is None:
        old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
        private = [r for r in old if r.get("private")]
        print(f"{PRIVATE} is not readable here: keeping the {len(private)} private releases already listed")
    rows = sorted(public + private, key=lambda r: r["published"])
    OUT.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} releases, {sum(r['immutable'] for r in rows)} locked, {len(private)} private")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
