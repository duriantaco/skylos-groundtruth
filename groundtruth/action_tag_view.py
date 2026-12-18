#!/usr/bin/env python3
"""Security precision with the unpinned-GitHub-Action findings shown three ways.

The rubric does not say whether `uses: owner/action@v4` (a tag that can be moved, not a commit SHA) is a real
weakness, and the labelers split on it. Which items these are is read from the rule that reported them, never from a
label: Skylos SKY-D292 and Semgrep github-actions-mutable-action-tag.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from cloud_families import HARDENING_FAMILIES
from labeling.schema import read_jsonl, write_json_atomic

_SEMGREP_RULE = "github-actions-mutable-action-tag"


def is_action_tag(item: dict) -> bool:
    return any(
        rule == "SKY-D292" or rule.endswith("." + _SEMGREP_RULE)
        for flag in item["flagged_by"] for rule in flag["rule_ids"]
    )


def unlisted_by(item: dict, scanner: str) -> bool:
    """The tool reported this location only as findings it does not list in its own output (Skylos review items)."""
    return any(flag["scanner"] == scanner and flag.get("unlisted") is True for flag in item["flagged_by"])


def scoring_scope(plan: dict | None) -> dict[str, bool]:
    policy = str((plan or {}).get("scoring", {}).get("security", ""))
    scope: dict[str, bool] = {}
    if "listed findings only" in policy:
        scope = {"listed_only": True, "without_action_tags": "without action-tag" in policy}
    if "without hardening families" in policy:
        scope["without_hardening"] = True
    if "without supply-chain findings" in policy:   # unpinned references, the configuration counterpart of action tags
        scope["without_supply_chain"] = True
    return scope


def in_scoring_scope(item: dict, scanner: str, scope: dict[str, bool]) -> bool:
    return not (
        (scope.get("listed_only") and unlisted_by(item, scanner))
        or (scope.get("without_action_tags") and is_action_tag(item))
        or (scope.get("without_hardening") and item.get("family") in HARDENING_FAMILIES)
        or (scope.get("without_supply_chain") and item.get("family") == "supply_chain")
    )


def sampled_by(item: dict, scanner: str) -> bool:
    return f"security/{item['language']}/{scanner}" in item["sampled_in"]


def _count(ids: list[str], labels: dict[str, str | None]) -> list[int]:
    real = sum(labels.get(i) == "true_positive" for i in ids)
    return [real, real + sum(labels.get(i) == "false_positive" for i in ids)]


def view_dir(security: Path) -> Path:
    """A round scored with a later Skylos release keeps its sealed files and puts the files the page uses in scored/."""
    scored = security / "scored"
    return scored if (scored / "key.json").exists() else security


def action_tag_view(security: Path, *, listed_only: bool = False) -> dict:
    security = view_dir(security)
    items = json.loads((security / "key.json").read_text(encoding="utf-8"))["items"]
    final = {r["item_id"]: r["label"] for r in read_jsonl(security / "merged" / "final_labels.jsonl")}
    tags = {i for i, item in items.items() if is_action_tag(item)}
    votes = {}
    for path in sorted(security.glob("labels-*.jsonl")):
        labels = {r["item_id"]: r["label"] for r in read_jsonl(path)}
        votes[path.stem.removeprefix("labels-")] = _count(sorted(tags), labels)
    tools = {}
    for tool in sorted({flag["scanner"] for item in items.values() for flag in item["flagged_by"]}):
        ids = [i for i, item in items.items() if any(f["scanner"] == tool for f in item["flagged_by"])]
        unlisted = {i for i in ids if unlisted_by(items[i], tool)}
        if listed_only:
            ids = [i for i in ids if i not in unlisted and sampled_by(items[i], tool)]
        tools[tool] = {
            "action_tag_items": len(tags.intersection(ids)),
            "published": _count(ids, final),
            "without_action_tags": _count([i for i in ids if i not in tags], final),
            "action_tags_all_real": _count(ids, {**final, **dict.fromkeys(tags, "true_positive")}),
        }
        if unlisted and not listed_only:
            tools[tool]["unlisted_items"] = len(unlisted)
            tools[tool]["listed_without_action_tags"] = _count([i for i in ids if i not in tags and i not in unlisted], final)
    return {"action_tag_items": len(tags), "final": _count(sorted(tags), final), "labelers": votes, "tools": tools}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("security", type=Path, help="a round's security/ folder")
    args = parser.parse_args(argv)
    write_json_atomic(args.security / "action-tags.json", action_tag_view(args.security))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
