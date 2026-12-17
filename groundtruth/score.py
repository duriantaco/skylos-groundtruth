#!/usr/bin/env python3
"""Score dead-code tools against the frozen whole-repository labels.

Rules are in groundtruth/README.md. A finding matches a labeled definition in the same file and kind group; the
match needs the same last dotted symbol part within the line tolerance, or, failing that, the only definition of
that group on the exact same line. Each labeled definition counts once per tool.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from labeling.make_packet import clean_relative_path, normalize_kind, normalize_symbol
from labeling.schema import read_jsonl, read_packet, write_json_atomic, write_text_atomic
from score_results import wilson_interval

GROUP_OF_KIND = {
    "import": "import",
    "function": "definition",
    "method": "definition",
    "class": "definition",
    "type": "definition",
    "export": "definition",
}
LINE_TOLERANCE = {"import": 10, "definition": 2}
POSITIVE, NEGATIVE = "dead", "alive"
GROUPS = ("definition", "import")
TOOL_GROUPS = {
    "skylos": ("definition", "import"),
    "vulture": ("definition", "import"),
    "ruff_dead": ("import",),
    "deadcode": ("definition", "import"),
    "dead": ("definition",),
    "pylint_dead": ("import",),
    "knip": ("definition",),
    "go_deadcode": ("definition",),
}


def _last_part(symbol: str) -> str:
    return symbol.rsplit(".", 1)[-1]


class LabeledRepo:
    def __init__(self, items: list[dict[str, Any]]) -> None:
        self.by_file_group: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for item in items:
            self.by_file_group[(item["file"], GROUP_OF_KIND[item["kind"]])].append(item)

    def match(self, file_path: str, group: str, line: int, symbol: str) -> dict[str, Any] | None:
        candidates = self.by_file_group.get((file_path, group), [])
        wanted = _last_part(symbol)
        named = [c for c in candidates if wanted and _last_part(c["symbol"]) == wanted
                 and abs(c["line"] - line) <= LINE_TOLERANCE[group]]
        if named:
            return min(named, key=lambda c: (abs(c["line"] - line), c["line"]))
        same_line = [c for c in candidates if c["line"] == line]
        return same_line[0] if len(same_line) == 1 else None


def _rate(successes: int, total: int) -> dict[str, Any]:
    low, high = wilson_interval(successes, total)
    return {"successes": successes, "total": total, "rate": successes / total if total else None,
            "ci95": [low, high] if total else None}


def _tool_matches(run: dict[str, Any], labeled: LabeledRepo, skip_kinds: frozenset[str] = frozenset()) -> tuple[set[str], dict[str, int]]:
    matched: set[str] = set()
    counts = {"findings": 0, "other_kind": 0, "unmatched": 0}
    for finding in run.get("findings") or []:
        counts["findings"] += 1
        kind = normalize_kind(finding.get("rule_id", ""), finding.get("message", ""))
        group = GROUP_OF_KIND.get(kind)
        file_path = clean_relative_path(finding.get("file"))
        if group is None or file_path is None or kind in skip_kinds:
            counts["other_kind"] += 1
            continue
        symbol = normalize_symbol(finding.get("symbol"), kind, file_path)
        item = labeled.match(file_path, group, int(finding.get("line") or 0), symbol)
        if item is None:
            counts["unmatched"] += 1
        else:
            matched.add(item["item_id"])
    return matched, counts


def score(run_results: dict[str, Any], packet: list[dict[str, Any]], labels: dict[str, str | None],
          skip_kinds: frozenset[str] = frozenset()) -> dict[str, Any]:
    items_by_repo: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in packet:
        items_by_repo[item["repo"]].append(item)
    tools = list(run_results.get("dead_code_scanners") or [])
    tally: dict[tuple[str, str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    per_tool_runs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    excluded: dict[str, int] = defaultdict(int)
    for case in run_results.get("case_results") or []:
        repo = case["repo"]
        items = items_by_repo.get(repo, [])
        labeled = LabeledRepo(items)
        for item in items:
            label = labels.get(item["item_id"])
            if label not in (POSITIVE, NEGATIVE):
                excluded[f"{repo}:{label}"] += 1
        for tool in tools:
            run = (case.get("dead_code_runs") or {}).get(tool) or {}
            status = run.get("status") or "missing"
            if status == "skipped_unsupported_language":
                continue
            matched, counts = _tool_matches(run, labeled, skip_kinds) if status == "ok" else (set(), {"findings": 0})
            per_tool_runs[tool].append({"repo": repo, "status": status, **counts})
            for item in items:
                label = labels.get(item["item_id"])
                if label not in (POSITIVE, NEGATIVE):
                    continue
                group = GROUP_OF_KIND[item["kind"]]
                for scope in (repo, "all"):
                    cell = tally[(tool, group, scope)]
                    cell[f"labeled_{label}"] += 1
                    if item["item_id"] in matched:
                        cell[f"reported_{label}"] += 1
    results: dict[str, Any] = {}
    for (tool, group, scope), cell in sorted(tally.items()):
        reported = cell["reported_dead"] + cell["reported_alive"]
        results.setdefault(tool, {}).setdefault(group, {})[scope] = {
            "precision": _rate(cell["reported_dead"], reported),
            "recall": _rate(cell["reported_dead"], cell["labeled_dead"]),
            "reported_dead": cell["reported_dead"],
            "reported_alive": cell["reported_alive"],
            "labeled_dead": cell["labeled_dead"],
            "labeled_alive": cell["labeled_alive"],
        }
    return {"tools": tools, "scanner_versions": run_results.get("dead_code_scanner_versions") or {},
            "results": results, "runs": per_tool_runs, "excluded_labels": dict(sorted(excluded.items()))}


def _pct(rate: dict[str, Any]) -> str:
    if not rate["total"]:
        return "n/a"
    low, high = rate["ci95"]
    return f"{rate['rate']:.0%} ({rate['successes']}/{rate['total']}, {low:.0%}-{high:.0%})"


def render_markdown(scored: dict[str, Any]) -> str:
    lines = ["# Dead code against whole-repository labels", ""]
    for group in GROUPS:
        lines += [f"## {group.capitalize()}s", "", "| Tool | Precision | Recall |", "|---|---|---|"]
        for tool in scored["tools"]:
            if group not in TOOL_GROUPS.get(tool, GROUPS):
                continue
            cell = scored["results"].get(tool, {}).get(group, {}).get("all")
            if cell:
                lines.append(f"| {tool} | {_pct(cell['precision'])} | {_pct(cell['recall'])} |")
        lines.append("")
    lines += ["## Runs", "", "| Tool | Repo | Status | Findings | Other kinds | Unmatched |", "|---|---|---|---|---|---|"]
    for tool, runs in scored["runs"].items():
        for run in runs:
            lines.append(f"| {tool} | {run['repo']} | {run['status']} | {run.get('findings', 0)} | "
                         f"{run.get('other_kind', 0)} | {run.get('unmatched', 0)} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-results", required=True)
    parser.add_argument("--packet", required=True)
    parser.add_argument("--final", required=True, help="final_labels.jsonl from merge_labels.py")
    parser.add_argument("--skip-kind", action="append", default=[], help="leave out findings of this kind for every tool, e.g. export")
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--out-md", required=True)
    args = parser.parse_args(argv)
    labels = {row["item_id"]: row.get("label") for row in read_jsonl(Path(args.final))}
    run_results = json.loads(Path(args.run_results).read_text(encoding="utf-8"))
    scored = score(run_results, read_packet(Path(args.packet)), labels, frozenset(args.skip_kind))
    write_json_atomic(Path(args.out_json), scored)
    write_text_atomic(Path(args.out_md), render_markdown(scored))
    print(render_markdown(scored))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
