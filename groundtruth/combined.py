#!/usr/bin/env python3
"""One claim over several rounds: add up the paired dead-code counts of each round's main claim and test the sum.

Reads the significance.json of every round given, takes the row of the claim named for it, and runs the same two exact tests as
significance.py on the sum: McNemar on the items where exactly one tool is right, and a sign flip on the difference per repository.
It is a single claim, so there is no correction. The claim holds only if both p-values are below 0.05 and Skylos is ahead.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from groundtruth.significance import ALPHA, PRIMARY_COMPARISONS, mcnemar_exact, sign_flip


def combine(rounds: list[tuple[str, str, dict[str, Any]]]) -> dict[str, Any]:
    """``rounds`` holds (round name, claim id, significance.json of that round)."""
    parts, per_repo = [], {}
    for name, claim, result in rounds:
        category, group, tool = PRIMARY_COMPARISONS[claim]["row"]
        row = next((r for r in result["comparisons"] if (r["category"], r["group"], r["tool"]) == (category, group, tool)), None)
        if row is None:
            raise ValueError(f"{name} has no {claim} comparison")
        repos = {repo: [c["only_skylos_right"], c["only_other_right"]] for repo, c in row["per_repo"].items()}
        twice = set(repos) & set(per_repo)
        if twice:
            raise ValueError(f"{sorted(twice)} is in two rounds")
        if [sum(c[i] for c in repos.values()) for i in (0, 1)] != [row["only_skylos_right"], row["only_other_right"]]:
            raise ValueError(f"{name}: the repositories do not add up to the total")
        per_repo.update(repos)
        parts.append({"round": name, "claim": claim, "tool": tool, "only_skylos_right": row["only_skylos_right"], "only_other_right": row["only_other_right"],
                      "repositories_that_differ": sum(a != b for a, b in repos.values())})
    ours, theirs = (sum(c[i] for c in per_repo.values()) for i in (0, 1))
    p, p_repo = mcnemar_exact(ours, theirs), sign_flip([a - b for a, b in per_repo.values()])
    return {"schema_version": 1, "claim": "H_ALL", "alpha": ALPHA, "rounds": parts, "only_skylos_right": ours, "only_other_right": theirs,
            "repositories_skylos_ahead": sum(a > b for a, b in per_repo.values()), "repositories_skylos_behind": sum(a < b for a, b in per_repo.values()),
            "p": p, "p_repo": p_repo, "ahead": "skylos" if ours > theirs else "others" if theirs > ours else None,
            "holds": ours > theirs and p < ALPHA and p_repo < ALPHA, "per_repo": per_repo}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rounds", nargs="+", metavar="ROUND:CLAIM", help="for example py-2026-12-r6:H1")
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args(argv)
    given = [item.split(":") for item in args.rounds]
    here = Path(__file__).resolve().parent
    result = combine([(name, claim, json.loads((here / name / "significance.json").read_text(encoding="utf-8"))) for name, claim in given])
    Path(args.out_json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"only Skylos right {result['only_skylos_right']}, only the others right {result['only_other_right']}, p = {result['p']:.4g}; repositories "
          f"{result['repositories_skylos_ahead']} ahead, {result['repositories_skylos_behind']} behind, p = {result['p_repo']:.4g}; holds: {result['holds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
