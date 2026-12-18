#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ast
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Callable

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from common import CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE, SOURCE_EXTENSIONS_BY_LANGUAGE, clone_repo_at_commit
from labeling.schema import DEAD_CODE, read_packet, sha256_path, sha256_text, write_json_atomic, write_text_atomic
import terraform_hcl

EVIDENCE_FORMAT = 4
MAX_EVIDENCE_BYTES = 24_000
MAX_SECURITY_EVIDENCE_BYTES = 40_000
WINDOW_RADIUS = 40
MAX_OCCURRENCE_LINES = 60
MAX_FUNCTION_LINES = 200
MAX_HEAD_LINES = 40
MAX_CALL_SITES = 6
MAX_CALLER_LINES = 60
MAX_LINE_CHARS = 240
MAX_READ_BYTES = 1_000_000

_SKIP_DIRS = frozenset(
    {
        ".git",
        "node_modules",
        "vendor",
        "dist",
        "build",
        ".venv",
        "venv",
        "__pycache__",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        "target",
        ".next",
        ".nuxt",
        "coverage",
        "site-packages",
        "bower_components",
    }
)
# Often build output, but also ordinary package names (a Go package called build). The definitions in them are not
# labeled, but the search for uses of a name looks inside them, so a real caller there is not hidden from the labelers.
_OUTPUT_DIRS = frozenset({"build", "dist", "target", "coverage"})
_SKIP_FILES = frozenset(
    {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "go.sum", "Cargo.lock", "uv.lock", "Pipfile.lock"}
)
_EXTRA_SOURCE_EXTS = {
    "python": frozenset({".pyi", ".pyx"}),
    "typescript": frozenset({".vue", ".svelte", ".astro", ".mts", ".cts"}),
    "javascript": frozenset({".vue", ".svelte", ".astro", ".mts", ".cts"}),
    "go": frozenset({".tmpl", ".gohtml"}),
}
_CONFIG_EXTS = frozenset(
    {".toml", ".cfg", ".ini", ".yaml", ".yml", ".json", ".html", ".htm", ".jinja", ".jinja2", ".j2", ".xml"}
)
_DOC_EXTS = frozenset({".md", ".mdx", ".rst"})
_TEST_DIR_PARTS = frozenset(
    {"test", "tests", "__tests__", "testing", "spec", "specs", "e2e", "__mocks__", "fixtures", "testdata", "test_utils"}
)
_TEST_FILE_RE = re.compile(
    r"(^test_.*\.py$|.*_test\.py$|^conftest\.py$|.*_test\.go$|.*\.(test|spec)\.[cm]?[jt]sx?$|.*Tests?\.(java|kt)$)"
)
_IDENT_CHARS = "A-Za-z0-9_$"
_STRING_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"|`(?:\\.|[^`\\])*`")
_CONTROL_RE = re.compile(r"^\s*(?:\}\s*)?(?:if|for|while|switch|catch|else|do|try|with|return|select|defer|go)\b")
_HEADER_RES = {
    "go": re.compile(r"^\s*func\b"),
    "rust": re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:const\s+)?(?:extern\s+\"[^\"]*\"\s+)?fn\b"),
    "typescript": re.compile(
        r"\bfunction\b|=>\s*\{|^\s*(?:(?:public|private|protected|static|async|override|readonly|get|set|export|default)\s+)*"
        r"[A-Za-z_$][\w$]*\s*(?:<[^>]*>)?\s*\("
    ),
}
_HEADER_RES["javascript"] = _HEADER_RES["typescript"]
_GENERIC_HEADER_RE = re.compile(r"\b(?:function|func|fn|def|sub)\b|\)\s*(?:throws\s+[\w., ]+)?\s*\{\s*$")


def is_test_path(rel_path: str) -> bool:
    parts = PurePosixPath(rel_path).parts
    if any(part.lower() in _TEST_DIR_PARTS for part in parts[:-1]):
        return True
    return bool(parts) and bool(_TEST_FILE_RE.match(parts[-1]))


_KNOWN_TOKEN_RE = re.compile(
    r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{40,}"
    r"|\bxox[abprs]-[A-Za-z0-9-]{10,}"
    r"|\bsk-[A-Za-z0-9_-]{20,}"
    r"|\bAIza[0-9A-Za-z_-]{35}"
    r"|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
)
_LITERAL_RE = re.compile(r"""(["'`])([A-Za-z0-9+/=_-]{20,})\1""")
_PRIVATE_KEY_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)", re.DOTALL)


def _mask(value: str) -> str:
    return f"{value[:4]}...[{len(value) - 4} chars masked]"


def _looks_random(value: str) -> bool:
    digits = sum(c.isdigit() for c in value)
    letters = sum(c.isalpha() for c in value)
    if digits < 2 or letters < 4:
        return False
    counts = {c: value.count(c) for c in set(value)}
    entropy = -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values())
    return entropy >= 3.5


def redact_secret_values(text: str) -> tuple[str, int]:
    """Mask credential-shaped values, keeping the first four characters and the length.

    Evidence is published with the labels, so a live key found in a scanned
    repository must not be copied into this repository a second time.
    """
    count = 0

    def known(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return _mask(match.group(0))

    def literal(match: re.Match[str]) -> str:
        nonlocal count
        quote, value = match.group(1), match.group(2)
        if "...[" in value or not _looks_random(value):
            return match.group(0)
        count += 1
        return f"{quote}{_mask(value)}{quote}"

    def private_key(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        return "-----BEGIN PRIVATE KEY----- ...[key body masked]"

    text = _PRIVATE_KEY_RE.sub(private_key, text)
    text = _KNOWN_TOKEN_RE.sub(known, text)
    text = _LITERAL_RE.sub(literal, text)
    return text, count


def _clip(text: str) -> str:
    text = text.rstrip("\r\n")
    return text if len(text) <= MAX_LINE_CHARS else text[:MAX_LINE_CHARS] + " ...[line cut]"


class RepoIndex:
    def __init__(self, root: Path, language: str) -> None:
        self.root = root.resolve()
        self.language = language
        source_exts = set(SOURCE_EXTENSIONS_BY_LANGUAGE.get(language) or CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE.get(language, frozenset()))
        if not source_exts:
            for exts in SOURCE_EXTENSIONS_BY_LANGUAGE.values():
                source_exts |= exts
        source_exts |= _EXTRA_SOURCE_EXTS.get(language, frozenset())
        self.source_exts = frozenset(source_exts)
        self._files: dict[bool, list[tuple[str, str]]] = {}
        self._cache: dict[str, list[str] | None] = {}

    def files(self, *, with_output: bool = False) -> list[tuple[str, str]]:
        if with_output not in self._files:
            skip = _SKIP_DIRS - _OUTPUT_DIRS if with_output else _SKIP_DIRS
            found: list[tuple[str, str]] = []
            for current, dirs, names in os.walk(self.root, followlinks=False):
                dirs[:] = sorted(d for d in dirs if d not in skip)
                for name in sorted(names):
                    if name in _SKIP_FILES or name.endswith(".min.js"):
                        continue
                    suffix = PurePosixPath(name).suffix.lower()
                    if suffix in self.source_exts:
                        kind = "src"
                    elif suffix in _CONFIG_EXTS:
                        kind = "cfg"
                    elif suffix in _DOC_EXTS:
                        kind = "doc"
                    else:
                        continue
                    rel = (Path(current) / name).relative_to(self.root).as_posix()
                    found.append((rel, kind))
            self._files[with_output] = found
        return self._files[with_output]

    def lines(self, rel_path: str) -> list[str] | None:
        if rel_path in self._cache:
            return self._cache[rel_path]
        result: list[str] | None = None
        candidate = self.root / rel_path
        try:
            resolved = candidate.resolve()
            resolved.relative_to(self.root)
            if not candidate.is_symlink() and resolved.is_file() and resolved.stat().st_size <= MAX_READ_BYTES:
                data = resolved.read_bytes()
                if b"\0" not in data[:8192]:
                    result = data.decode("utf-8", errors="replace").splitlines()
        except (OSError, ValueError):
            result = None
        self._cache[rel_path] = result
        return result

    def ancestors(self, rel_path: str) -> list[str]:
        parts = PurePosixPath(rel_path).parts[:-1]
        return ["/".join(parts[:i]) for i in range(len(parts), -1, -1)]


def _join(directory: str, name: str) -> str:
    return f"{directory}/{name}" if directory else name


def _code_lines(lines: list[str], start: int, end: int, target: int) -> list[str]:
    return [f"{'>>' if n == target else '  '} {n:>6} | {_clip(lines[n - 1])}" for n in range(start, end + 1)]


class _Section:
    def __init__(self, title: str, lines: list[str], *, anchor: int | None = None, note: str = "") -> None:
        self.title = title
        self.lines = list(lines)
        self.anchor = anchor
        self.note = note
        self.omitted = 0

    def size(self) -> int:
        return sum(len(line.encode("utf-8")) + 1 for line in self.render())

    def render(self) -> list[str]:
        out = [f"## {self.title}"]
        if self.note:
            out.append(self.note)
        out.extend(self.lines)
        if self.omitted:
            out.append(f"[{self.omitted} lines omitted to fit the evidence size cap]")
        out.append("")
        return out

    def trim_one(self) -> None:
        if self.anchor is not None and self.anchor > len(self.lines) - 1 - self.anchor:
            self.lines.pop(0)
            self.anchor -= 1
        else:
            self.lines.pop()
        self.omitted += 1


def _fit(header: list[str], sections: list[_Section], plan: list[tuple[_Section, int]], cap: int) -> tuple[str, bool]:
    header_size = sum(len(line.encode("utf-8")) + 1 for line in header)
    trimmed = False
    total = header_size + sum(s.size() for s in sections)
    for section, floor in plan:
        while total > cap and len(section.lines) > floor:
            before = section.size()
            section.trim_one()
            total += section.size() - before
            trimmed = True
    text = "\n".join(header + [line for s in sections for line in s.render()])
    data = text.encode("utf-8")
    if len(data) > cap:
        text = data[: cap - 40].decode("utf-8", errors="ignore") + "\n[evidence truncated at size cap]\n"
        trimmed = True
    return text, trimmed


def _window_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    lines = index.lines(item["file"])
    line = item["line"]
    if lines is None:
        return _Section(f"Code window: {item['file']}", [], note="The file is missing, binary or larger than 1 MB at this commit.")
    if not lines:
        return _Section(f"Code window: {item['file']}", [], note="The file is empty.")
    if line < 1 or line > len(lines):
        end = min(len(lines), 2 * WINDOW_RADIUS + 1)
        note = f"Reported line {line} is outside the file ({len(lines)} lines); showing lines 1-{end}."
        return _Section(f"Code window: {item['file']}", _code_lines(lines, 1, end, -1), note=note)
    start, end = max(1, line - WINDOW_RADIUS), min(len(lines), line + WINDOW_RADIUS)
    return _Section(
        f"Code window: {item['file']} lines {start}-{end} (>> marks line {line})",
        _code_lines(lines, start, end, line),
        anchor=line - start,
    )


def _search_term(item: dict[str, Any]) -> str:
    if item.get("kind") == "file":
        path = PurePosixPath(item["file"])
        stem = path.stem
        if stem in {"index", "__init__", "main", "mod", "lib"} and path.parent.name:
            return path.parent.name
        return stem
    return str(item.get("symbol") or "")


def _occurrence_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    term = _search_term(item)
    title = "Occurrences of the symbol elsewhere in the repository"
    if not term:
        return _Section(title, [], note="No symbol was reported, so no search was run.")
    pattern = re.compile(rf"(?<![{_IDENT_CHARS}]){re.escape(term)}(?![{_IDENT_CHARS}])")
    buckets: dict[int, list[str]] = defaultdict(list)
    counts = {"non_test": 0, "test": 0, "doc": 0, "output": 0}
    non_test_files: set[str] = set()
    for rel, kind in index.files(with_output=True):
        lines = index.lines(rel)
        if not lines:
            continue
        test_path = is_test_path(rel)
        output = any(part in _OUTPUT_DIRS for part in PurePosixPath(rel).parts[:-1])
        for number, text in enumerate(lines, 1):
            if term not in text or not pattern.search(text):
                continue
            if rel == item["file"] and number == item["line"]:
                continue
            if kind == "doc":
                counts["doc"] += 1
                continue
            if output:
                counts["output"] += 1
                bucket, tag = 4, "[out] "
            elif test_path:
                counts["test"] += 1
                bucket, tag = 3, "[test]"
            else:
                counts["non_test"] += 1
                non_test_files.add(rel)
                bucket = 1 if kind == "src" else 2
                tag = "[src] " if kind == "src" else "[cfg] "
            if rel == item["file"]:
                bucket = 0
            buckets[bucket].append(f"{tag} {rel}:{number}: {_clip(text.strip())}")
    ordered = [line for b in sorted(buckets) for line in buckets[b]]
    shown = ordered[:MAX_OCCURRENCE_LINES]
    note = (
        f"Search: whole-word `{term}` in source, config and template files (tests included; documentation counted only). "
        f"The reported definition line is excluded. Found {counts['non_test']} non-test occurrences in {len(non_test_files)} file(s), "
        f"{counts['test']} in test paths, {counts['doc']} in documentation, {counts['output']} in folders named build, dist, target "
        f"or coverage. Showing {len(shown)}; same-file lines first, then other non-test source, config, test paths and those folders. "
        "Tags: [src] non-test source, [cfg] non-test config or template, [test] test path, [out] a folder named build, dist, "
        "target or coverage, which may hold real code or a generated copy of it; a generated copy is not a use. "
        "A match can be an unrelated identifier with the same name."
    )
    if len(ordered) > len(shown):
        note += f" {len(ordered) - len(shown)} further occurrences not shown."
    return _Section(title, shown, note=note)


def _section_block(lines: list[str], header_re: re.Pattern[str]) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    inside = False
    for number, text in enumerate(lines, 1):
        stripped = text.strip()
        if _TOML_HEADER_RE.match(stripped):
            inside = bool(header_re.match(stripped))
            if inside:
                out.append((number, stripped))
            continue
        if inside and stripped and not stripped.startswith("#"):
            out.append((number, stripped))
    return out


_PYPROJECT_SECTIONS = re.compile(
    r"^\[(project|project\.scripts|project\.gui-scripts|project\.entry-points(\.[^\]]+)?|tool\.poetry|tool\.poetry\.scripts|tool\.poetry\.plugins(\.[^\]]+)?)\]$"
)
_SETUP_CFG_SECTIONS = re.compile(r"^\[(metadata|options\.entry_points)\]$")
_PY_METADATA_KEYS = re.compile(r"""^(name\s*=|[\w.\-"']+\s*=\s*["'][\w.\-]+:[\w.]+)""")
_TOML_HEADER_RE = re.compile(r"""^\[\[?[A-Za-z0-9_.\-"' ]+\]\]?\s*(#.*)?$""")


def _python_hints(index: RepoIndex, item: dict[str, Any]) -> list[str]:
    hints: list[str] = []
    symbol = str(item.get("symbol") or "")
    for directory in index.ancestors(item["file"]):
        for name, header_re in (("pyproject.toml", _PYPROJECT_SECTIONS), ("setup.cfg", _SETUP_CFG_SECTIONS)):
            rel = _join(directory, name)
            lines = index.lines(rel)
            if lines is None:
                continue
            for number, text in _section_block(lines, header_re)[:30]:
                if _TOML_HEADER_RE.match(text) or _PY_METADATA_KEYS.match(text) or (symbol and symbol in text):
                    hints.append(f"{rel}:{number}: {_clip(text)}")
        rel = _join(directory, "setup.py")
        lines = index.lines(rel)
        if lines is not None:
            for number, text in enumerate(lines, 1):
                if re.search(r"\bname\s*=|entry_points|console_scripts", text) or (symbol and symbol in text):
                    hints.append(f"{rel}:{number}: {_clip(text.strip())}")
                    if len(hints) > 40:
                        break
    if not hints:
        hints.append("No pyproject.toml, setup.cfg or setup.py found above this file: no packaging metadata or entry points.")
    hints.extend(_dunder_all_hints(index, item, symbol))
    return hints


def _dunder_all_hints(index: RepoIndex, item: dict[str, Any], symbol: str) -> list[str]:
    candidates = [item["file"]]
    for directory in index.ancestors(item["file"]):
        init = _join(directory, "__init__.py")
        if index.lines(init) is None:
            break
        if init not in candidates:
            candidates.append(init)
    hints: list[str] = []
    for rel in candidates:
        lines = index.lines(rel) or []
        for number, text in enumerate(lines, 1):
            if not re.match(r"\s*__all__\s*(\+?=|:)", text):
                continue
            block = [text]
            depth = text.count("[") + text.count("(") - text.count("]") - text.count(")")
            follow = number
            while depth > 0 and follow < len(lines) and follow - number < 200:
                block.append(lines[follow])
                depth += lines[follow].count("[") + lines[follow].count("(") - lines[follow].count("]") - lines[follow].count(")")
                follow += 1
            listed = bool(symbol) and bool(re.search(rf"['\"]{re.escape(symbol)}['\"]", "\n".join(block)))
            hints.append(f"{rel}:{number}: __all__ defined (lines {number}-{max(number, follow)}); `{symbol}` listed: {'yes' if listed else 'no'}")
    if not hints:
        hints.append("No __all__ in the file or its package __init__.py files.")
    return hints


_PACKAGE_JSON_FIELDS = ("name", "private", "main", "module", "types", "typings", "bin", "exports", "workspaces")


def _js_hints(index: RepoIndex, item: dict[str, Any]) -> list[str]:
    hints: list[str] = []
    for directory in index.ancestors(item["file"]):
        rel = _join(directory, "package.json")
        lines = index.lines(rel)
        if lines is None:
            continue
        try:
            data = json.loads("\n".join(lines))
        except json.JSONDecodeError:
            hints.append(f"{rel}: not valid JSON")
            continue
        if not isinstance(data, dict):
            continue
        for field in _PACKAGE_JSON_FIELDS:
            if field in data:
                value = json.dumps(data[field], ensure_ascii=False, separators=(",", ":"))
                hints.append(f"{rel}: {field} = {value[:400]}{' ...' if len(value) > 400 else ''}")
        if not any(field in data for field in _PACKAGE_JSON_FIELDS):
            hints.append(f"{rel}: no name, main, module, types, bin, exports or workspaces fields")
    if not hints:
        hints.append("No package.json found above this file.")
    return hints


def _go_hints(index: RepoIndex, item: dict[str, Any]) -> list[str]:
    hints: list[str] = []
    symbol = str(item.get("symbol") or "")
    for directory in index.ancestors(item["file"]):
        rel = _join(directory, "go.mod")
        lines = index.lines(rel)
        if lines is None:
            continue
        for number, text in enumerate(lines, 1):
            if text.startswith("module "):
                hints.append(f"{rel}:{number}: {_clip(text.strip())}")
        break
    lines = index.lines(item["file"]) or []
    package = next((t.strip() for t in lines if t.startswith("package ")), "")
    hints.append(f"package clause: {package or 'not found'}")
    if package == "package main":
        hints.append("This is package main: its identifiers cannot be imported by other modules.")
    if symbol:
        exported = symbol[:1].isupper()
        hints.append(f"identifier `{symbol}` is {'exported (starts with an upper-case letter)' if exported else 'unexported'}")
    internal = "internal" in PurePosixPath(item["file"]).parts
    hints.append(f"path has an internal/ segment: {'yes (importable only inside this module tree)' if internal else 'no'}")
    return hints


def _rust_hints(index: RepoIndex, item: dict[str, Any]) -> list[str]:
    hints: list[str] = []
    for directory in index.ancestors(item["file"]):
        rel = _join(directory, "Cargo.toml")
        lines = index.lines(rel)
        if lines is None:
            continue
        for number, text in enumerate(lines, 1):
            stripped = text.strip()
            if stripped.startswith(("name =", "publish =", "crate-type", "[lib]", "[[bin]]")):
                hints.append(f"{rel}:{number}: {_clip(stripped)}")
        has_lib = index.lines(_join(directory, "src/lib.rs")) is not None
        has_main = index.lines(_join(directory, "src/main.rs")) is not None
        hints.append(f"crate layout: src/lib.rs={'yes' if has_lib else 'no'}, src/main.rs={'yes' if has_main else 'no'}")
        break
    lines = index.lines(item["file"]) or []
    line_no = int(item.get("line") or 0)
    if 1 <= line_no <= len(lines):
        src_line = lines[line_no - 1].strip()
        is_pub = src_line.startswith("pub ") and not src_line.startswith(("pub(crate)", "pub(super)", "pub(in "))
        hints.append(f"definition visibility: {'pub (unrestricted)' if is_pub else 'private or crate-restricted'}")
    return hints


def _surface_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    language = item["language"]
    lines = [f"definition file is in a test path: {'yes' if is_test_path(item['file']) else 'no'}"]
    if language == "python":
        lines.extend(_python_hints(index, item))
    elif language in {"typescript", "javascript"}:
        lines.extend(_js_hints(index, item))
    elif language == "go":
        lines.extend(_go_hints(index, item))
    elif language == "rust":
        lines.extend(_rust_hints(index, item))
    return _Section("Package surface hints", lines)


_FUNCTION_NAME_RES = (
    re.compile(r"\b(?:def|fn|function\*?)\s+([A-Za-z_$][\w$]*)"),
    re.compile(r"\bfunc\s+(?:\([^)]*\)\s*)?([A-Za-z_]\w*)"),
    re.compile(r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\b|function\b|\(|[\w$]+\s*=>)"),
    re.compile(r"^\s*(?:(?:public|private|protected|static|async|override|get|set)\s+)*([A-Za-z_$][\w$]*)\s*(?:<[^>]*>)?\([^;]*$"),
)


def _python_enclosing(lines: list[str], target: int) -> tuple[int, int] | None:
    try:
        tree = ast.parse("\n".join(lines))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    best: tuple[int, int] | None = None
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        start = min([node.lineno] + [d.lineno for d in node.decorator_list])
        end = getattr(node, "end_lineno", None) or node.lineno
        if start <= target <= end and (best is None or start > best[0]):
            best = (start, end)
    return best


def _brace_block_end(lines: list[str], header: int) -> int | None:
    depth = 0
    opened = False
    for index in range(header, min(len(lines), header + 3000)):
        text = _STRING_RE.sub('""', lines[index]).split("//", 1)[0]
        if not opened and ";" in text.split("{", 1)[0]:
            return None
        for char in text:
            if char == "{":
                depth += 1
                opened = True
            elif char == "}":
                depth -= 1
            if opened and depth == 0:
                return index
        if not opened and index - header > 6:
            return None
    return None


def _brace_enclosing(lines: list[str], target: int, language: str) -> tuple[int, int] | None:
    header_re = _HEADER_RES.get(language, _GENERIC_HEADER_RE)
    target_index = target - 1
    for index in range(target_index, max(-1, target_index - 1000), -1):
        text = lines[index]
        if _CONTROL_RE.match(text) or not header_re.search(text):
            continue
        end = _brace_block_end(lines, index)
        if end is not None and end >= target_index:
            return index + 1, end + 1
    return None


def _function_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Enclosing function"
    lines = index.lines(item["file"])
    line = item["line"]
    if not lines or line < 1 or line > len(lines):
        return _Section(title, [], note="Not available: the file or the reported line is missing.")
    if item["language"] == "python" and item["file"].endswith((".py", ".pyi")):
        span, method = _python_enclosing(lines, line), "Python syntax tree"
    else:
        span, method = _brace_enclosing(lines, line, item["language"]), "brace-matching heuristic"
    if span is None:
        return _Section(title, [], note="No enclosing function found (module-level code or unsupported syntax); use the code window.")
    start, end = span
    note = f"Found with the {method}: lines {start}-{end}."
    if end - start + 1 > MAX_FUNCTION_LINES:
        start = max(start, min(line - MAX_FUNCTION_LINES // 2, end - MAX_FUNCTION_LINES + 1))
        end = start + MAX_FUNCTION_LINES - 1
        note += f" Longer than {MAX_FUNCTION_LINES} lines; showing lines {start}-{end}."
    return _Section(f"{title}: {item['file']} lines {start}-{end}", _code_lines(lines, start, end, line), anchor=line - start, note=note)


def _function_span(index: RepoIndex, rel: str, line: int, language: str) -> tuple[int, int] | None:
    lines = index.lines(rel)
    if not lines or line < 1 or line > len(lines):
        return None
    if language == "python" and rel.endswith((".py", ".pyi")):
        return _python_enclosing(lines, line)
    return _brace_enclosing(lines, line, language)


def _function_name(lines: list[str], span: tuple[int, int]) -> str:
    for text in lines[span[0] - 1 : span[1]][:12]:
        for pattern in _FUNCTION_NAME_RES:
            if match := pattern.search(text):
                return match.group(1)
    return ""


def _head_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    lines = index.lines(item["file"]) or []
    end = min(len(lines), MAX_HEAD_LINES)
    return _Section(f"Start of the file: {item['file']} lines 1-{end}", _code_lines(lines, 1, end, item["line"]))


def _callers_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Callers of the enclosing function"
    span = _function_span(index, item["file"], item["line"], item["language"])
    name = _function_name(index.lines(item["file"]) or [], span) if span else ""
    if not name:
        return _Section(title, [], note="No named enclosing function, so no search was run.")
    pattern = re.compile(rf"(?<![{_IDENT_CHARS}]){re.escape(name)}(?![{_IDENT_CHARS}])")
    sites: list[tuple[bool, str, int]] = []
    for rel, kind in index.files():
        if kind != "src":
            continue
        for number, text in enumerate(index.lines(rel) or [], 1):
            if name in text and pattern.search(text) and not (rel == item["file"] and span[0] <= number <= span[1]):
                sites.append((is_test_path(rel), rel, number))
    sites.sort()
    shown: list[str] = []
    seen: set[tuple[str, int]] = set()
    for _test, rel, number in sites:
        if len(seen) == MAX_CALL_SITES:
            break
        lines = index.lines(rel) or []
        start, end = _function_span(index, rel, number, item["language"]) or (max(1, number - 5), min(len(lines), number + 5))
        if (rel, start) in seen:
            continue
        seen.add((rel, start))
        if end - start >= MAX_CALLER_LINES:
            start = max(start, min(number - MAX_CALLER_LINES // 2, end - MAX_CALLER_LINES + 1))
            end = start + MAX_CALLER_LINES - 1
        shown += [f"-- {rel} lines {start}-{end} (>> marks line {number})", *_code_lines(lines, start, end, number)]
    note = (
        f"Search: whole-word `{name}` in source files, {len(sites)} match(es) outside the function itself; code around "
        f"{len(seen)} of them follows, non-test files first. A match can be an unrelated identifier with the same name."
    )
    return _Section(title, shown, note=note)


def _header(item: dict[str, Any]) -> list[str]:
    lines = [
        f"# Evidence for item {item['item_id']}",
        f"evidence_format: {EVIDENCE_FORMAT}",
        f"category: {item['category']}",
        f"language: {item['language']}",
        f"repo: {item['repo']} at commit {item['commit_sha']}",
        f"file: {item['file']}",
        f"line: {item['line'] if item['line'] > 0 else 'not reported'}",
    ]
    if item["category"] == DEAD_CODE:
        lines += [f"kind: {item['kind']}", f"symbol: {item['symbol'] or '(none)'}"]
    else:
        lines.append(f"family: {item['family']}")
    lines += [f"claim: {item['claim']}", f"permalink: {item['permalink']}", ""]
    return lines


CLOUD_LANGUAGES = frozenset(CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE)
MAX_BLOCK_LINES = 200
MAX_DEFINITION_LINES = 30
MAX_VALUE_DEFINITIONS = 12
MAX_CALLERS_PER_VALUE = 4
MAX_RELATED_BLOCKS = 8
MAX_RELATED_BLOCK_LINES = 40
MAX_SETTINGS_BLOCKS = 4
_EXAMPLE_DIR_PARTS = frozenset({"example", "examples", "demo", "demos", "sample", "samples", "test", "tests", "testing",
                                "fixture", "fixtures", "testdata", "e2e", "integration"})
_TFVARS_RE = re.compile(r"(^terraform\.tfvars$|\.auto\.tfvars$|\.tfvars$)")


class _TfFile:
    def __init__(self, lines: list[str]) -> None:
        self.lines = lines
        self.depths = terraform_hcl.line_start_depths("\n".join(lines))
        self.blocks = terraform_hcl.top_level_blocks(lines, self.depths)


def _tf_file(index: RepoIndex, rel: str) -> _TfFile | None:
    cache = index.__dict__.setdefault("_tf_files", {})
    if rel not in cache:
        lines = index.lines(rel)
        cache[rel] = _TfFile(lines) if lines is not None else None
    return cache[rel]


def _directory(rel: str) -> str:
    parent = str(PurePosixPath(rel).parent)
    return "" if parent == "." else parent


def _tf_directory_files(index: RepoIndex, directory: str) -> list[str]:
    by_directory = index.__dict__.get("_tf_by_directory")
    if by_directory is None:
        by_directory = defaultdict(list)
        for rel, _ in index.files():
            if rel.endswith(".tf"):
                by_directory[_directory(rel)].append(rel)
        index.__dict__["_tf_by_directory"] = by_directory
    return by_directory.get(directory, [])


def _module_callers(index: RepoIndex) -> dict[str, list[tuple[str, tuple[int, int]]]]:
    """Directory of a local module -> the module blocks in this repository whose source is a relative path to it."""
    cache = index.__dict__.get("_tf_callers")
    if cache is not None:
        return cache
    cache = defaultdict(list)
    for rel, _ in index.files():
        if not rel.endswith(".tf"):
            continue
        tf = _tf_file(index, rel)
        if tf is None:
            continue
        for span in tf.blocks:
            header = terraform_hcl.block_header(tf.lines[span[0] - 1])
            if not header or header[0] != "module":
                continue
            source = terraform_hcl.module_source(tf.lines, tf.depths, span)
            if not source.startswith(("./", "../")):
                continue
            target = os.path.normpath(os.path.join(_directory(rel) or ".", source.split("?", 1)[0].split("//", 1)[0]))
            if target == ".." or target.startswith("../"):
                continue
            cache["" if target == "." else target.replace(os.sep, "/")].append((rel, span))
    index.__dict__["_tf_callers"] = cache
    return cache


def _tf_block_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Enclosing Terraform block"
    tf = _tf_file(index, item["file"])
    line = item["line"]
    if tf is None or line < 1 or line > len(tf.lines):
        return _Section(title, [], note="Not available: the file or the reported line is missing.")
    span = terraform_hcl.enclosing_block(tf.lines, tf.depths, line)
    if span is None:
        return _Section(title, [], note="The line is not inside a top-level block; use the code window.")
    start, end = span
    note = f"The whole top-level block: lines {start}-{end}."
    if end - start + 1 > MAX_BLOCK_LINES:
        start = max(start, min(line - MAX_BLOCK_LINES // 2, end - MAX_BLOCK_LINES + 1))
        end = start + MAX_BLOCK_LINES - 1
        note += f" Longer than {MAX_BLOCK_LINES} lines; showing lines {start}-{end}."
    return _Section(f"{title}: {item['file']} lines {start}-{end}", _code_lines(tf.lines, start, end, line), anchor=line - start, note=note)


def _span_lines(tf: _TfFile, rel: str, span: tuple[int, int], cap: int, marks: set[int] = frozenset()) -> list[str]:
    start, end = span
    shown_end = min(end, start + cap - 1)
    out = [f"-- {rel} lines {start}-{end}" + (f" (first {cap} shown)" if shown_end < end else "")]
    out += [f"{'>>' if n in marks else '  '} {n:>6} | {_clip(tf.lines[n - 1])}" for n in range(start, shown_end + 1)]
    return out


def _variable_definition(index: RepoIndex, directory: str, name: str) -> list[str]:
    for rel in _tf_directory_files(index, directory):
        tf = _tf_file(index, rel)
        if tf is None:
            continue
        for span in tf.blocks:
            header = terraform_hcl.block_header(tf.lines[span[0] - 1])
            if header and header[0] == "variable" and header[1] == [name]:
                return _span_lines(tf, rel, span, MAX_DEFINITION_LINES)
    return [f"-- variable `{name}`: no definition in {directory or 'the repository root'}"]


def _local_definition(index: RepoIndex, directory: str, name: str) -> list[str]:
    for rel in _tf_directory_files(index, directory):
        tf = _tf_file(index, rel)
        if tf is None:
            continue
        for span in tf.blocks:
            header = terraform_hcl.block_header(tf.lines[span[0] - 1])
            if not header or header[0] != "locals":
                continue
            at = terraform_hcl.attribute_lines(tf.lines, tf.depths, span).get(name)
            if at:
                return _span_lines(tf, rel, terraform_hcl.attribute_span(tf.lines, tf.depths, at, span[1]), MAX_DEFINITION_LINES)
    return [f"-- local `{name}`: no definition in {directory or 'the repository root'}"]


def _variable_settings(index: RepoIndex, directory: str, name: str) -> list[str]:
    """What sets the variable: .tfvars files in the module's folder and module blocks in this repository that call it."""
    out: list[str] = []
    pattern = re.compile(rf"^\s*{re.escape(name)}\s*=(?!=)")
    for rel, _ in index.files():
        if _directory(rel) != directory or not _TFVARS_RE.search(PurePosixPath(rel).name):
            continue
        for number, text in enumerate(index.lines(rel) or [], 1):
            if pattern.match(text):
                out.append(f"   {rel}:{number}: {_clip(text.strip())}")
    callers = _module_callers(index).get(directory, [])
    for rel, span in callers[:MAX_CALLERS_PER_VALUE]:
        tf = _tf_file(index, rel)
        at = terraform_hcl.attribute_lines(tf.lines, tf.depths, span).get(name) if tf else None
        if at:
            first, last = terraform_hcl.attribute_span(tf.lines, tf.depths, at, span[1])
            shown = [f"   {rel}:{n}: {_clip(tf.lines[n - 1].strip())}" for n in range(first, min(last, first + 5) + 1)]
            out += [f"   module block at {rel}:{span[0]} passes:", *shown]
        else:
            out.append(f"   module block at {rel}:{span[0]} does not set `{name}`, so the variable's default applies there")
    if len(callers) > MAX_CALLERS_PER_VALUE:
        out.append(f"   {len(callers) - MAX_CALLERS_PER_VALUE} further module blocks call this folder")
    return out


def _tf_values_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Variables and locals the block reads"
    tf = _tf_file(index, item["file"])
    span = terraform_hcl.enclosing_block(tf.lines, tf.depths, item["line"]) if tf and 1 <= item["line"] <= len(tf.lines) else None
    if span is None:
        return _Section(title, [], note="No enclosing block, so no values were looked up.")
    directory = _directory(item["file"])
    refs: list[tuple[str, str]] = []
    header = terraform_hcl.block_header(tf.lines[span[0] - 1])
    if header and header[0] == "variable" and len(header[1]) == 1:
        refs.append(("var", header[1][0]))
    for number in range(span[0], span[1] + 1):
        for kind, name in terraform_hcl.REFERENCE_RE.findall(tf.lines[number - 1]):
            if (kind, name) not in refs:
                refs.append((kind, name))
    shown: list[str] = []
    for kind, name in refs[:MAX_VALUE_DEFINITIONS]:
        if kind == "var":
            shown += _variable_definition(index, directory, name)
            settings = _variable_settings(index, directory, name)
            shown += settings or [f"   nothing in this repository sets `{name}`: no .tfvars entry in this folder and no module block calls this folder"]
        else:
            shown += _local_definition(index, directory, name)
    note = (
        f"{len(refs)} distinct var.* and local.* reference(s) in the block; definitions from the same folder (one Terraform module) follow, "
        "each variable with what sets it: .tfvars files in the folder and module blocks in this repository whose source is this folder. "
        "References inside those definitions are not followed. A caller outside this repository can pass any value."
    )
    if len(refs) > MAX_VALUE_DEFINITIONS:
        note += f" {len(refs) - MAX_VALUE_DEFINITIONS} further references not shown."
    return _Section(title, shown, note=note)


def _tf_related_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Other blocks in this module that refer to the same resource"
    tf = _tf_file(index, item["file"])
    span = terraform_hcl.enclosing_block(tf.lines, tf.depths, item["line"]) if tf and 1 <= item["line"] <= len(tf.lines) else None
    header = terraform_hcl.block_header(tf.lines[span[0] - 1]) if span else None
    name = terraform_hcl.address(*header) if header else ""
    if not name or header[0] == "variable":
        return _Section(title, [], note="The claim is not inside a resource, data or module block, so no search was run.")
    pattern = re.compile(rf"(?<![\w.]){re.escape(name)}(?![\w-])")
    shown: list[str] = []
    found = 0
    for rel in _tf_directory_files(index, _directory(item["file"])):
        other = _tf_file(index, rel)
        if other is None:
            continue
        for block in other.blocks:
            if rel == item["file"] and block == span:
                continue
            marks = {n for n in range(block[0], block[1] + 1) if name in other.lines[n - 1] and pattern.search(other.lines[n - 1])}
            if not marks:
                continue
            found += 1
            if found <= MAX_RELATED_BLOCKS:
                shown += _span_lines(other, rel, block, MAX_RELATED_BLOCK_LINES, marks)
    note = (
        f"Search: `{name}` in the .tf files of this folder; {found} other block(s) refer to it, {min(found, MAX_RELATED_BLOCKS)} shown, "
        ">> marks the referring lines. Settings kept in separate resources (public access blocks, encryption, logging, policies, "
        "rules) attach to a resource this way. Blocks in other folders are not searched."
    )
    return _Section(title, shown, note=note)


def _tf_settings_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Terraform and provider settings"
    directory = _directory(item["file"])
    shown: list[str] = []
    blocks = 0
    for folder in dict.fromkeys([directory, ""]):
        for rel in _tf_directory_files(index, folder):
            tf = _tf_file(index, rel)
            if tf is None:
                continue
            for span in tf.blocks:
                header = terraform_hcl.block_header(tf.lines[span[0] - 1])
                if header and header[0] in ("terraform", "provider") and blocks < MAX_SETTINGS_BLOCKS:
                    shown += _span_lines(tf, rel, span, MAX_DEFINITION_LINES)
                    blocks += 1
    note = ("terraform and provider blocks of this folder, then of the repository root: the provider versions they require "
            "decide some defaults and backends show a configuration that is applied directly.")
    if not shown:
        note = "No terraform or provider block in this folder or the repository root."
    return _Section(title, shown, note=note)


def _cloud_path_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    parts = [p.lower() for p in PurePosixPath(item["file"]).parts[:-1]]
    example = sorted(set(parts) & _EXAMPLE_DIR_PARTS)
    directory = _directory(item["file"])
    lines = [
        f"file is under a test, example or fixture folder: {'yes (' + ', '.join(example) + ')' if example else 'no'}",
        f"file name marks a test: {'yes' if is_test_path(item['file']) and not example else 'no'}",
    ]
    if item["file"].endswith(".tf"):
        callers = _module_callers(index).get(directory, [])
        listed = ", ".join(f"{rel}:{span[0]}" for rel, span in callers[:6]) + (" ..." if len(callers) > 6 else "")
        lines.append(f"module blocks in this repository whose source is this folder: {len(callers)}" + (f" ({listed})" if callers else ""))
        tfvars = [rel for rel, _ in index.files() if _directory(rel) == directory and _TFVARS_RE.search(PurePosixPath(rel).name)]
        lines.append(f".tfvars files in this folder: {', '.join(tfvars[:6]) if tfvars else 'none'}")
    return _Section("Location hints", lines)


def _yaml_document_section(index: RepoIndex, item: dict[str, Any]) -> _Section:
    title = "Enclosing YAML document"
    lines = index.lines(item["file"])
    line = item["line"]
    if not lines or line < 1 or line > len(lines):
        return _Section(title, [], note="Not available: the file or the reported line is missing.")
    start = next((n + 1 for n in range(line - 1, 0, -1) if lines[n - 1].strip() == "---"), 1)
    end = next((n - 1 for n in range(line + 1, len(lines) + 1) if lines[n - 1].strip() == "---"), len(lines))
    note = f"The document between `---` separators: lines {start}-{end}."
    if end - start + 1 > MAX_BLOCK_LINES:
        start = max(start, min(line - MAX_BLOCK_LINES // 2, end - MAX_BLOCK_LINES + 1))
        end = start + MAX_BLOCK_LINES - 1
        note += f" Longer than {MAX_BLOCK_LINES} lines; showing lines {start}-{end}."
    return _Section(f"{title}: {item['file']} lines {start}-{end}", _code_lines(lines, start, end, line), anchor=line - start, note=note)


def _cloud_sections(index: RepoIndex, item: dict[str, Any], window: _Section) -> tuple[list[_Section], list[tuple[_Section, int]]]:
    """Evidence for a configuration claim: the block it is about, the values that block reads and what sets them, the
    other blocks that configure the same resource, the provider settings, and where the file sits."""
    path = _cloud_path_section(index, item)
    if item["file"].endswith(".tf"):
        block, values = _tf_block_section(index, item), _tf_values_section(index, item)
        related, settings = _tf_related_section(index, item), _tf_settings_section(index, item)
        sections = [window, block, values, related, settings, path]
        plan = [(window, 21), (related, 80), (values, 80), (settings, 20), (block, 81), (related, 0), (values, 0),
                (settings, 0), (window, 0), (block, 0), (path, 0)]
        return sections, plan
    if item["file"].lower().endswith((".yaml", ".yml")):
        document = _yaml_document_section(index, item)
        return [window, document, path], [(window, 21), (document, 81), (window, 0), (document, 0), (path, 0)]
    head = _head_section(index, item)
    return [window, head, path], [(head, 0), (window, 0), (path, 0)]


def render_item_evidence(index: RepoIndex, item: dict[str, Any], cap: int = MAX_EVIDENCE_BYTES) -> tuple[str, bool]:
    window = _window_section(index, item)
    if item["category"] != DEAD_CODE and item["language"] in CLOUD_LANGUAGES:
        sections, plan = _cloud_sections(index, item, window)
        cap = MAX_SECURITY_EVIDENCE_BYTES if cap == MAX_EVIDENCE_BYTES else cap
    elif item["category"] == DEAD_CODE:
        occurrences = _occurrence_section(index, item)
        surface = _surface_section(index, item)
        sections = [window, occurrences, surface]
        plan = [(window, 21), (occurrences, 25), (surface, 10), (occurrences, 0), (window, 0), (surface, 0)]
    else:
        function, callers = _function_section(index, item), _callers_section(index, item)
        head = _head_section(index, item)
        sections = [window, function, callers, head]
        plan = [(callers, 120), (window, 21), (function, 81), (callers, 0), (head, 0), (window, 0), (function, 0)]
        cap = MAX_SECURITY_EVIDENCE_BYTES if cap == MAX_EVIDENCE_BYTES else cap
    text, trimmed = _fit(_header(item), sections, plan, cap)
    head, sep, body = text.partition("\n\n")
    body, masked = redact_secret_values(body)
    if masked:
        head += f"\nmasked_values: {masked} credential-shaped value(s) shown as first 4 characters plus length"
    return head + sep + body, trimmed


Cloner = Callable[[str, str, Path], Path]


def _default_clone(repo: str, commit: str, dest: Path) -> Path:
    return clone_repo_at_commit(repo, commit, dest, timeout=300)


def build_evidence(
    items: list[dict[str, Any]],
    out_dir: Path,
    *,
    clone: Cloner = _default_clone,
    force: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        groups[(item["repo"], item["commit_sha"])].append(item)
    failures: list[dict[str, str]] = []
    truncated: set[str] = set()
    for (repo, commit), group in sorted(groups.items()):
        todo = [i for i in group if force or not (out_dir / f"{i['item_id']}.txt").is_file()]
        if not todo:
            continue
        with tempfile.TemporaryDirectory(prefix="evidence-") as tmp:
            try:
                root = clone(repo, commit, Path(tmp) / "repo")
            except (subprocess.SubprocessError, OSError, ValueError) as exc:
                failures.append({"repo": repo, "commit_sha": commit, "error": str(exc)[:300]})
                continue
            index = RepoIndex(root, group[0]["language"])
            for item in sorted(todo, key=lambda i: i["item_id"]):
                text, was_trimmed = render_item_evidence(index, item)
                if was_trimmed:
                    truncated.add(item["item_id"])
                write_text_atomic(out_dir / f"{item['item_id']}.txt", text)
    entries: dict[str, Any] = {}
    for item in items:
        path = out_dir / f"{item['item_id']}.txt"
        if path.is_file():
            entries[item["item_id"]] = {"sha256": sha256_path(path), "bytes": path.stat().st_size}
    return {"entries": entries, "failures": failures, "trimmed_this_run": sorted(truncated)}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Write one bounded, tool-blind evidence file per packet item from a fresh read-only clone."
    )
    parser.add_argument("--packet", required=True, help="packet.jsonl from make_packet.py")
    parser.add_argument("--out-dir", required=True, help="Directory for <item_id>.txt evidence files and index.json")
    parser.add_argument("--force", action="store_true", help="Rebuild evidence files that already exist")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    packet_path = Path(args.packet)
    items = read_packet(packet_path)
    out_dir = Path(args.out_dir)
    result = build_evidence(items, out_dir, force=args.force)
    index = {
        "evidence_format": EVIDENCE_FORMAT,
        "max_bytes": {"dead_code": MAX_EVIDENCE_BYTES, "security": MAX_SECURITY_EVIDENCE_BYTES},
        "packet_sha256": sha256_path(packet_path),
        "items": result["entries"],
        "missing": sorted(i["item_id"] for i in items if i["item_id"] not in result["entries"]),
    }
    index["index_sha256_of_items"] = sha256_text(json.dumps(result["entries"], sort_keys=True))
    write_json_atomic(out_dir / "index.json", index)
    for failure in result["failures"]:
        print(f"clone failed for {failure['repo']}@{failure['commit_sha']}: {failure['error']}", file=sys.stderr)
    print(f"{len(result['entries'])}/{len(items)} evidence files in {out_dir}; {len(index['missing'])} missing")
    return 1 if index["missing"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
