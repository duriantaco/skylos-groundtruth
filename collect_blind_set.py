#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from common import (
    TransientAPIError,
    fetch_pypi_release_info,
    github_get_all,
    github_get_json,
    parse_iso_utc,
    sha256_bytes,
    validate_commit_sha,
    validate_repo_slug,
)

IN_SCOPE_CWES: dict[str, str] = {
    "CWE-22": "path_traversal",
    "CWE-23": "path_traversal",
    "CWE-73": "path_traversal",
    "CWE-77": "command_injection",
    "CWE-78": "command_injection",
    "CWE-79": "xss",
    "CWE-89": "sql_injection",
    "CWE-90": "ldap_injection",
    "CWE-94": "code_injection",
    "CWE-95": "code_injection",
    "CWE-287": "auth_bypass",
    "CWE-295": "tls_verification",
    "CWE-306": "auth_bypass",
    "CWE-327": "weak_crypto",
    "CWE-328": "weak_hash",
    "CWE-330": "weak_random",
    "CWE-502": "deserialization",
    "CWE-601": "open_redirect",
    "CWE-611": "xxe",
    "CWE-643": "xpath_injection",
    "CWE-798": "hardcoded_secret",
    "CWE-862": "auth_bypass",
    "CWE-863": "auth_bypass",
    "CWE-918": "ssrf",
}

ECOSYSTEM_TO_LANGUAGE: dict[str, str] = {
    "pip": "python",
    "npm": "typescript",
    "go": "go",
    "rust": "rust",
    "maven": "java",
    "composer": "php",
    "rubygems": "ruby",
}

LANGUAGE_EXTENSIONS: dict[str, frozenset[str]] = {
    "python": frozenset({".py"}),
    "typescript": frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}),
    "javascript": frozenset({".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}),
    "go": frozenset({".go"}),
}

SOURCE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".py",
        ".js",
        ".jsx",
        ".ts",
        ".tsx",
        ".mjs",
        ".cjs",
        ".go",
        ".rs",
        ".java",
        ".kt",
        ".php",
        ".rb",
        ".cs",
        ".dart",
        ".sh",
    }
)

_TEST_PATH_TOKENS = (
    "/test/",
    "/tests/",
    "/__tests__/",
    "/spec/",
    "/fixtures/",
    "/testdata/",
    "/example/",
    "/examples/",
    "/doc/",
    "/docs/",
    "/vendor/",
    "/node_modules/",
)
_COMMIT_URL_RE = re.compile(
    r"https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/commit/([0-9a-fA-F]{7,40})"
)
_PR_API_URL_RE = re.compile(r"/repos/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/pulls/(\d+)$")
_HUNK_HEADER_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")

_PY_DEF_RE = re.compile(r"^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_PY_CLASS_RE = re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)\b")
_PY_IMPORT_RE = re.compile(r"^\s*import\s+([A-Za-z_][A-Za-z0-9_.]*)(?:\s+as\s+([A-Za-z_][A-Za-z0-9_]*))?")
_PY_FROM_IMPORT_RE = re.compile(r"^\s*from\s+[A-Za-z0-9_.]+\s+import\s+([A-Za-z0-9_,\s]+)")
_TS_DECL_RE = re.compile(
    r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?"
    r"(?:function|class|const|let|var|type|interface|enum)\s+([A-Za-z_$][A-Za-z0-9_$]*)"
)
_GO_FUNC_RE = re.compile(r"^\s*func\s+(?:\([^)]*\)\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_GO_TYPE_RE = re.compile(r"^\s*type\s+([A-Za-z_][A-Za-z0-9_]*)\s+")

DEFAULT_EXCLUDED_LOGINS = ("duriantaco",)

DEAD_CODE_TITLE_TERMS = ("remove unused", "delete unused", "dead code", "unused code")

_TOOL_MENTION_RE = re.compile(
    r"(?<![A-Za-z0-9_-])("
    r"skylos|vulture|knip|ruff|deadcode|ts-prune|ts-unused-exports|unimported|depcheck|"
    r"autoflake|pyflakes|pylint|flake8|eslint|staticcheck|golangci(?:-lint)?|unparam|"
    r"semgrep|codeql|bandit|gosec|sonar(?:qube|cloud|lint)?|deptry|deadcode\.py"
    r")(?![A-Za-z0-9_])",
    re.IGNORECASE,
)

MAX_ADVISORIES_PER_ECOSYSTEM = 2000
MAX_SEARCH_RESULTS = 1000


def is_in_scope_source_file(path: str, language: str = "") -> bool:
    normalized = path.replace("\\", "/").lower()
    if any(token in f"/{normalized}" for token in _TEST_PATH_TOKENS):
        return False
    name = Path(normalized).name
    if name.startswith("test_") or name.endswith(
        ("_test.py", "_test.go", ".spec.ts", ".test.ts", ".spec.js", ".test.js", ".d.ts")
    ):
        return False
    suffix = Path(normalized).suffix
    if language and language.lower() in LANGUAGE_EXTENSIONS:
        return suffix in LANGUAGE_EXTENSIONS[language.lower()]
    return suffix in SOURCE_EXTENSIONS


def extract_pre_fix_line_ranges(patch: str) -> list[dict[str, int]]:
    if not patch:
        return []
    old_line = 0
    touched_lines: list[int] = []
    for raw in patch.splitlines():
        hunk = _HUNK_HEADER_RE.match(raw)
        if hunk:
            old_line = int(hunk.group(1))
            continue
        if old_line <= 0:
            continue
        if raw.startswith("-") and not raw.startswith("---"):
            touched_lines.append(old_line)
            old_line += 1
        elif raw.startswith("+") and not raw.startswith("+++"):
            touched_lines.append(max(old_line, 1))
        elif raw.startswith(" "):
            old_line += 1
    return _collapse_lines_to_ranges(touched_lines)


def _collapse_lines_to_ranges(lines: list[int]) -> list[dict[str, int]]:
    if not lines:
        return []
    ordered = sorted(set(lines))
    ranges: list[dict[str, int]] = []
    start = ordered[0]
    end = ordered[0]
    for line in ordered[1:]:
        if line <= end + 1:
            end = line
            continue
        ranges.append({"start_line": start, "end_line": end})
        start = line
        end = line
    ranges.append({"start_line": start, "end_line": end})
    return ranges


def _extract_python_removed_symbols(code_line: str) -> list[tuple[str, str]]:
    match = _PY_DEF_RE.match(code_line)
    if match:
        name = match.group(1)
        return [] if name.startswith("__") and name.endswith("__") else [("function", name)]
    match = _PY_CLASS_RE.match(code_line)
    if match:
        return [("class", match.group(1))]
    match = _PY_IMPORT_RE.match(code_line)
    if match:
        alias = match.group(2) or match.group(1).split(".")[0]
        return [("import", alias)]
    match = _PY_FROM_IMPORT_RE.match(code_line)
    if match:
        symbols: list[tuple[str, str]] = []
        for raw_part in match.group(1).split(","):
            part = raw_part.strip()
            if not part or part == "*":
                continue
            pieces = part.split(" as ")
            sym = pieces[-1].strip()
            if sym.isidentifier():
                symbols.append(("import", sym))
        return symbols
    return []


_JS_SUFFIXES = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"})


def _extract_line_removed_symbols(code_line: str, suffix: str) -> list[tuple[str, str]]:
    if suffix == ".py":
        return _extract_python_removed_symbols(code_line)
    if suffix in _JS_SUFFIXES:
        match = _TS_DECL_RE.match(code_line)
        if not match:
            return []
        is_binding = re.match(r"^\s*(?:export\s+)?(?:const|let|var)\b", code_line)
        if is_binding and code_line[:1].isspace():
            return []
        return [("symbol", match.group(1))]
    if suffix == ".go":
        match = _GO_FUNC_RE.match(code_line)
        if match:
            name = match.group(1)
            return [] if name in {"main", "init"} else [("function", name)]
        match = _GO_TYPE_RE.match(code_line)
        return [("type", match.group(1))] if match else []
    return []


def _opens_definition(code_line: str, suffix: str) -> bool:
    if suffix == ".py":
        return bool(_PY_DEF_RE.match(code_line) or _PY_CLASS_RE.match(code_line))
    if suffix in _JS_SUFFIXES:
        return bool(_TS_DECL_RE.match(code_line))
    if suffix == ".go":
        return bool(_GO_FUNC_RE.match(code_line) or _GO_TYPE_RE.match(code_line))
    return False


def _indent_width(code_line: str) -> int:
    return len(code_line.expandtabs(4)) - len(code_line.expandtabs(4).lstrip())


def extract_removed_symbols(
    filename: str,
    patch: str,
    status: str = "modified",
) -> list[dict[str, Any]]:
    """Definitions a PR deleted, one per outermost removed definition.

    A definition inside a deleted enclosing definition (a local of a removed
    function, a method of a removed class) is part of that removal, not a
    separate dead definition. Function-local `const`/`let`/`var` bindings are
    locals, which no language here counts.
    """
    if status == "removed":
        return [
            {
                "file": filename,
                "line": 1,
                "kind": "file",
                "symbol": Path(filename).name,
            }
        ]
    if not patch:
        return []
    suffix = Path(filename).suffix.lower()
    old_line = 0
    added_lines: set[str] = set()
    for raw in patch.splitlines():
        if raw.startswith("+") and not raw.startswith("+++"):
            added_lines.add(raw[1:].strip())

    removed: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    open_removed_defs: list[int] = []
    for raw in patch.splitlines():
        hunk = _HUNK_HEADER_RE.match(raw)
        if hunk:
            old_line = int(hunk.group(1))
            open_removed_defs = []
            continue
        if old_line <= 0:
            continue
        if raw.startswith("-") and not raw.startswith("---"):
            code_line = raw[1:]
            if code_line.strip() and code_line.strip() not in added_lines:
                indent = _indent_width(code_line)
                is_def = _opens_definition(code_line, suffix)
                nested = any(open_indent < indent for open_indent in open_removed_defs)
                if is_def:
                    open_removed_defs = [i for i in open_removed_defs if i < indent] + [indent]
                symbols = [] if nested else _extract_line_removed_symbols(code_line, suffix)
                for kind, symbol in symbols:
                    key = (filename, symbol)
                    if key in seen:
                        continue
                    seen.add(key)
                    removed.append(
                        {
                            "file": filename,
                            "line": old_line,
                            "kind": kind,
                            "symbol": symbol,
                        }
                    )
            old_line += 1
        else:
            open_removed_defs = []
            if raw.startswith(" "):
                old_line += 1
    return removed


def extract_commit_refs(advisory: dict[str, Any]) -> list[tuple[str, str]]:
    refs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for url in advisory.get("references") or []:
        if not isinstance(url, str):
            continue
        match = _COMMIT_URL_RE.search(url)
        if not match:
            continue
        try:
            pair = (validate_repo_slug(match.group(1)), validate_commit_sha(match.group(2)))
        except ValueError:
            continue
        if pair not in seen:
            seen.add(pair)
            refs.append(pair)
    return refs


def matching_cwes(advisory: dict[str, Any]) -> list[str]:
    cwes = advisory.get("cwes") or []
    found: list[str] = []
    for item in cwes:
        cwe_id = item.get("cwe_id") if isinstance(item, dict) else str(item)
        if isinstance(cwe_id, str) and cwe_id in IN_SCOPE_CWES:
            found.append(cwe_id)
    return sorted(set(found))


def _resolve_vulnerable_targets(
    repo_slug: str,
    fix_sha: str,
) -> tuple[str | None, list[dict[str, Any]], str | None]:
    try:
        commit = github_get_json(f"/repos/{repo_slug}/commits/{fix_sha}")
    except TransientAPIError:
        raise
    except RuntimeError as exc:
        return None, [], f"commit_fetch_failed:{str(exc)[:120]}"
    parents = commit.get("parents") or []
    if not parents or not isinstance(parents[0].get("sha"), str):
        return None, [], "no_parent_commit"
    parent_sha = validate_commit_sha(parents[0]["sha"])
    targets: list[dict[str, Any]] = []
    for file_entry in commit.get("files") or []:
        if not isinstance(file_entry, dict):
            continue
        status = str(file_entry.get("status") or "")
        filename = str(file_entry.get("previous_filename") or file_entry.get("filename") or "")
        if status == "added" or not is_in_scope_source_file(filename):
            continue
        ranges = extract_pre_fix_line_ranges(str(file_entry.get("patch") or ""))
        if not ranges:
            continue
        targets.append({"file": filename, "ranges": ranges})
    if not targets:
        return parent_sha, [], "no_source_files_in_patch"
    return parent_sha, targets, None


def _owner(slug: str) -> str:
    return slug.split("/", 1)[0].lower() if "/" in slug else ""


def _credited_logins(advisory: dict[str, Any]) -> set[str]:
    logins: set[str] = set()
    for credit in advisory.get("credits") or []:
        if not isinstance(credit, dict):
            continue
        login = str(((credit.get("user") or {}).get("login")) or "").lower()
        if login:
            logins.add(login)
    return logins


def evaluate_advisory_candidate(
    advisory: dict[str, Any],
    cutoff_utc: datetime,
    ecosystem: str,
    *,
    commit_resolver=None,
    excluded_logins: frozenset[str] = frozenset(DEFAULT_EXCLUDED_LOGINS),
    contaminated_repos: frozenset[str] = frozenset(),
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    resolve = commit_resolver or _resolve_vulnerable_targets
    ghsa_id = str(advisory.get("ghsa_id") or "")
    published_raw = str(advisory.get("published_at") or "")
    if not ghsa_id or not published_raw:
        return None, {"ghsa_id": ghsa_id, "reason": "missing_metadata"}
    published_dt = parse_iso_utc(published_raw)
    if published_dt <= cutoff_utc:
        return None, {
            "ghsa_id": ghsa_id,
            "published_at": published_raw,
            "reason": "published_at_or_before_cutoff",
        }
    credited = sorted(_credited_logins(advisory) & excluded_logins)
    if credited:
        return None, {
            "ghsa_id": ghsa_id,
            "published_at": published_raw,
            "reason": "credited_to_excluded_login",
            "logins": credited,
        }
    cwes = matching_cwes(advisory)
    if not cwes:
        return None, {
            "ghsa_id": ghsa_id,
            "published_at": published_raw,
            "reason": "cwe_out_of_scope",
        }
    refs = extract_commit_refs(advisory)
    if not refs:
        return None, {
            "ghsa_id": ghsa_id,
            "published_at": published_raw,
            "cwes": cwes,
            "reason": "no_public_fix_commit",
        }
    last_skip: dict[str, Any] | None = None
    for repo_slug, fix_sha in refs[:3]:
        if _owner(repo_slug) in excluded_logins:
            return None, {"ghsa_id": ghsa_id, "repo": repo_slug, "reason": "excluded_owner"}
        parent_sha, targets, err = resolve(repo_slug, fix_sha)
        if err or not parent_sha:
            last_skip = {
                "ghsa_id": ghsa_id,
                "repo": repo_slug,
                "fix_sha": fix_sha,
                "reason": err or "missing_parent",
            }
            continue
        case = {
            "case_id": ghsa_id.lower(),
            "category": "security",
            "track": "post_release_cve",
            "ghsa_id": ghsa_id,
            "cve_id": advisory.get("cve_id"),
            "ecosystem": ecosystem,
            "language": ECOSYSTEM_TO_LANGUAGE.get(ecosystem.lower(), ecosystem.lower()),
            "severity": str(advisory.get("severity") or "").upper(),
            "published_at": published_raw,
            "cwes": cwes,
            "categories": sorted({IN_SCOPE_CWES[c] for c in cwes}),
            "advisory_url": advisory.get("html_url") or f"https://github.com/advisories/{ghsa_id}",
            "repo": repo_slug,
            "fix_commit_sha": fix_sha,
            "vulnerable_commit_sha": parent_sha,
            "vulnerable_targets": targets,
            "repo_referenced_in_skylos_source": repo_slug.lower() in contaminated_repos,
        }
        return case, None
    return None, last_skip


def mark_shared_fix_commits(cases: list[dict[str, Any]]) -> None:
    """Record advisories in this batch that share one fix commit.

    Their vulnerable lines are the same union of changed lines, so a reader
    should see that they are not independent cases.
    """
    by_commit: dict[tuple[str, str], list[str]] = {}
    for case in cases:
        by_commit.setdefault((case["repo"].lower(), case["fix_commit_sha"]), []).append(case["ghsa_id"])
    for case in cases:
        peers = by_commit[(case["repo"].lower(), case["fix_commit_sha"])]
        case["shares_fix_commit_with"] = sorted(g for g in peers if g != case["ghsa_id"])


def collect_cve_cases(
    ecosystems: list[str],
    cutoff_utc: datetime,
    *,
    seen_ids: frozenset[str] = frozenset(),
    excluded_logins: frozenset[str] = frozenset(DEFAULT_EXCLUDED_LOGINS),
    contaminated_repos: frozenset[str] = frozenset(),
    max_per_ecosystem: int = MAX_ADVISORIES_PER_ECOSYSTEM,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
    """Judge every reviewed advisory published after the cutoff exactly once.

    Advisories already judged in an earlier batch for the same release are
    skipped, so consecutive batches partition the post-release stream.
    """
    included: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    previously_judged = 0
    cutoff_iso = cutoff_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    for ecosystem in ecosystems:
        advisories = github_get_all(
            "/advisories",
            params={
                "type": "reviewed",
                "ecosystem": ecosystem,
                "published": f">{cutoff_iso}",
                "per_page": 100,
                "sort": "published",
                "direction": "asc",
            },
            max_items=max_per_ecosystem,
        )
        for advisory in advisories:
            ghsa_id = str(advisory.get("ghsa_id") or "")
            if not ghsa_id:
                continue
            if ghsa_id in seen_ids:
                previously_judged += 1
                continue
            seen_ids = seen_ids | {ghsa_id}
            case, skip = evaluate_advisory_candidate(
                advisory,
                cutoff_utc,
                ecosystem,
                excluded_logins=excluded_logins,
                contaminated_repos=contaminated_repos,
            )
            if case is not None:
                included.append(case)
            elif skip is not None:
                excluded.append(skip)
    return included, excluded, previously_judged


def tool_mentions(*texts: str) -> list[str]:
    found: set[str] = set()
    for text in texts:
        for match in _TOOL_MENTION_RE.finditer(text or ""):
            found.add(match.group(1).lower())
    return sorted(found)


def _validate_pr_metadata(
    pr_detail: dict[str, Any],
    parent_sha: str,
    cutoff_utc: datetime,
    min_stars: int,
    excluded_logins: frozenset[str],
    contaminated_repos: frozenset[str],
) -> tuple[str, int, str, dict[str, Any] | None]:
    pr_url = str(pr_detail.get("html_url") or "")
    base_repo = ((pr_detail.get("base") or {}).get("repo")) or {}
    slug = str(base_repo.get("full_name") or "")
    merged_raw = str(pr_detail.get("merged_at") or "")
    author = str(((pr_detail.get("user") or {}).get("login")) or "").lower()

    if not slug or not merged_raw:
        return "", 0, "", {"pr_url": pr_url, "reason": "missing_pr_metadata"}
    if author in excluded_logins or _owner(slug) in excluded_logins:
        return "", 0, "", {"pr_url": pr_url, "repo": slug, "reason": "excluded_login"}
    if author.endswith("[bot]"):
        return "", 0, "", {"pr_url": pr_url, "repo": slug, "reason": "bot_authored"}
    mentions = tool_mentions(str(pr_detail.get("title") or ""), str(pr_detail.get("body") or ""))
    if mentions:
        return "", 0, "", {
            "pr_url": pr_url,
            "repo": slug,
            "reason": "tool_assisted",
            "tools": mentions,
        }
    if base_repo.get("fork") or base_repo.get("archived"):
        return "", 0, "", {"pr_url": pr_url, "repo": slug, "reason": "fork_or_archived"}
    stars = int(base_repo.get("stargazers_count") or 0)
    if stars < min_stars:
        return "", 0, "", {"pr_url": pr_url, "repo": slug, "stars": stars, "reason": "below_min_stars"}
    if parse_iso_utc(merged_raw) <= cutoff_utc:
        return "", 0, "", {
            "pr_url": pr_url,
            "repo": slug,
            "merged_at": merged_raw,
            "reason": "merged_at_or_before_cutoff",
        }
    if not parent_sha:
        return "", 0, "", {"pr_url": pr_url, "repo": slug, "reason": "missing_parent_commit"}
    return slug, stars, merged_raw, None


def evaluate_dead_code_pr_candidate(
    pr_detail: dict[str, Any],
    pr_files: list[dict[str, Any]],
    parent_sha: str,
    cutoff_utc: datetime,
    language: str,
    *,
    min_stars: int = 50,
    excluded_logins: frozenset[str] = frozenset(DEFAULT_EXCLUDED_LOGINS),
    contaminated_repos: frozenset[str] = frozenset(),
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    pr_url = str(pr_detail.get("html_url") or "")
    number = pr_detail.get("number")
    slug, stars, merged_raw, err = _validate_pr_metadata(
        pr_detail, parent_sha, cutoff_utc, min_stars, excluded_logins, contaminated_repos
    )
    if err is not None:
        return None, err

    if len(pr_files) >= 100:
        return None, {"pr_url": pr_url, "repo": slug, "reason": "file_count_out_of_bounds"}
    in_scope_files = [
        f
        for f in pr_files
        if isinstance(f, dict)
        and is_in_scope_source_file(
            str(f.get("previous_filename") or f.get("filename") or ""),
            language=language,
        )
    ]
    if not in_scope_files or len(in_scope_files) > 10:
        return None, {
            "pr_url": pr_url,
            "repo": slug,
            "in_scope_files": len(in_scope_files),
            "reason": "file_count_out_of_bounds",
        }

    additions = sum(int(f.get("additions") or 0) for f in in_scope_files)
    deletions = sum(int(f.get("deletions") or 0) for f in in_scope_files)
    if deletions <= 0 or additions > int(deletions * 0.5) + 5:
        return None, {
            "pr_url": pr_url,
            "repo": slug,
            "additions": additions,
            "deletions": deletions,
            "reason": "not_predominantly_deletion",
        }

    removed_symbols: list[dict[str, Any]] = []
    for entry in in_scope_files:
        filename = str(entry.get("previous_filename") or entry.get("filename") or "")
        status = str(entry.get("status") or "modified")
        removed_symbols.extend(
            extract_removed_symbols(filename, str(entry.get("patch") or ""), status)
        )
    if not removed_symbols:
        return None, {
            "pr_url": pr_url,
            "repo": slug,
            "reason": "no_extractable_removed_symbols",
        }

    merge_sha = str(pr_detail.get("merge_commit_sha") or "")
    case = {
        "case_id": f"pr-{slug.replace('/', '__').lower()}-{number}",
        "category": "dead_code",
        "track": "post_release_dead_code_pr",
        "repo": validate_repo_slug(slug),
        "pr_number": number,
        "pr_title": str(pr_detail.get("title") or ""),
        "pr_url": pr_url,
        "merged_at": merged_raw,
        "language": language.lower(),
        "stars": stars,
        "merge_commit_sha": validate_commit_sha(merge_sha) if merge_sha else "",
        "parent_commit_sha": validate_commit_sha(parent_sha),
        "removed_symbols": removed_symbols,
        "repo_referenced_in_skylos_source": slug.lower() in contaminated_repos,
    }
    return case, None


def _resolve_pr_parent_sha(repo_slug: str, pr_detail: dict[str, Any]) -> str:
    merge_sha = str(pr_detail.get("merge_commit_sha") or "")
    if merge_sha:
        try:
            commit = github_get_json(f"/repos/{repo_slug}/commits/{merge_sha}")
            parents = commit.get("parents") or []
            if parents and isinstance(parents[0].get("sha"), str):
                return parents[0]["sha"]
        except TransientAPIError:
            raise
        except RuntimeError:
            pass
    return str(((pr_detail.get("base") or {}).get("sha")) or "")


def dead_code_pr_query(language: str, cutoff_utc: datetime) -> str:
    cutoff_iso = cutoff_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
    terms = " OR ".join(f'"{term}"' for term in DEAD_CODE_TITLE_TERMS)
    return f"is:pr is:merged merged:>{cutoff_iso} language:{language} ({terms}) in:title"


def collect_dead_code_pr_cases(
    languages: list[str],
    cutoff_utc: datetime,
    cap_per_language: int,
    *,
    min_stars: int = 50,
    seen_urls: frozenset[str] = frozenset(),
    excluded_logins: frozenset[str] = frozenset(DEFAULT_EXCLUDED_LOGINS),
    contaminated_repos: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Judge merged cleanup PRs oldest-first.

    PRs beyond the per-language cap are left unjudged and picked up by the next
    batch, so the cap delays cases instead of dropping them.
    """
    included: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    deferred: dict[str, int] = {}
    if cap_per_language <= 0:
        return included, excluded, deferred

    for language in languages:
        lang = language.lower().strip()
        lang_hits = 0
        items = github_get_all(
            "/search/issues",
            params={
                "q": dead_code_pr_query(lang, cutoff_utc),
                "sort": "created",
                "order": "asc",
                "per_page": 100,
            },
            max_items=MAX_SEARCH_RESULTS,
            items_key="items",
        )
        for item in items:
            pr_url = str(item.get("html_url") or "")
            if not pr_url or pr_url in seen_urls:
                continue
            if lang_hits >= cap_per_language:
                deferred[lang] = deferred.get(lang, 0) + 1
                continue
            pr_api = str(((item.get("pull_request") or {}).get("url")) or "")
            match = _PR_API_URL_RE.search(pr_api)
            if not match:
                continue
            repo_slug, pr_num = match.group(1), match.group(2)
            seen_urls = seen_urls | {pr_url}
            try:
                pr_detail = github_get_json(f"/repos/{repo_slug}/pulls/{pr_num}")
                pr_files = github_get_json(
                    f"/repos/{repo_slug}/pulls/{pr_num}/files",
                    params={"per_page": 100},
                )
            except TransientAPIError:
                raise
            except RuntimeError as exc:
                excluded.append({"pr_url": pr_url, "repo": repo_slug, "reason": f"fetch_failed:{str(exc)[:120]}"})
                continue
            parent_sha = _resolve_pr_parent_sha(repo_slug, pr_detail)
            case, skip = evaluate_dead_code_pr_candidate(
                pr_detail,
                pr_files if isinstance(pr_files, list) else [],
                parent_sha,
                cutoff_utc,
                lang,
                min_stars=min_stars,
                excluded_logins=excluded_logins,
                contaminated_repos=contaminated_repos,
            )
            if case is not None:
                included.append(case)
                lang_hits += 1
            elif skip is not None:
                excluded.append(skip)
    return included, excluded, deferred


def cohort_rank(seed: str, language: str, slug: str) -> str:
    return hashlib.sha256(f"{seed}:{language}:{slug.lower()}".encode("utf-8")).hexdigest()


def cohort_query(language: str, min_stars: int, created_after: str, max_size_kb: int) -> str:
    return (
        f"language:{language} stars:>={min_stars} created:>={created_after} "
        f"size:<={max_size_kb} fork:false archived:false"
    )


def collect_unseen_repo_cohort(
    languages: list[str],
    repos_per_language: int,
    *,
    seed: str,
    min_stars: int = 200,
    created_after: str = "",
    max_size_kb: int = 50_000,
    excluded_logins: frozenset[str] = frozenset(DEFAULT_EXCLUDED_LOGINS),
    contaminated_repos: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Draw a seeded random sample from a recorded search population.

    The seed is the release's sdist digest, which did not exist before the
    release was frozen, and the population list is stored in the manifest so
    anyone can recompute the draw.
    """
    cases: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    populations: dict[str, Any] = {}
    if repos_per_language <= 0:
        return cases, excluded, populations
    if not seed:
        raise SystemExit("Cohort sampling needs a seed (the release sdist digest).")

    if not created_after:
        raise SystemExit("Cohort sampling needs an explicit created-after date.")
    for language in languages:
        lang = language.lower().strip()
        query = cohort_query(lang, min_stars, created_after, max_size_kb)
        items = github_get_all(
            "/search/repositories",
            params={"q": query, "sort": "stars", "order": "desc", "per_page": 100},
            max_items=MAX_SEARCH_RESULTS,
            items_key="items",
        )
        population: list[dict[str, Any]] = []
        for item in items:
            raw_slug = str(item.get("full_name") or "")
            try:
                slug = validate_repo_slug(raw_slug)
            except ValueError:
                continue
            if _owner(slug) in excluded_logins:
                continue
            if slug.lower() in contaminated_repos:
                excluded.append({"repo": slug, "reason": "repo_referenced_in_skylos_source"})
                continue
            if item.get("fork") or item.get("archived"):
                continue
            population.append(item)
        population_slugs = sorted(str(i["full_name"]) for i in population)
        populations[lang] = {
            "query": query,
            "size": len(population_slugs),
            "truncated_at_search_cap": len(items) >= MAX_SEARCH_RESULTS,
            "definition": (
                f"the {MAX_SEARCH_RESULTS} most-starred repositories matching the query at collection time"
                if len(items) >= MAX_SEARCH_RESULTS
                else "every repository matching the query at collection time"
            ),
            "slugs_sha256": sha256_bytes("\n".join(population_slugs).encode("utf-8")),
            "slugs": population_slugs,
        }
        ranked = sorted(population, key=lambda i: cohort_rank(seed, lang, str(i["full_name"])))
        taken = 0
        for item in ranked:
            if taken >= repos_per_language:
                break
            slug = validate_repo_slug(str(item["full_name"]))
            branch = str(item.get("default_branch") or "main")
            try:
                ref = github_get_json(f"/repos/{slug}/commits/{branch}")
                sha = validate_commit_sha(str(ref.get("sha") or ""))
            except TransientAPIError:
                raise
            except (RuntimeError, ValueError) as exc:
                excluded.append({"repo": slug, "reason": f"head_fetch_failed:{str(exc)[:120]}"})
                continue
            taken += 1
            cases.append(
                {
                    "case_id": f"unseen-{lang}-{slug.replace('/', '__').lower()}",
                    "track": "unseen_repo_cohort",
                    "repo": slug,
                    "language": lang,
                    "default_branch": branch,
                    "commit_sha": sha,
                    "commit_date": str((((ref.get("commit") or {}).get("committer")) or {}).get("date") or ""),
                    "stars": int(item.get("stargazers_count") or 0),
                    "size_kb": int(item.get("size") or 0),
                    "created_at": str(item.get("created_at") or ""),
                    "draw_rank": cohort_rank(seed, lang, slug),
                }
            )
    return cases, excluded, populations


def load_contamination_list(path: str) -> frozenset[str]:
    if not path:
        return frozenset()
    slugs: set[str] = set()
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip().lower()
        if line and not line.startswith("#"):
            slugs.add(line)
    return frozenset(slugs)


def load_previous_batches(paths: list[str]) -> tuple[frozenset[str], frozenset[str], list[dict[str, Any]]]:
    ghsa_ids: set[str] = set()
    pr_urls: set[str] = set()
    batches: list[dict[str, Any]] = []
    for raw_path in paths:
        path = Path(raw_path)
        data = path.read_bytes()
        manifest = json.loads(data.decode("utf-8"))
        for case in manifest.get("cve_cases") or []:
            ghsa_ids.add(str(case.get("ghsa_id") or ""))
        for skip in manifest.get("excluded_advisories_audit") or []:
            if skip.get("reason") != "published_at_or_before_cutoff":
                ghsa_ids.add(str(skip.get("ghsa_id") or ""))
        for case in manifest.get("dead_code_pr_cases") or []:
            pr_urls.add(str(case.get("pr_url") or ""))
        for skip in manifest.get("excluded_dead_code_prs_audit") or []:
            pr_urls.add(str(skip.get("pr_url") or ""))
        batches.append(
            {
                "manifest_sha256": hashlib.sha256(data).hexdigest(),
                "generated_at_utc": manifest.get("generated_at_utc"),
                "batch_label": manifest.get("batch_label"),
            }
        )
    ghsa_ids.discard("")
    pr_urls.discard("")
    batches.sort(key=lambda b: str(b.get("generated_at_utc") or ""))
    return frozenset(ghsa_ids), frozenset(pr_urls), batches


def _harness_commit(explicit: str) -> str:
    if explicit:
        return explicit
    env_sha = os.environ.get("GITHUB_SHA", "")
    if env_sha:
        return env_sha
    try:
        proc = subprocess.run(
            ["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return proc.stdout.strip() if proc.returncode == 0 else "unknown"
    except OSError:
        return "unknown"


def _cohort_seed(pypi_proof: dict[str, Any] | None) -> str:
    artifacts = (pypi_proof or {}).get("artifacts") or []
    for artifact in artifacts:
        if artifact.get("packagetype") == "sdist":
            return str(artifact.get("sha256") or "")
    return str(artifacts[0].get("sha256") or "") if artifacts else ""


def _resolve_cutoff_and_proof(
    args: argparse.Namespace,
) -> tuple[datetime, dict[str, Any] | None, str]:
    pypi_proof: dict[str, Any] | None = None
    if args.after_pypi_version:
        pypi_proof = fetch_pypi_release_info("skylos", args.after_pypi_version)
        pypi_dt = parse_iso_utc(pypi_proof["published_at_utc"])
        if args.after:
            explicit_dt = parse_iso_utc(args.after)
            if explicit_dt < pypi_dt and not args.allow_explicit_cutoff:
                raise SystemExit(
                    "Refusing cutoff earlier than PyPI upload timestamp without "
                    "--allow-explicit-cutoff (would violate temporal blindness)."
                )
            mode = (
                "strict_post_release"
                if explicit_dt >= pypi_dt
                else "explicit_cutoff_not_post_release"
            )
            return explicit_dt, pypi_proof, mode
        return pypi_dt, pypi_proof, "strict_post_release"
    if args.after:
        return parse_iso_utc(args.after), None, "explicit_cutoff"
    raise SystemExit("Error: specify --after-pypi-version or --after")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Collect one batch of a split-category, temporally blind benchmark manifest."
    )
    parser.add_argument(
        "--after-pypi-version",
        help="Pin the cutoff to the last PyPI upload timestamp of skylos==VERSION.",
    )
    parser.add_argument(
        "--after",
        help="Explicit ISO-8601 UTC cutoff timestamp (e.g. 2026-12-05T00:00:00Z).",
    )
    parser.add_argument(
        "--allow-explicit-cutoff",
        action="store_true",
        help="Allow an --after earlier than the PyPI upload (stamps the manifest as not post-release).",
    )
    parser.add_argument("--category", choices=("all", "security", "dead_code"), default="all")
    parser.add_argument(
        "--mode",
        choices=("dual", "post-release", "unseen-cohort"),
        default="dual",
        help="Collect the post-release tracks, the repo cohort, or both (default: dual).",
    )
    parser.add_argument("--ecosystems", default="pip,npm,go")
    parser.add_argument("--languages", default="python,typescript,go")
    parser.add_argument(
        "--dead-code-pr-cap",
        type=int,
        default=25,
        help="Cleanup PRs judged per language in this batch; the rest wait for the next batch (default: 25).",
    )
    parser.add_argument("--min-pr-stars", type=int, default=50)
    parser.add_argument("--repos-per-language", type=int, default=5)
    parser.add_argument("--min-stars", type=int, default=200)
    parser.add_argument(
        "--created-after",
        default="",
        help="YYYY-MM-DD creation floor for the repo cohort population (default: 180 days ago).",
    )
    parser.add_argument(
        "--exclude-logins",
        default=",".join(DEFAULT_EXCLUDED_LOGINS),
        help="GitHub logins whose repos, PRs and advisory credits are excluded (the Skylos team).",
    )
    parser.add_argument(
        "--contamination-file",
        default="",
        help="Repo slugs referenced in the Skylos source tree at the release tag; excluded from every track.",
    )
    parser.add_argument(
        "--previous-manifest",
        action="append",
        default=[],
        help="Manifest of an earlier batch for the same release; its cases are not judged again.",
    )
    parser.add_argument("--batch-label", default="", help="Release tag or other label for this batch.")
    parser.add_argument("--harness-commit", default="")
    parser.add_argument("-o", "--output", default="manifest.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    cutoff_utc, pypi_proof, blindness_mode = _resolve_cutoff_and_proof(args)
    ecosystems = [e.strip() for e in args.ecosystems.split(",") if e.strip()]
    languages = [lang.strip().lower() for lang in args.languages.split(",") if lang.strip()]
    excluded_logins = frozenset(x.strip().lower() for x in args.exclude_logins.split(",") if x.strip())
    contaminated = load_contamination_list(args.contamination_file)
    seen_ghsas, seen_prs, previous_batches = load_previous_batches(args.previous_manifest)

    want_security = args.category in {"all", "security"}
    want_dead_code = args.category in {"all", "dead_code"}
    want_post_release = args.mode in {"dual", "post-release"}
    want_unseen = args.mode in {"dual", "unseen-cohort"}

    try:
        cve_cases: list[dict[str, Any]] = []
        excluded_advisories: list[dict[str, Any]] = []
        previously_judged = 0
        if want_security and want_post_release:
            cve_cases, excluded_advisories, previously_judged = collect_cve_cases(
                ecosystems,
                cutoff_utc,
                seen_ids=seen_ghsas,
                excluded_logins=excluded_logins,
                contaminated_repos=contaminated,
            )
            mark_shared_fix_commits(cve_cases)

        dead_code_pr_cases: list[dict[str, Any]] = []
        excluded_prs: list[dict[str, Any]] = []
        deferred_prs: dict[str, int] = {}
        if want_dead_code and want_post_release:
            dead_code_pr_cases, excluded_prs, deferred_prs = collect_dead_code_pr_cases(
                languages,
                cutoff_utc,
                args.dead_code_pr_cap,
                min_stars=args.min_pr_stars,
                seen_urls=seen_prs,
                excluded_logins=excluded_logins,
                contaminated_repos=contaminated,
            )

        repo_cases: list[dict[str, Any]] = []
        excluded_repos: list[dict[str, Any]] = []
        populations: dict[str, Any] = {}
        cohort_seed = _cohort_seed(pypi_proof)
        if want_unseen and args.repos_per_language > 0:
            repo_cases, excluded_repos, populations = collect_unseen_repo_cohort(
                languages,
                args.repos_per_language,
                seed=cohort_seed,
                min_stars=args.min_stars,
                created_after=args.created_after or (cutoff_utc - timedelta(days=180)).strftime("%Y-%m-%d"),
                excluded_logins=excluded_logins,
                contaminated_repos=contaminated,
            )
    except TransientAPIError as exc:
        raise SystemExit(
            f"Aborting collection on a transient API failure (no partial manifest written): {exc}"
        ) from exc

    contamination_bytes = Path(args.contamination_file).read_bytes() if args.contamination_file else b""
    manifest = {
        "schema_version": 3,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "batch_label": args.batch_label,
        "harness_commit": _harness_commit(args.harness_commit),
        "blindness_mode": blindness_mode,
        "temporal_cutoff_utc": cutoff_utc.isoformat(),
        "pypi_release_proof": pypi_proof,
        "previous_batches": previous_batches,
        "selection_rules": {
            "category": args.category,
            "mode": args.mode,
            "ecosystems": ecosystems,
            "languages": languages,
            "in_scope_cwes": sorted(IN_SCOPE_CWES.keys()),
            "dead_code_title_terms": list(DEAD_CODE_TITLE_TERMS),
            "dead_code_pr_cap_per_language": args.dead_code_pr_cap,
            "min_pr_stars": args.min_pr_stars,
            "repos_per_language": args.repos_per_language,
            "min_stars": args.min_stars,
            "created_after": args.created_after,
            "excluded_logins": sorted(excluded_logins),
            "contamination_list_sha256": sha256_bytes(contamination_bytes) if contamination_bytes else "",
            "contamination_list_size": len(contaminated),
            "cohort_seed": cohort_seed,
            "cohort_seed_source": "sha256 of the release sdist on PyPI",
        },
        "batch_accounting": {
            "advisories_judged_in_previous_batches": previously_judged,
            "dead_code_prs_deferred_to_next_batch": deferred_prs,
        },
        "cve_cases": cve_cases,
        "dead_code_pr_cases": dead_code_pr_cases,
        "repo_cases": repo_cases,
        "cohort_populations": populations,
        "excluded_advisories_audit": excluded_advisories,
        "excluded_dead_code_prs_audit": excluded_prs,
        "excluded_repos_audit": excluded_repos,
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"Collected {len(cve_cases)} post-release CVEs, "
        f"{len(dead_code_pr_cases)} post-release dead-code PRs, "
        f"{len(repo_cases)} cohort repos "
        f"(exclusions: {len(excluded_advisories)} advisories, "
        f"{len(excluded_prs)} PRs, {len(excluded_repos)} repos; "
        f"{previously_judged} advisories judged in earlier batches) -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
