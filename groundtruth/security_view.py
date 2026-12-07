#!/usr/bin/env python3
"""Write a copy of run_results.json with the dead-code runs removed.

`labeling/make_packet.py` samples both categories; dead code is already scored against the whole-repository
labels, so only security findings go to the blind packet. Run make_packet on this view with a `--per-tool` larger
than any tool's finding count, so every security finding is labeled rather than a sample.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def security_view(run_results: dict) -> dict:
    view = dict(run_results)
    view["dead_code_scanners"] = []
    view["case_results"] = [{**case, "dead_code_runs": {}} for case in run_results["case_results"]]
    return view


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_results")
    parser.add_argument("output")
    args = parser.parse_args(argv)
    data = json.loads(Path(args.run_results).read_text(encoding="utf-8"))
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(security_view(data), indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
