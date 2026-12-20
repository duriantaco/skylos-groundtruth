#!/usr/bin/env python3
"""Exact significance tests comparing Skylos with each other tool on one frozen round.

Dead code is paired: every tool is judged on the same labeled definitions, so each comparison is an exact
McNemar test on the items where exactly one of the two tools is right (reports a dead item, or stays silent on
an alive one). Security precision is compared with Fisher's exact test on each tool's true and false positives;
the same location can be flagged by several tools, so those samples overlap and the test is approximate.
All p-values are two-sided and Holm-corrected over the whole family of comparisons in the round.

Items inside one repository are not independent, so each comparison also gets a repo-level check: an exact
sign-flip test on the per-repository differences. It asks whether Skylos wins repository by repository rather
than in one repository; with k repositories that differ, its smallest possible p is 2 / 2**k.

With --plan, the round's plan.json names its primary claims. Those comparisons form their own Holm family, the
rest form a secondary family, and a primary claim holds only if both its corrected item-level and repo-level p
are below alpha. Without a plan every row is exploratory and one family.
"""
from __future__ import annotations

import argparse
import json
import sys
from itertools import product
from math import comb
from pathlib import Path
from typing import Any

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from groundtruth.action_tag_view import in_scoring_scope, sampled_by, scoring_scope
from groundtruth.score import GROUP_OF_KIND, TOOL_GROUPS, LabeledRepo, _tool_matches
from labeling.schema import read_jsonl, read_packet

SCHEMA_VERSION = 1
ALPHA = 0.05
TOLERANCE = 1e-9

PRIMARY_COMPARISONS = {
    "H1": {"row": ("dead_code", "definition", "vulture"), "claim_names": ("Vulture", "functions, methods and classes")},
    "H2": {"row": ("dead_code", "import", "ruff_dead"), "claim_names": ("Ruff F401", "imports")},
    "H3": {"row": ("security", "precision", "semgrep"), "claim_names": ("Semgrep p/default", "security precision")},
    "H_TS1": {"row": ("dead_code", "definition", "knip"), "claim_names": ("Knip", "definitions")},
    "H_GO1": {"row": ("dead_code", "definition", "go_deadcode"), "claim_names": ("go deadcode", "definitions")},
    "H_GO2": {"row": ("security", "precision", "gosec"), "claim_names": ("gosec", "security precision")},
    "H_TF1": {"row": ("security", "precision", "checkov"), "claim_names": ("Checkov", "security precision")},
    "H_TF2": {"row": ("security", "precision", "trivy"), "claim_names": ("Trivy", "security precision")},
}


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


def sign_flip(differences: list[float]) -> float:
    nonzero = [d for d in differences if d]
    if not nonzero:
        return 1.0
    observed = abs(sum(nonzero))
    if all(isinstance(d, int) for d in nonzero):
        ways = {0: 1}
        for d in nonzero:
            step: dict[int, int] = {}
            for total, count in ways.items():
                for moved in (total + d, total - d):
                    step[moved] = step.get(moved, 0) + count
            ways = step
        return sum(count for total, count in ways.items() if abs(total) >= observed) / 2 ** len(nonzero)
    hits = sum(1 for signs in product((1, -1), repeat=len(nonzero))
               if abs(sum(s * d for s, d in zip(signs, nonzero))) >= observed - TOLERANCE)
    return hits / 2 ** len(nonzero)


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
            if other == baseline or group not in TOOL_GROUPS.get(other, ()):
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
                "p_repo": sign_flip([a - b for a, b in per_repo.values()]),
            })
    return rows


def _per_repo_precision(
    key: dict[str, Any], final: dict[str, str | None], repos: dict[str, str],
    *, scope: dict[str, bool] | None = None,
) -> dict[str, dict[str, list[int]]]:
    counts: dict[str, dict[str, list[int]]] = {}
    for item_id, entry in key["items"].items():
        label = final.get(item_id)
        if label not in ("true_positive", "false_positive"):
            continue
        for flag in entry["flagged_by"]:
            scanner = flag["scanner"]
            if not sampled_by(entry, scanner) or not in_scoring_scope(entry, scanner, scope or {}):
                continue
            cell = counts.setdefault(scanner, {}).setdefault(repos[item_id], [0, 0])
            cell[0] += label == "true_positive"
            cell[1] += 1
    return counts


def security_comparisons(precision: dict[str, Any], baseline: str = "skylos",
                         per_repo: dict[str, dict[str, list[int]]] | None = None) -> list[dict[str, Any]]:
    views = {s["scanner"]: s["views"]["with_adjudication"] for s in precision["strata"] if s["category"] == "security"}
    base = views[baseline]
    per_repo = per_repo or {}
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
            **_repo_check(per_repo.get(baseline, {}), per_repo.get(tool, {})),
        })
    return rows


def _repo_check(base: dict[str, list[int]], other: dict[str, list[int]]) -> dict[str, Any]:
    shared = sorted(set(base) & set(other))
    differences = [base[r][0] / base[r][1] - other[r][0] / other[r][1] for r in shared]
    return {
        "per_repo": {r: {"skylos": base[r], "other": other[r]} for r in shared},
        "p_repo": sign_flip(differences) if shared else None,
    }


def primary_hypotheses(plan: dict[str, Any]) -> dict[tuple[str, str, str], str]:
    by_row = {}
    for hypothesis in plan["hypotheses"]["primary"]:
        spec = PRIMARY_COMPARISONS.get(hypothesis["id"])
        if spec is None:
            raise ValueError(f"plan hypothesis {hypothesis['id']} has no comparison mapped in PRIMARY_COMPARISONS")
        claim = hypothesis["claim"].lower()
        missing = [name for name in spec["claim_names"] if name.lower() not in claim]
        if missing:
            raise ValueError(f"plan hypothesis {hypothesis['id']} does not name {missing}; the mapping is stale")
        by_row[spec["row"]] = hypothesis["id"]
    return by_row


def _correct(rows: list[dict[str, Any]], decision_needs_repo_level: bool) -> None:
    for row, adjusted in zip(rows, holm([r["p"] for r in rows])):
        row["p_holm"] = adjusted
        row["significant"] = adjusted < ALPHA
    repo_rows = [r for r in rows if r.get("p_repo") is not None]
    for row, adjusted in zip(repo_rows, holm([r["p_repo"] for r in repo_rows])):
        row["p_repo_holm"] = adjusted
        row["holds_across_repos"] = row["significant"] and adjusted < ALPHA
    for row in rows:
        row.setdefault("p_repo_holm", None)
        row.setdefault("holds_across_repos", False)
        if decision_needs_repo_level:
            row["holds"] = row["holds_across_repos"]


def better_tool(row: dict[str, Any]) -> str | None:
    if row["category"] == "dead_code":
        skylos, other = row["only_skylos_right"], row["only_other_right"]
    else:
        skylos = row["skylos"][0] / row["skylos"][1] if row["skylos"][1] else 0.0
        other = row["other"][0] / row["other"][1] if row["other"][1] else 0.0
    if skylos == other:
        return None
    return "skylos" if skylos > other else row["tool"]


def analyze(run_results: dict[str, Any], packet: list[dict[str, Any]], labels: dict[str, str | None],
            precision: dict[str, Any] | None, security_per_repo: dict[str, dict[str, list[int]]] | None = None,
            plan: dict[str, Any] | None = None) -> dict[str, Any]:
    rows = dead_code_comparisons(run_results, packet, labels)
    if precision is not None:
        rows += security_comparisons(precision, per_repo=security_per_repo)
    if plan is None:
        _correct(rows, decision_needs_repo_level=False)
        return {"schema_version": SCHEMA_VERSION, "alpha": ALPHA,
                "correction": "Holm over all rows, separately for item-level and repo-level p", "comparisons": rows}
    primary = primary_hypotheses(plan)
    for row in rows:
        hypothesis = primary.get((row["category"], row["group"], row["tool"]))
        row["family"] = "primary" if hypothesis else "secondary"
        if hypothesis:
            row["hypothesis"] = hypothesis
        row["better"] = better_tool(row)
    found = {row["hypothesis"] for row in rows if row["family"] == "primary"}
    absent = sorted(set(primary.values()) - found)
    _correct([r for r in rows if r["family"] == "primary"], decision_needs_repo_level=True)
    _correct([r for r in rows if r["family"] == "secondary"], decision_needs_repo_level=False)
    rows.sort(key=lambda r: (r["family"] != "primary", r.get("hypothesis", "")))
    return {"schema_version": SCHEMA_VERSION, "alpha": ALPHA, "plan_round": plan["round"],
            "correction": "Holm over the primary claims, and separately over the secondary comparisons; "
                          "item-level and repo-level p corrected separately",
            "decision_rule": plan["hypotheses"]["decision_rule"],
            "primary_missing": absent, "comparisons": rows}


def render_markdown(result: dict[str, Any], names: dict[str, str] | None = None) -> str:
    if "plan_round" not in result:
        return _markdown_table(result["comparisons"], names)
    primary = [r for r in result["comparisons"] if r["family"] == "primary"]
    secondary = [r for r in result["comparisons"] if r["family"] == "secondary"]
    lines = [f"# Tests fixed by the plan of {result['plan_round']}", "", "## Primary claims", "",
             f"Decision rule: {result['decision_rule']}", ""]
    for row in primary:
        verdict = "holds" if row["holds"] else "does not hold"
        lines.append(f"- **{row['hypothesis']}**: {verdict} (p Holm {row['p_holm']:.4f}, repo-level p Holm "
                     f"{'n/a' if row['p_repo_holm'] is None else format(row['p_repo_holm'], '.4f')}; "
                     f"better: {row['better'] or 'neither'})")
    for missing in result["primary_missing"]:
        lines.append(f"- **{missing}**: not tested, the comparison produced no row")
    lines += ["", _markdown_table(primary, names), "## Secondary comparisons (descriptive)", "",
              _markdown_table(secondary, names)]
    return "\n".join(lines)


def _markdown_table(rows: list[dict[str, Any]], names: dict[str, str] | None = None) -> str:
    names = names or {}
    lines = [
        "| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |",
        "|---|---|---:|---:|---:|---|---|",
    ]
    for row in rows:
        tool = names.get(row["tool"], row["tool"])
        if row["category"] == "dead_code":
            label = f"Dead {row['group']}s: Skylos vs {tool}"
            counts = f"only Skylos right {row['only_skylos_right']}, only {tool} right {row['only_other_right']}"
        else:
            label = f"Security precision: Skylos vs {tool}"
            counts = f"{row['skylos'][0]}/{row['skylos'][1]} vs {row['other'][0]}/{row['other'][1]}"
        repo = "n/a" if row["p_repo_holm"] is None else f"{row['p_repo_holm']:.4f}"
        lines.append(
            f"| {label} | {counts} | {row['p']:.4f} | {row['p_holm']:.4f} | {repo} | "
            f"{'yes' if row['significant'] else 'no'} | {'yes' if row['holds_across_repos'] else 'no'} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-results", required=True)
    parser.add_argument("--packet", required=True)
    parser.add_argument("--final", required=True, help="whole-repo final_labels.jsonl")
    parser.add_argument("--security-precision", help="precision.json from labeling/score_precision.py")
    parser.add_argument("--security-key", help="key.json of the security packet, for the repo-level check")
    parser.add_argument("--security-final", help="final_labels.jsonl of the security packet")
    parser.add_argument("--security-packet", help="packet.jsonl of the security packet")
    parser.add_argument("--plan", help="the round's plan.json; its primary claims become their own Holm family")
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--out-md", required=True)
    args = parser.parse_args(argv)
    packet = read_packet(Path(args.packet))
    labels = {row["item_id"]: row["label"] for row in read_jsonl(Path(args.final))}
    run_results = json.loads(Path(args.run_results).read_text(encoding="utf-8"))
    precision = json.loads(Path(args.security_precision).read_text(encoding="utf-8")) if args.security_precision else None
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8")) if args.plan else None
    scope = (precision or {}).get("security_scope", {})
    if precision is not None and args.plan and scoring_scope(plan) != scope:
        parser.error("security precision must use the same scoring scope as the round plan")
    security_per_repo = None
    if args.security_key and args.security_final and args.security_packet:
        key = json.loads(Path(args.security_key).read_text(encoding="utf-8"))
        final = {row["item_id"]: row["label"] for row in read_jsonl(Path(args.security_final))}
        repos = {item["item_id"]: item["repo"] for item in read_packet(Path(args.security_packet))}
        security_per_repo = _per_repo_precision(key, final, repos, scope=scope)
    result = analyze(run_results, packet, labels, precision, security_per_repo, plan)
    Path(args.out_json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    Path(args.out_md).write_text(render_markdown(result), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
