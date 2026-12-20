#!/usr/bin/env python3
"""Rebuild go_deadcode's findings in a published run_results.json from its raw output.

The go-2026-12 run read the wrong field of `deadcode -json` and dropped every finding, and took `null` (nothing is
dead) for an error. The tool is not judged again and no label is read: this only parses what it printed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from common import normalize_go_deadcode_findings


def renormalize(run_results: dict, raw_dir: Path) -> dict:
    for case in run_results["case_results"]:
        run = case["dead_code_runs"]["go_deadcode"]
        packages = json.loads((raw_dir / f"{case['case_id']}.json").read_text(encoding="utf-8")) or []
        findings = normalize_go_deadcode_findings(packages, Path("/"))
        run.update(status="ok", error=None, finding_count=len(findings), findings=[f.to_dict() for f in findings])
    return run_results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_results", type=Path)
    parser.add_argument("raw_dir", type=Path, help="one `deadcode -json ./...` output per case, named <case_id>.json")
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    corrected = renormalize(json.loads(args.run_results.read_text(encoding="utf-8")), args.raw_dir)
    args.output.write_text(json.dumps(corrected, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
