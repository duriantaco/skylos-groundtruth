"""Small, dependency-free reading of Terraform's native HCL syntax for the harness.

It finds top-level blocks and their extent the way Terraform's own scanner separates them: brackets count only in code,
never inside string literals (with nested ${...} and %{...} templates), comments or heredoc bodies. It does not
evaluate expressions. The draw uses it to size a repository; the evidence builder uses it to show a labeler the block a
claim is about and the definitions that block reads.
"""
from __future__ import annotations

import re

_LABEL = r'(?:"([^"]*)"|([A-Za-z_][\w-]*))'
_TWO_LABEL_RE = re.compile(rf"^\s*(resource|data)\s+{_LABEL}\s+{_LABEL}\s*\{{")
_ONE_LABEL_RE = re.compile(rf"^\s*(module|variable|output|provider)\s+{_LABEL}\s*\{{")
_LOCALS_RE = re.compile(r"^\s*locals\s*\{")
ATTRIBUTE_RE = re.compile(r"^\s*([A-Za-z_][\w-]*)\s*=(?!=)")
_HEREDOC_RE = re.compile(r"<<-?([A-Za-z_][\w-]*)[ \t]*$")
_PREFIX = {"data": "data.", "module": "module.", "variable": "var.", "output": "output.", "provider": "provider."}


def line_start_depths(source: str) -> list[int | None]:
    """The bracket depth at the start of each line, or None when the line starts inside a string, comment or heredoc.

    Brackets count only in code: string literals (with nested ${...} and %{...} templates), comments and heredoc bodies
    are skipped, the way Terraform's own HCL scanner reads them."""
    lines = source.split("\n")
    starts: list[int | None] = []
    depth = 0
    stack: list[list] = []  # open strings and templates: ["str"] or ["tpl", brace depth inside the template]
    block_comment = False
    heredoc: str | None = None
    for text in lines:
        if heredoc is not None:
            starts.append(None)
            if text.strip() == heredoc:
                heredoc = None
            continue
        starts.append(depth if not stack and not block_comment else None)
        i = 0
        while i < len(text):
            ch, pair = text[i], text[i : i + 2]
            if block_comment:
                if pair == "*/":
                    block_comment = False
                    i += 2
                    continue
                i += 1
                continue
            if stack and stack[-1][0] == "str":
                if ch == "\\":
                    i += 2
                    continue
                if pair in ("${", "%{"):
                    stack.append(["tpl", 0])
                    i += 2
                    continue
                if ch == '"':
                    stack.pop()
                i += 1
                continue
            if ch == '"':
                stack.append(["str"])
            elif ch == "#" or pair == "//":
                break
            elif pair == "/*":
                block_comment = True
                i += 2
                continue
            elif pair == "<<" and (match := _HEREDOC_RE.match(text, i)):
                heredoc = match.group(1)
                break
            elif ch in "{[(":
                if stack:
                    stack[-1][1] += 1
                else:
                    depth += 1
            elif ch in "}])":
                if stack and stack[-1][1] == 0:
                    stack.pop()
                elif stack:
                    stack[-1][1] -= 1
                else:
                    depth = max(0, depth - 1)
            i += 1
    return starts


def _label(match: re.Match[str], group: int) -> str:
    return match.group(group) if match.group(group) is not None else match.group(group + 1)


def top_level_definitions(source: str) -> list[tuple[int, str, str]]:
    """Top-level Terraform blocks as (line, kind, symbol): every resource, data source, module call, variable, output
    and provider block counts once, and every entry of a locals block counts once. Other blocks (terraform, moved,
    import, check) are not definitions."""
    found: list[tuple[int, str, str]] = []
    lines = source.split("\n")
    in_locals = False
    for number, (text, depth) in enumerate(zip(lines, line_start_depths(source)), 1):
        if depth is None:
            continue
        if depth == 0:
            in_locals = False
            if match := _TWO_LABEL_RE.match(text):
                kind = match.group(1)
                found.append((number, kind, f"{_PREFIX.get(kind, '')}{_label(match, 2)}.{_label(match, 4)}"))
            elif match := _ONE_LABEL_RE.match(text):
                kind = match.group(1)
                found.append((number, kind, f"{_PREFIX[kind]}{_label(match, 2)}"))
            elif match := _LOCALS_RE.match(text):
                in_locals = True
                if entry := ATTRIBUTE_RE.match(text[match.end() :]):
                    found.append((number, "local", f"local.{entry.group(1)}"))
        elif depth == 1 and in_locals and (entry := ATTRIBUTE_RE.match(text)):
            found.append((number, "local", f"local.{entry.group(1)}"))
    return found


_BLOCK_HEADER_RE = re.compile(r'^\s*([A-Za-z_][\w-]*)((?:\s+(?:"[^"]*"|[A-Za-z_][\w-]*))*)\s*\{')
_HEADER_LABEL_RE = re.compile(r'"([^"]*)"|([A-Za-z_][\w-]*)')
_SOURCE_RE = re.compile(r'^\s*source\s*=\s*"([^"]*)"')
REFERENCE_RE = re.compile(r"(?<![\w.])(var|local)\.([A-Za-z_][\w-]*)")


def block_header(text: str) -> tuple[str, list[str]] | None:
    """(block type, labels) when the line opens a block, e.g. ("resource", ["aws_s3_bucket", "logs"])."""
    match = _BLOCK_HEADER_RE.match(text)
    if not match:
        return None
    labels = [m.group(1) if m.group(1) is not None else m.group(2) for m in _HEADER_LABEL_RE.finditer(match.group(2))]
    return match.group(1), labels


def address(kind: str, labels: list[str]) -> str:
    """The name other blocks use to refer to a block, or "" for blocks that cannot be referred to that way."""
    if kind == "resource" and len(labels) == 2:
        return f"{labels[0]}.{labels[1]}"
    if kind == "data" and len(labels) == 2:
        return f"data.{labels[0]}.{labels[1]}"
    if kind == "module" and len(labels) == 1:
        return f"module.{labels[0]}"
    if kind == "variable" and len(labels) == 1:
        return f"var.{labels[0]}"
    return ""


def top_level_blocks(lines: list[str], depths: list[int | None]) -> list[tuple[int, int]]:
    """1-based (first, last) line of every top-level block, in file order."""
    blocks: list[tuple[int, int]] = []
    current: int | None = None
    for number, (text, depth) in enumerate(zip(lines, depths), 1):
        if depth != 0:
            continue
        if current is not None:
            last = number - 1
            while last > current and not lines[last - 1].strip():
                last -= 1
            blocks.append((current, last))
            current = None
        if block_header(text):
            current = number
    if current is not None:
        last = len(lines)
        while last > current and not lines[last - 1].strip():
            last -= 1
        blocks.append((current, last))
    return blocks


def enclosing_block(lines: list[str], depths: list[int | None], line: int) -> tuple[int, int] | None:
    for first, last in top_level_blocks(lines, depths):
        if first <= line <= last:
            return first, last
    return None


def attribute_lines(lines: list[str], depths: list[int | None], span: tuple[int, int], depth: int = 1) -> dict[str, int]:
    """Attribute name -> line for the attributes written directly in a block (one level inside it)."""
    found: dict[str, int] = {}
    for number in range(span[0] + 1, span[1] + 1):
        if depths[number - 1] == depth and (match := ATTRIBUTE_RE.match(lines[number - 1])):
            found.setdefault(match.group(1), number)
    return found


def attribute_span(lines: list[str], depths: list[int | None], start: int, end: int) -> tuple[int, int]:
    """An attribute that starts at `start` runs until the next line back at its depth, within `end`."""
    depth = depths[start - 1]
    last = start
    for number in range(start + 1, end + 1):
        if depths[number - 1] is not None and depths[number - 1] <= depth:
            break
        last = number
    return start, last


def module_source(lines: list[str], depths: list[int | None], span: tuple[int, int]) -> str:
    for number in range(span[0] + 1, span[1] + 1):
        if depths[number - 1] == 1 and (match := _SOURCE_RE.match(lines[number - 1])):
            return match.group(1)
    return ""


def annotate_block_lines(findings: list[dict], repo_dir) -> None:
    """Add `block_line`, the first line of the top-level block that holds the finding, to findings in .tf files.

    Tools print different lines for one weakness of one block: the block header, or the attribute inside it. The claim
    is about the block, so packets anchor Terraform claims there. The reported `line` is kept as it was."""
    from pathlib import Path

    root = Path(repo_dir)
    parsed: dict[str, list[tuple[int, int]] | None] = {}
    for finding in findings:
        rel = str(finding.get("file") or "")
        line = finding.get("line")
        if not rel.endswith(".tf") or not isinstance(line, int) or line < 1:
            continue
        if rel not in parsed:
            path = root / rel
            try:
                text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() and not path.is_symlink() else None
            except OSError:
                text = None
            if text is None:
                parsed[rel] = None
            else:
                lines = text.split("\n")
                parsed[rel] = top_level_blocks(lines, line_start_depths(text))
        blocks = parsed[rel]
        span = next((b for b in blocks or () if b[0] <= line <= b[1]), None)
        if span is not None:
            finding["block_line"] = span[0]
