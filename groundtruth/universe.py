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
from terraform_hcl import top_level_definitions
from labeling.build_evidence import RepoIndex
from labeling.make_packet import dead_code_claim, item_id_for, permalink
from labeling.schema import DEAD_CODE, dumps_line, validate_packet_item, write_json_atomic, write_text_atomic

LANGUAGE = "python"
SUPPORTED_LANGUAGES = ("python", "typescript", "go", "rust", "terraform")
_PARSED_SUFFIXES_BY_LANGUAGE: dict[str, tuple[str, ...]] = {
    "python": (".py", ".pyi"),
    "typescript": (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"),
    "go": (".go",),
    "rust": (".rs",),
    "terraform": (".tf",),
}
_PARSED_SUFFIXES = _PARSED_SUFFIXES_BY_LANGUAGE["python"]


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


def _node_text(node: Any, source_bytes: bytes) -> str:
    return source_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="replace").strip()


def _ts_definitions(source: str, rel_path: str) -> list[tuple[int, str, str]]:
    from tree_sitter import Language, Parser
    import tree_sitter_typescript as ts_ts

    use_tsx = rel_path.lower().endswith((".tsx", ".jsx"))
    lang = Language(ts_ts.language_tsx() if use_tsx else ts_ts.language_typescript())
    parser = Parser(lang)
    src = source.encode("utf-8", errors="replace")
    tree = parser.parse(src)
    found: list[tuple[int, str, str]] = []

    def _visit_import(node: Any) -> None:
        stack = [node]
        while stack:
            cur = stack.pop()
            ctype = cur.type
            if ctype == "import_specifier":
                target = cur.child_by_field_name("alias") or cur.child_by_field_name("name")
                if target is not None:
                    name = _node_text(target, src)
                    if name:
                        found.append((target.start_point[0] + 1, "import", name))
                continue
            if ctype == "namespace_import":
                for ch in cur.children:
                    if ch.type == "identifier":
                        name = _node_text(ch, src)
                        if name:
                            found.append((ch.start_point[0] + 1, "import", name))
                continue
            if ctype == "import_clause":
                for ch in cur.children:
                    if ch.type == "identifier":
                        name = _node_text(ch, src)
                        if name:
                            found.append((ch.start_point[0] + 1, "import", name))
                    else:
                        stack.append(ch)
                continue
            for ch in reversed(cur.children):
                stack.append(ch)

    def _walk(node: Any, top_level: bool = False) -> None:
        ntype = node.type
        if ntype == "import_statement":
            _visit_import(node)
            return
        if ntype in ("function_declaration", "generator_function_declaration"):
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "function", _node_text(name_node, src)))
        elif ntype == "class_declaration":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "class", _node_text(name_node, src)))
        elif ntype == "method_definition":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                name = _node_text(name_node, src)
                if name and name != "constructor":
                    found.append((node.start_point[0] + 1, "method", name))
        elif ntype in ("interface_declaration", "type_alias_declaration", "enum_declaration"):
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "type", _node_text(name_node, src)))
        elif top_level and ntype in ("lexical_declaration", "variable_declaration"):
            for ch in node.children:
                if ch.type == "variable_declarator":
                    name_node = ch.child_by_field_name("name")
                    val_node = ch.child_by_field_name("value")
                    if (
                        name_node is not None
                        and name_node.type == "identifier"
                        and val_node is not None
                        and val_node.type in ("arrow_function", "function_expression", "generator_function")
                    ):
                        found.append((ch.start_point[0] + 1, "function", _node_text(name_node, src)))
        next_top = ntype in ("program", "export_statement")
        for ch in node.children:
            _walk(ch, top_level=next_top)

    _walk(tree.root_node, top_level=True)
    return found


def _go_import_name(spec_node: Any, src: bytes) -> tuple[int, str] | None:
    alias_node = spec_node.child_by_field_name("name")
    if alias_node is not None:
        alias = _node_text(alias_node, src)
        if alias in ("_", "."):
            return None
        if alias:
            return (alias_node.start_point[0] + 1, alias)
    path_node = spec_node.child_by_field_name("path")
    if path_node is None:
        return None
    raw_path = _node_text(path_node, src).strip("\"`")
    parts = [p for p in raw_path.split("/") if p]
    if not parts:
        return None
    name = parts[-1]
    if len(parts) >= 2 and len(name) >= 2 and name[0] == "v" and name[1:].isdigit():
        name = parts[-2]
    return (path_node.start_point[0] + 1, name)


def _go_definitions(source: str) -> list[tuple[int, str, str]]:
    from tree_sitter import Language, Parser
    import tree_sitter_go as ts_go

    parser = Parser(Language(ts_go.language()))
    src = source.encode("utf-8", errors="replace")
    tree = parser.parse(src)
    found: list[tuple[int, str, str]] = []

    def _walk(node: Any) -> None:
        ntype = node.type
        if ntype == "function_declaration":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "function", _node_text(name_node, src)))
        elif ntype == "method_declaration":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "method", _node_text(name_node, src)))
        elif ntype == "type_spec":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "type", _node_text(name_node, src)))
        elif ntype == "import_spec":
            imp = _go_import_name(node, src)
            if imp is not None:
                found.append((imp[0], "import", imp[1]))
            return
        for ch in node.children:
            _walk(ch)

    _walk(tree.root_node)
    return found


def _rust_use_names(node: Any, src: bytes, parent_tail: str = "") -> list[tuple[int, str]]:
    ntype = node.type
    if ntype == "use_wildcard":
        return []
    if ntype == "use_as_clause":
        alias = node.child_by_field_name("alias")
        if alias is not None:
            name = _node_text(alias, src)
            if name and name != "_":
                return [(alias.start_point[0] + 1, name)]
        return []
    if ntype == "identifier":
        name = _node_text(node, src)
        if name and name not in ("self", "super", "crate", "_"):
            return [(node.start_point[0] + 1, name)]
        return []
    if ntype == "self" and parent_tail and parent_tail not in ("self", "super", "crate"):
        return [(node.start_point[0] + 1, parent_tail)]
    if ntype == "scoped_identifier":
        name_node = node.child_by_field_name("name")
        if name_node is not None:
            name = _node_text(name_node, src)
            if name and name not in ("self", "super", "crate", "_"):
                return [(name_node.start_point[0] + 1, name)]
        return []
    if ntype == "scoped_use_list":
        path_node = node.child_by_field_name("path")
        tail = _node_text(path_node, src).rsplit("::", 1)[-1] if path_node is not None else parent_tail
        list_node = node.child_by_field_name("list")
        return _rust_use_names(list_node, src, parent_tail=tail) if list_node is not None else []
    if ntype == "use_list":
        out: list[tuple[int, str]] = []
        for ch in node.children:
            if ch.is_named:
                out.extend(_rust_use_names(ch, src, parent_tail=parent_tail))
        return out
    out: list[tuple[int, str]] = []
    for ch in node.children:
        if ch.is_named:
            out.extend(_rust_use_names(ch, src, parent_tail=parent_tail))
    return out


def _rust_definitions(source: str) -> list[tuple[int, str, str]]:
    from tree_sitter import Language, Parser
    import tree_sitter_rust as ts_rust

    parser = Parser(Language(ts_rust.language()))
    src = source.encode("utf-8", errors="replace")
    tree = parser.parse(src)
    found: list[tuple[int, str, str]] = []

    def _walk(node: Any, in_impl_or_trait: bool = False) -> None:
        ntype = node.type
        if ntype in ("function_item", "function_signature_item"):
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "method" if in_impl_or_trait else "function", _node_text(name_node, src)))
        elif ntype in ("struct_item", "enum_item", "trait_item"):
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "class", _node_text(name_node, src)))
        elif ntype == "type_item":
            name_node = node.child_by_field_name("name")
            if name_node is not None:
                found.append((node.start_point[0] + 1, "type", _node_text(name_node, src)))
        elif ntype == "use_declaration":
            arg = node.child_by_field_name("argument")
            if arg is not None:
                for line, name in _rust_use_names(arg, src):
                    found.append((line, "import", name))
            return
        next_in = in_impl_or_trait or ntype in ("impl_item", "trait_item")
        if ntype == "function_item":
            next_in = False
        for ch in node.children:
            _walk(ch, in_impl_or_trait=next_in)

    _walk(tree.root_node, in_impl_or_trait=False)
    return found


def definitions_for_language(source: str, language: str = LANGUAGE, rel_path: str = "") -> list[tuple[int, str, str]]:
    if language == "python":
        return definitions(source)
    if language == "typescript":
        return _ts_definitions(source, rel_path)
    if language == "go":
        return _go_definitions(source)
    if language == "rust":
        return _rust_definitions(source)
    if language == "terraform":
        return top_level_definitions(source)
    raise ValueError(f"Unsupported language {language!r}; expected one of {SUPPORTED_LANGUAGES}")


def repo_definitions(root: Path, language: str = LANGUAGE) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    suffixes = _PARSED_SUFFIXES_BY_LANGUAGE.get(language)
    if suffixes is None:
        raise ValueError(f"Unsupported language {language!r}; expected one of {SUPPORTED_LANGUAGES}")
    index = RepoIndex(root, language)
    found: list[dict[str, Any]] = []
    unparsed: list[dict[str, str]] = []
    for rel_path, kind in index.files():
        if kind != "src" or not rel_path.endswith(suffixes):
            continue
        if language == "typescript" and rel_path.lower().endswith(".d.ts"):
            continue
        if language == "terraform" and ".terraform" in rel_path.split("/"):
            continue  # copies of remote modules that `terraform init` saved; not this repository's code
        lines = index.lines(rel_path)
        if lines is None:
            unparsed.append({"file": rel_path, "reason": "unreadable"})
            continue
        try:
            entries = definitions_for_language("\n".join(lines) + "\n", language=language, rel_path=rel_path)
        except (SyntaxError, ValueError, RecursionError) as exc:
            unparsed.append({"file": rel_path, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"})
            continue
        found.extend({"file": rel_path, "line": line, "kind": k, "symbol": s} for line, k, s in entries)
    return found, unparsed


def packet_items(
    seed: str, repo: str, commit: str, entries: list[dict[str, Any]], language: str = LANGUAGE
) -> list[dict[str, Any]]:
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
                "language": language,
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
    language = str((manifest.get("parameters") or {}).get("language") or LANGUAGE)
    if language == "terraform":
        raise ValueError("Terraform rounds are security only: the Terraform blocks size the draw and are not labeled as dead code")
    seed = hashlib.sha256(data).hexdigest()
    items: list[dict[str, Any]] = []
    repos: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="gt-universe-") as tmp:
        for case in manifest["cases"]:
            case_lang = str(case.get("language") or language)
            root = clone(case["repo"], case["commit_sha"], Path(tmp) / case["case_id"])
            entries, unparsed = repo_definitions(root, language=case_lang)
            repo_items = packet_items(seed, case["repo"], case["commit_sha"], entries, language=case_lang)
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
    parser_desc = (
        "every def, async def, class and imported name (nested ones included, __future__ and * imports "
        "excluded) in .py and .pyi files that labeling/build_evidence.RepoIndex lists"
        if language == "python"
        else f"every function, method, class/struct/enum/trait/type and imported name extracted by tree-sitter ({language})"
    )
    commitment = {
        "manifest_sha256": seed,
        "packet_sha256": hashlib.sha256(packet_path.read_bytes()).hexdigest(),
        "language": language,
        "items": len(items),
        "repos": repos,
        "item_id_scheme": "sha256(manifest_sha256 + '\\n' + [category, repo, commit_sha, file, line, symbol])[:12]",
        "definition": parser_desc,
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
