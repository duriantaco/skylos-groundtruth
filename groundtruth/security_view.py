#!/usr/bin/env python3
"""Write a copy of run_results.json with the dead-code runs removed.

`labeling/make_packet.py` samples both categories; dead code is already scored against the whole-repository
labels, so only security findings go to the blind packet. Run make_packet on this view with a `--per-tool` larger
than any tool's finding count, so every security finding is labeled rather than a sample.

`--include-suffixes` limits the security findings to files with those endings, for a round whose plan scores only some
files (a Terraform round scores `.tf` files, not the scripts or workflows next to them). The same rule applies to every
tool, and each run records how many of its findings were outside the scope.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _scoped_runs(runs: dict[str, Any], suffixes: tuple[str, ...]) -> dict[str, Any]:
    scoped: dict[str, Any] = {}
    for scanner, run in runs.items():
        if not isinstance(run, dict):
            scoped[scanner] = run
            continue
        findings = run.get("findings") or []
        kept = [f for f in findings if str(f.get("file") or "").lower().endswith(suffixes)]
        scoped[scanner] = {**run, "findings": kept, "finding_count": len(kept), "out_of_scope_findings": len(findings) - len(kept)}
    return scoped


def security_view(run_results: dict, include_suffixes: tuple[str, ...] = ()) -> dict:
    view = dict(run_results)
    view["dead_code_scanners"] = []
    view["case_results"] = [{**case, "dead_code_runs": {}} for case in run_results["case_results"]]
    if include_suffixes:
        suffixes = tuple(s.lower() for s in include_suffixes)
        view["file_scope"] = {"included_suffixes": list(suffixes)}
        view["case_results"] = [
            {
                **case,
                "security_runs": _scoped_runs(case.get("security_runs") or {}, suffixes),
                "scanner_runs": _scoped_runs(case.get("scanner_runs") or {}, suffixes),
            }
            for case in view["case_results"]
        ]
    return view


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_results")
    parser.add_argument("output")
    parser.add_argument("--include-suffixes", default="", help="Comma-separated file endings to keep, e.g. .tf,.tf.json")
    args = parser.parse_args(argv)
    suffixes = tuple(s.strip() for s in args.include_suffixes.split(",") if s.strip())
    data = json.loads(Path(args.run_results).read_text(encoding="utf-8"))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(security_view(data, suffixes), indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
