#!/usr/bin/env python3
"""Save the repository's GitHub releases to site/releases.json, so the page can show what each round locked and when.

Run before site/build.py whenever a release is added. Needs the GitHub CLI (`gh`), signed in or not.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO = "duriantaco/skylos-groundtruth"
OUT = Path(__file__).resolve().parent / "releases.json"


def main() -> int:
    raw = subprocess.run(["gh", "api", "--paginate", f"repos/{REPO}/releases?per_page=100"],
                         check=True, capture_output=True, text=True).stdout
    pages = json.loads("[" + raw.replace("]\n[", "],[").replace("][", "],[") + "]")
    releases = [release for page in pages for release in page]
    rows = sorted(({
        "tag": release["tag_name"],
        "published": release["published_at"],
        "immutable": bool(release.get("immutable")),
        "commit": release.get("target_commitish", ""),
        "assets": sorted(({"name": a["name"], "size": a["size"], "sha256": str(a.get("digest") or "").removeprefix("sha256:")}
                          for a in release.get("assets") or []), key=lambda a: a["name"]),
    } for release in releases), key=lambda r: r["published"])
    OUT.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    print(f"{len(rows)} releases, {sum(r['immutable'] for r in rows)} locked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
