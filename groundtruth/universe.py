#!/usr/bin/env python3
"""List every function, method, class and import in a Python checkout as an unlabeled dead-code claim.

The list comes from the Python parser alone, so it does not depend on any scanner, and it is labeled before
any scanner runs. Each definition becomes one packet item in the format `labeling/` already uses.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Any, Callable

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from common import clone_repo_at_commit
from labeling.build_evidence import RepoIndex
from labeling.make_packet import dead_code_claim, item_id_for, permalink
from labeling.schema import DEAD_CODE, dumps_line, validate_packet_item, write_json_atomic, write_text_atomic

LANGUAGE = "python"
_PARSED_SUFFIXES = (".py", ".pyi")


def _nested_bodies(node: ast.AST) -> list[list[ast.stmt]]:
    bodies: list[list[ast.stmt]] = []
    for field in ("body", "orelse", "finalbody"):
        value = getattr(node, field, None)
        if isinstance(value, list):
            bodies.append(value)
    for handler in getattr(node, "handlers", None) or []:
        bodies.append(handler.body)
    for case in getattr(node, "cases", None) or []:
        bodies.append(case.body)
    return bodies


def _import_names(node: ast.Import | ast.ImportFrom) -> list[tuple[int, str]]:
    if isinstance(node, ast.ImportFrom) and node.module == "__future__":
        return []
    names = []
    for alias in node.names:
        if alias.name == "*":
            continue
        names.append((getattr(alias, "lineno", None) or node.lineno, alias.asname or alias.name))
    return names


def definitions(source: str) -> list[tuple[int, str, str]]:
    """Return (line, kind, symbol) for every def, class and imported name, nested ones included."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source)
    found: list[tuple[int, str, str]] = []

    def visit(body: list[ast.stmt], in_class: bool) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found.append((node.lineno, "method" if in_class else "function", node.name))
                visit(node.body, False)
            elif isinstance(node, ast.ClassDef):
                found.append((node.lineno, "class", node.name))
                visit(node.body, True)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                found.extend((line, "import", name) for line, name in _import_names(node))
            else:
                for nested in _nested_bodies(node):
                    visit(nested, in_class)

    visit(tree.body, False)
    return found


def repo_definitions(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    index = RepoIndex(root, LANGUAGE)
    found: list[dict[str, Any]] = []
    unparsed: list[dict[str, str]] = []
    for rel_path, kind in index.files():
        if kind != "src" or not rel_path.endswith(_PARSED_SUFFIXES):
            continue
        lines = index.lines(rel_path)
        if lines is None:
            unparsed.append({"file": rel_path, "reason": "unreadable"})
            continue
        try:
            entries = definitions("\n".join(lines) + "\n")
        except (SyntaxError, ValueError, RecursionError) as exc:
            unparsed.append({"file": rel_path, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"})
            continue
        found.extend({"file": rel_path, "line": line, "kind": k, "symbol": s} for line, k, s in entries)
    return found, unparsed


def packet_items(seed: str, repo: str, commit: str, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: dict[str, dict[str, Any]] = {}
    for entry in entries:
        key = (DEAD_CODE, repo, commit, entry["file"], entry["line"], entry["symbol"])
        item_id = item_id_for(seed, key)
        if item_id in items:
            continue
        items[item_id] = validate_packet_item(
            {
                "item_id": item_id,
                "category": DEAD_CODE,
                "language": LANGUAGE,
                "repo": repo,
                "commit_sha": commit,
                "file": entry["file"],
                "line": entry["line"],
                "permalink": permalink(repo, commit, entry["file"], entry["line"]),
                "kind": entry["kind"],
                "symbol": entry["symbol"],
                "claim": dead_code_claim(entry["kind"], entry["symbol"], entry["file"], entry["line"]),
            }
        )
    return [items[k] for k in sorted(items)]


def build_universe(
    manifest_path: Path,
    out_dir: Path,
    clone: Callable[[str, str, Path], Path] = clone_repo_at_commit,
) -> dict[str, Any]:
    data = manifest_path.read_bytes()
    manifest = json.loads(data.decode("utf-8"))
    seed = hashlib.sha256(data).hexdigest()
    items: list[dict[str, Any]] = []
    repos: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="gt-universe-") as tmp:
        for case in manifest["cases"]:
            root = clone(case["repo"], case["commit_sha"], Path(tmp) / case["case_id"])
            entries, unparsed = repo_definitions(root)
            repo_items = packet_items(seed, case["repo"], case["commit_sha"], entries)
            items.extend(repo_items)
            kinds: dict[str, int] = {}
            for item in repo_items:
                kinds[item["kind"]] = kinds.get(item["kind"], 0) + 1
            repos.append(
                {"repo": case["repo"], "commit_sha": case["commit_sha"], "items": len(repo_items),
                 "by_kind": dict(sorted(kinds.items())), "unparsed_files": unparsed}
            )
    items.sort(key=lambda i: i["item_id"])
    out_dir.mkdir(parents=True, exist_ok=True)
    packet_path = out_dir / "packet.jsonl"
    write_text_atomic(packet_path, "".join(dumps_line(i) + "\n" for i in items))
    commitment = {
        "manifest_sha256": seed,
        "packet_sha256": hashlib.sha256(packet_path.read_bytes()).hexdigest(),
        "items": len(items),
        "repos": repos,
        "item_id_scheme": "sha256(manifest_sha256 + '\\n' + [category, repo, commit_sha, file, line, symbol])[:12]",
        "definition": "every def, async def, class and imported name (nested ones included, __future__ and * imports "
        "excluded) in .py and .pyi files that labeling/build_evidence.RepoIndex lists",
    }
    write_json_atomic(out_dir / "commitment.json", commitment)
    return commitment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="manifest.json written by groundtruth/draw.py")
    parser.add_argument("--out-dir", required=True, help="Directory for packet.jsonl and commitment.json")
    args = parser.parse_args(argv)
    commitment = build_universe(Path(args.manifest), Path(args.out_dir))
    print(json.dumps({k: commitment[k] for k in ("items", "packet_sha256")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
