#!/usr/bin/env python3
"""Exact significance tests comparing Skylos with each other tool on one frozen round.

Dead code is paired: every tool is judged on the same labeled definitions, so each comparison is an exact
McNemar test on the items where exactly one of the two tools is right (reports a dead item, or stays silent on
an alive one). Security precision is compared with Fisher's exact test on each tool's true and false positives;
the same location can be flagged by several tools, so those samples overlap and the test is approximate.
All p-values are two-sided and Holm-corrected over the whole family of comparisons in the round.
"""
from __future__ import annotations

import argparse
import json
import sys
from math import comb
from pathlib import Path
from typing import Any

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from groundtruth.score import GROUP_OF_KIND, LabeledRepo, _tool_matches
from labeling.schema import read_jsonl, read_packet

SCHEMA_VERSION = 1
ALPHA = 0.05
DEAD_CODE_GROUPS = {"skylos": ("definition", "import"), "vulture": ("definition", "import"), "ruff_dead": ("import",)}
TOLERANCE = 1e-9


def mcnemar_exact(only_a: int, only_b: int) -> float:
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2**n
    return min(1.0, 2 * tail)


def fisher_exact(tp_a: int, fp_a: int, tp_b: int, fp_b: int) -> float:
    row_a, row_b, col = tp_a + fp_a, tp_b + fp_b, tp_a + tp_b
    total = row_a + row_b
    if row_a == 0 or row_b == 0:
        return 1.0

    def prob(x: int) -> float:
        return comb(row_a, x) * comb(row_b, col - x) / comb(total, col)

    observed = prob(tp_a)
    support = range(max(0, col - row_b), min(row_a, col) + 1)
    return min(1.0, sum(p for p in map(prob, support) if p <= observed * (1 + TOLERANCE)))


def holm(p_values: list[float]) -> list[float]:
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - rank) * p_values[index]))
        adjusted[index] = running
    return adjusted


def _reported(run_results: dict[str, Any], packet: list[dict[str, Any]]) -> dict[str, set[str]]:
    reported: dict[str, set[str]] = {}
    for case in run_results["case_results"]:
        labeled = LabeledRepo([item for item in packet if item["repo"] == case["repo"]])
        for tool, run in (case.get("dead_code_runs") or {}).items():
            matched, _ = _tool_matches(run, labeled)
            reported.setdefault(tool, set()).update(matched)
    return reported


def dead_code_comparisons(
    run_results: dict[str, Any], packet: list[dict[str, Any]], labels: dict[str, str | None], baseline: str = "skylos"
) -> list[dict[str, Any]]:
    reported = _reported(run_results, packet)
    rows = []
    for group in ("definition", "import"):
        items = [i for i in packet if GROUP_OF_KIND[i["kind"]] == group and labels.get(i["item_id"]) in ("dead", "alive")]
        for other in sorted(reported):
            if other == baseline or group not in DEAD_CODE_GROUPS.get(other, ()):
                continue
            only_a = only_b = 0
            per_repo: dict[str, list[int]] = {}
            for item in items:
                dead = labels[item["item_id"]] == "dead"
                right_a = (item["item_id"] in reported[baseline]) == dead
                right_b = (item["item_id"] in reported[other]) == dead
                if right_a == right_b:
                    continue
                counts = per_repo.setdefault(item["repo"], [0, 0])
                if right_a:
                    only_a += 1
                    counts[0] += 1
                else:
                    only_b += 1
                    counts[1] += 1
            rows.append({
                "category": "dead_code",
                "group": group,
                "tool": other,
                "test": "exact McNemar on items where exactly one tool is right",
                "only_skylos_right": only_a,
                "only_other_right": only_b,
                "per_repo": {repo: {"only_skylos_right": a, "only_other_right": b} for repo, (a, b) in sorted(per_repo.items())},
                "p": mcnemar_exact(only_a, only_b),
            })
    return rows


def security_comparisons(precision: dict[str, Any], baseline: str = "skylos") -> list[dict[str, Any]]:
    views = {s["scanner"]: s["views"]["with_adjudication"] for s in precision["strata"] if s["category"] == "security"}
    base = views[baseline]
    rows = []
    for tool in sorted(views):
        if tool == baseline:
            continue
        other = views[tool]
        rows.append({
            "category": "security",
            "group": "precision",
            "tool": tool,
            "test": "Fisher exact on true/false positives (samples overlap; approximate)",
            "skylos": [base["tp"], base["tp"] + base["fp"]],
            "other": [other["tp"], other["tp"] + other["fp"]],
            "p": fisher_exact(base["tp"], base["fp"], other["tp"], other["fp"]),
        })
    return rows


def analyze(run_results: dict[str, Any], packet: list[dict[str, Any]], labels: dict[str, str | None],
            precision: dict[str, Any] | None) -> dict[str, Any]:
    rows = dead_code_comparisons(run_results, packet, labels)
    if precision is not None:
        rows += security_comparisons(precision)
    for row, adjusted in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adjusted
        row["significant"] = adjusted < ALPHA
    return {"schema_version": SCHEMA_VERSION, "alpha": ALPHA, "correction": "Holm over all rows", "comparisons": rows}


def render_markdown(result: dict[str, Any], names: dict[str, str] | None = None) -> str:
    names = names or {}
    lines = [
        "| Comparison | Counts | p | p (Holm) | Holds at 0.05 |",
        "|---|---|---:|---:|---|",
    ]
    for row in result["comparisons"]:
        tool = names.get(row["tool"], row["tool"])
        if row["category"] == "dead_code":
            label = f"Dead {row['group']}s: Skylos vs {tool}"
            counts = f"only Skylos right {row['only_skylos_right']}, only {tool} right {row['only_other_right']}"
        else:
            label = f"Security precision: Skylos vs {tool}"
            counts = f"{row['skylos'][0]}/{row['skylos'][1]} vs {row['other'][0]}/{row['other'][1]}"
        lines.append(f"| {label} | {counts} | {row['p']:.4f} | {row['p_holm']:.4f} | {'yes' if row['significant'] else 'no'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-results", required=True)
    parser.add_argument("--packet", required=True)
    parser.add_argument("--final", required=True, help="whole-repo final_labels.jsonl")
    parser.add_argument("--security-precision", help="precision.json from labeling/score_precision.py")
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--out-md", required=True)
    args = parser.parse_args(argv)
    packet = read_packet(Path(args.packet))
    labels = {row["item_id"]: row["label"] for row in read_jsonl(Path(args.final))}
    run_results = json.loads(Path(args.run_results).read_text(encoding="utf-8"))
    precision = json.loads(Path(args.security_precision).read_text(encoding="utf-8")) if args.security_precision else None
    result = analyze(run_results, packet, labels, precision)
    Path(args.out_json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    Path(args.out_md).write_text(render_markdown(result), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
