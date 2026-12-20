#!/usr/bin/env python3
"""Draw Python repositories for a whole-repository dead-code ground truth.

The draw ranks a recorded GitHub search population by sha256(seed:python:slug) and takes, in rank order, the
first repositories that are not excluded and whose definition count falls inside the window. Every skipped
repository is written to the manifest with its reason, so the draw can be recomputed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from collect_blind_set import (
    DEFAULT_EXCLUDED_LOGINS,
    MAX_SEARCH_RESULTS,
    cohort_query,
    cohort_rank,
    load_contamination_list,
)
from common import clone_repo_at_commit, github_get_all, github_get_json, sha256_file, validate_commit_sha, validate_repo_slug
from groundtruth.universe import LANGUAGE, SUPPORTED_LANGUAGES, repo_definitions
from labeling.schema import write_json_atomic


def _owner(slug: str) -> str:
    return slug.split("/", 1)[0].lower()


def _exclusion_reason(slug: str, item: dict[str, Any], contaminated: frozenset[str], used: frozenset[str]) -> str:
    if _owner(slug) in DEFAULT_EXCLUDED_LOGINS:
        return "excluded_owner"
    if item.get("fork") or item.get("archived"):
        return "fork_or_archived"
    if slug.lower() in contaminated:
        return "repo_referenced_in_skylos_source"
    if slug.lower() in used:
        return "used_in_earlier_benchmark_or_development"
    return ""


# Two repositories that share this part of their definitions are copies of one code base.
COPY_OVERLAP = 0.9


def _definitions(
    slug: str, sha: str, clone: Callable[[str, str, Path], Path], language: str = LANGUAGE
) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory(prefix="gt-draw-") as tmp:
        root = clone(slug, sha, Path(tmp) / "repo")
        entries, _unparsed = repo_definitions(root, language=language)
    return entries


def _copied_repo(names: frozenset, taken: dict[str, frozenset]) -> str:
    return next(
        (slug for slug, other in taken.items() if len(names & other) >= COPY_OVERLAP * len(names | other)), ""
    )


def draw(
    *,
    seed: str,
    population: list[dict[str, Any]],
    count: int,
    min_items: int,
    max_items: int,
    contaminated: frozenset[str],
    used: frozenset[str],
    head_of: Callable[[str, str], dict[str, Any]],
    clone: Callable[[str, str, Path], Path] = clone_repo_at_commit,
    language: str = LANGUAGE,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    cases: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    eligible: list[dict[str, Any]] = []
    for item in population:
        slug = validate_repo_slug(str(item["full_name"]))
        reason = _exclusion_reason(slug, item, contaminated, used)
        if reason:
            skipped.append({"repo": slug, "reason": reason})
        else:
            eligible.append(item)
    taken: dict[str, frozenset] = {}
    for item in sorted(eligible, key=lambda i: cohort_rank(seed, language, str(i["full_name"]))):
        if len(cases) >= count:
            break
        slug = validate_repo_slug(str(item["full_name"]))
        branch = str(item.get("default_branch") or "main")
        rank = cohort_rank(seed, language, slug)
        ref = head_of(slug, branch)
        sha = validate_commit_sha(str(ref.get("sha") or ""))
        try:
            entries = _definitions(slug, sha, clone, language=language)
        except Exception as exc:
            skipped.append({"repo": slug, "draw_rank": rank, "reason": f"clone_or_parse_failed:{str(exc)[:120]}"})
            continue
        items = len({(e["file"], e["line"], e["symbol"]) for e in entries})
        if not min_items <= items <= max_items:
            skipped.append({"repo": slug, "draw_rank": rank, "commit_sha": sha, "items": items,
                            "reason": "definitions_outside_window"})
            continue
        names = frozenset((e["file"], e["kind"], e["symbol"]) for e in entries)
        if copied := _copied_repo(names, taken):
            skipped.append({"repo": slug, "draw_rank": rank, "commit_sha": sha, "items": items,
                            "reason": f"copy_of:{copied}"})
            continue
        taken[slug] = names
        cases.append(
            {
                "case_id": f"gt-{language}-{slug.replace('/', '__').lower()}",
                "repo": slug,
                "language": language,
                "default_branch": branch,
                "commit_sha": sha,
                "commit_date": str((((ref.get("commit") or {}).get("committer")) or {}).get("date") or ""),
                "stars": int(item.get("stargazers_count") or 0),
                "size_kb": int(item.get("size") or 0),
                "created_at": str(item.get("created_at") or ""),
                "draw_rank": rank,
                "items": items,
            }
        )
    return cases, skipped


def _load_slugs(path: str) -> frozenset[str]:
    return load_contamination_list(path) if path else frozenset()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", required=True, help="The harness commit that fixed these parameters")
    parser.add_argument("--language", choices=SUPPORTED_LANGUAGES, default=LANGUAGE)
    parser.add_argument("--search-language", default="", help="GitHub's language to search, when it differs from the parser (javascript is parsed as typescript)")
    parser.add_argument("--created-after", required=True)
    parser.add_argument("--min-stars", type=int, default=200)
    parser.add_argument("--max-size-kb", type=int, default=50_000)
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--min-items", type=int, required=True)
    parser.add_argument("--max-items", type=int, required=True)
    parser.add_argument("--contamination", required=True, help="Repos named in the Skylos source")
    parser.add_argument("--used", required=True, help="Repos used in earlier benchmarks or development")
    parser.add_argument("--take-all", action="store_true", help="When fewer repositories than --count qualify, keep all that do")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args(argv)

    query = cohort_query(args.search_language or args.language, args.min_stars, args.created_after, args.max_size_kb)
    population = github_get_all(
        "/search/repositories",
        params={"q": query, "sort": "stars", "order": "desc", "per_page": 100},
        max_items=MAX_SEARCH_RESULTS,
        items_key="items",
    )
    slugs = sorted(str(i["full_name"]) for i in population)
    cases, skipped = draw(
        seed=args.seed,
        population=population,
        count=args.count,
        min_items=args.min_items,
        max_items=args.max_items,
        contaminated=_load_slugs(args.contamination),
        used=_load_slugs(args.used),
        head_of=lambda slug, branch: github_get_json(f"/repos/{slug}/commits/{branch}"),
        language=args.language,
    )
    if len(cases) < args.count and not (args.take_all and cases):
        raise SystemExit(f"only {len(cases)} of {args.count} repositories qualified")
    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": args.seed,
        "parameters": {
            "language": args.language,
            "search_language": args.search_language or args.language,
            "query": query,
            "count": args.count,
            "min_items": args.min_items,
            "max_items": args.max_items,
        },
        "population": {
            "size": len(slugs),
            "truncated_at_search_cap": len(population) >= MAX_SEARCH_RESULTS,
            "slugs_sha256": hashlib.sha256("\n".join(slugs).encode("utf-8")).hexdigest(),
            "slugs": slugs,
        },
        "exclusion_lists": {
            "contamination_sha256": sha256_file(Path(args.contamination)),
            "used_sha256": sha256_file(Path(args.used)),
        },
        "skipped": skipped,
        "cases": cases,
    }
    write_json_atomic(Path(args.output), manifest)
    print(json.dumps([{k: c[k] for k in ("repo", "commit_sha", "items")} for c in cases], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
