"""Item lists for the sensitivity views, built from source code alone (labels are never read).

duplicate-imports: an import whose bound name another import also binds, in the same scope or an enclosing one.
documented-names: a function, method or class whose name appears as code in the repository's own docs
(an inline code span or a fenced block in a Markdown or reST file).

    python -m groundtruth.sensitivity_lists --packet PACKET --clones DIR --bench NAME --out-dir DIR

DIR holds one checkout per repository at the pinned commit, named owner__repo.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import warnings
from pathlib import Path
from typing import Any

DOC_SUFFIXES = {".md", ".markdown", ".rst"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "site-packages"}
FENCE = re.compile(r"^(```|~~~).*?^\1", re.S | re.M)
INLINE = re.compile(r"``(.+?)``|`([^`\n]+)`")


def _scopes(tree: ast.Module):
    stack: list[tuple[ast.AST, tuple[str, ...]]] = [(tree, ("Module:0",))]
    while stack:
        scope, chain = stack.pop()
        yield scope, chain
        for node in ast.walk(scope):
            if node is not scope and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) \
                    and _owner(scope, node):
                stack.append((node, chain + (f"{type(node).__name__}:{node.lineno}",)))


def _owner(scope: ast.AST, target: ast.AST) -> bool:
    todo = list(ast.iter_child_nodes(scope))
    while todo:
        node = todo.pop()
        if node is target:
            return True
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            todo.extend(ast.iter_child_nodes(node))
    return False


def _imports_in_scope(scope: ast.AST):
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        stack.extend(ast.iter_child_nodes(node))


def _bound(node: ast.Import | ast.ImportFrom, alias: ast.alias) -> str:
    if alias.asname:
        return alias.asname
    return alias.name.split(".")[0] if isinstance(node, ast.Import) else alias.name


def duplicate_imports(packet: list[dict[str, Any]], clones: Path) -> list[dict[str, Any]]:
    bindings: dict[tuple[str, str], list[tuple[int, str]]] = {}
    out = []
    for item in packet:
        if item["kind"] != "import":
            continue
        key = (item["repo"], item["file"])
        if key not in bindings:
            path = clones / item["repo"].replace("/", "__") / item["file"]
            found: list[tuple[int, tuple[str, ...], str, str]] = []
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", SyntaxWarning)
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
            except (OSError, SyntaxError):
                tree = None
            if tree is not None:
                for scope, chain in _scopes(tree):
                    for node in _imports_in_scope(scope):
                        for alias in node.names:
                            if alias.name != "*":
                                found.append((node.lineno, chain, _bound(node, alias), alias.name))
            bindings[key] = found
        mine = [b for b in bindings[key] if b[0] == item["line"]]
        last = item["symbol"].rsplit(".", 1)[-1]
        mine = [b for b in mine if b[3] == item["symbol"] or b[2] == last or b[3].rsplit(".", 1)[-1] == last] or mine
        if not mine:
            continue
        _, chain, name, _ = mine[0]
        others = sorted({line for line, other_chain, other_name, _ in bindings[key]
                         if other_name == name and line != item["line"] and chain[:len(other_chain)] == other_chain})
        if others:
            out.append({"item_id": item["item_id"], "file": item["file"], "line": item["line"],
                        "symbol": item["symbol"], "bound_name": name, "also_bound_at": others})
    return sorted(out, key=lambda x: (x["file"], x["line"], x["item_id"]))


def _doc_code(root: Path) -> dict[str, str]:
    docs = {}
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in DOC_SUFFIXES or not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        code = [m.group(0) for m in FENCE.finditer(text)]
        code += [a or b for a, b in INLINE.findall(FENCE.sub("", text))]
        docs[path.relative_to(root).as_posix()] = "\n".join(code)
    return docs


def documented_names(packet: list[dict[str, Any]], clones: Path) -> list[dict[str, Any]]:
    cache: dict[str, dict[str, str]] = {}
    out = []
    for item in packet:
        if item["kind"] not in ("function", "method", "class"):
            continue
        docs = cache.setdefault(item["repo"], _doc_code(clones / item["repo"].replace("/", "__")))
        name = item["symbol"].rsplit(".", 1)[-1]
        word = re.compile(rf"(?<![\w]){re.escape(name)}(?![\w])")
        where = sorted(doc for doc, code in docs.items() if word.search(code))
        if where:
            out.append({"item_id": item["item_id"], "repo": item["repo"], "file": item["file"], "line": item["line"],
                        "symbol": item["symbol"], "documented_in": where})
    return sorted(out, key=lambda x: (x["repo"], x["file"], x["line"], x["item_id"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--packet", required=True)
    parser.add_argument("--clones", required=True)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args(argv)
    packet = [json.loads(line) for line in Path(args.packet).read_text().splitlines() if line.strip()]
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, build in (("duplicate-imports", duplicate_imports), ("documented-names", documented_names)):
        items = build(packet, Path(args.clones))
        (out / f"{name}-{args.bench}.json").write_text(json.dumps(items, indent=1) + "\n")
        print(f"{args.bench} {name}: {len(items)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
