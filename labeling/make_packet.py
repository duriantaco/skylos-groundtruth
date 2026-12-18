#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from cloud_families import cloud_finding_family
from common import CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE, deterministic_sample, validate_commit_sha, validate_repo_slug
from cwe_matching import finding_cwe_families
from labeling.schema import (
    CATEGORIES,
    DEAD_CODE,
    SECURITY,
    UNSPECIFIED_FAMILY,
    dumps_line,
    family_description,
    sha256_path,
    validate_packet_item,
    write_json_atomic,
    write_text_atomic,
)

COHORT_TRACK = "unseen_repo_cohort"
RUN_FIELDS = {SECURITY: "security_runs", DEAD_CODE: "dead_code_runs"}
ITEM_ID_SCHEME = "sha256(seed + '\\n' + compact JSON array [category, repo, commit_sha, file, line, symbol_or_family])[:12]"

KNOWN_TOOL_NAMES = frozenset(
    {
        "skylos",
        "semgrep",
        "semgrep_audit",
        "codeql",
        "bandit",
        "ruff",
        "ruff_dead",
        "gosec",
        "bearer",
        "vulture",
        "knip",
        "go_deadcode",
        "deadcode",
        "pylint_dead",
        "dlint",
    }
)

_KIND_BY_RULE = {
    "F401": "import",
    "F841": "variable",
    "knip:unused_file": "file",
    "knip:exports": "export",
    "knip:nsExports": "export",
    "knip:types": "type",
    "knip:nsTypes": "type",
    "knip:classMembers": "attribute",
    "knip:enumMembers": "attribute",
    "go_deadcode:unreachable_func": "function",
    "DC01": "variable",
    "DC02": "function",
    "DC03": "class",
    "DC04": "method",
    "DC05": "attribute",
    "DC06": "other",
    "DC07": "import",
    "DC08": "method",
    "dead:function": "function",
    "dead:class": "class",
    "dead:name": "other",
    "W0611": "import",
}
_VULTURE_KIND = {
    "function": "function",
    "method": "method",
    "class": "class",
    "import": "import",
    "variable": "variable",
    "attribute": "attribute",
    "property": "method",
    "argument": "parameter",
}
_SKYLOS_CATALOG_KIND = {
    "SKY-U001": "function",
    "SKY-U002": "import",
    "SKY-U003": "variable",
    "SKY-U004": "class",
    "SKY-U006": "parameter",
    "SKY-U007": "attribute",
    "SKY-U008": "export",
    "SKY-E004": "export",
}
_MESSAGE_KIND_RE = re.compile(
    r"^unused[_ ](function|method|import|variable|class|parameter|file|attribute)(?:e?s)?\b",
    re.IGNORECASE,
)
_KIND_PRECEDENCE = (
    "file",
    "class",
    "method",
    "function",
    "type",
    "attribute",
    "variable",
    "parameter",
    "import",
    "export",
    "other",
)
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")


def normalize_kind(rule_id: str, message: str = "") -> str:
    rule = str(rule_id or "").strip()
    if rule in _KIND_BY_RULE:
        return _KIND_BY_RULE[rule]
    if rule.lower().startswith("vulture:"):
        return _VULTURE_KIND.get(rule.split(":", 1)[1].strip().lower(), "other")
    match = _MESSAGE_KIND_RE.match(str(message or "").strip())
    if match:
        return match.group(1).lower()
    return _SKYLOS_CATALOG_KIND.get(rule.upper(), "other")


def normalize_symbol(raw: Any, kind: str, file_path: str) -> str:
    text = str(raw or "").strip().strip("`'\"")
    if kind == "file":
        return text.rsplit("/", 1)[-1] or PurePosixPath(file_path).name
    if not text:
        return ""
    return re.split(r"[.:#]", text)[-1].strip("()*& ")


def clean_relative_path(raw: Any) -> str | None:
    text = str(raw or "").replace("\\", "/").strip()
    while text.startswith("./"):
        text = text[2:]
    if not text or text.startswith("/") or _WINDOWS_DRIVE_RE.match(text):
        return None
    if any(part in ("", ".", "..") for part in text.split("/")):
        return None
    return text


def parse_line(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return max(value, 0)
    if isinstance(value, str) and value.strip().split("-", 1)[0].isdigit():
        return int(value.strip().split("-", 1)[0])
    return 0


def claim_family(finding: dict[str, Any], language: str = "") -> str:
    if language in CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE:
        return cloud_finding_family(finding)
    families = finding_cwe_families(finding)
    return "+".join(sorted(families)) if families else UNSPECIFIED_FAMILY


def item_id_for(seed: str, key: tuple[Any, ...]) -> str:
    material = seed + "\n" + json.dumps(list(key), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


def _cohort_cases(run_results: dict[str, Any], manifest: dict[str, Any]) -> list[tuple[dict[str, Any], str, str, str]]:
    manifest_cases = {
        str(c.get("case_id")): c
        for c in manifest.get("repo_cases") or []
        if isinstance(c, dict) and str(c.get("track") or COHORT_TRACK) == COHORT_TRACK
    }
    cases: list[tuple[dict[str, Any], str, str, str]] = []
    for entry in run_results.get("case_results") or []:
        if not isinstance(entry, dict):
            continue
        case = manifest_cases.get(str(entry.get("case_id")))
        if case is None or entry.get("track") != COHORT_TRACK or entry.get("checkout_status") != "ok":
            continue
        repo = validate_repo_slug(str(case.get("repo") or ""))
        commit = validate_commit_sha(str(case.get("commit_sha") or ""))
        ran_commit = str(entry.get("commit_sha") or "")
        if ran_commit and validate_commit_sha(ran_commit) != commit:
            raise ValueError(f"{entry.get('case_id')}: run commit {ran_commit} differs from manifest commit {commit}")
        language = str(case.get("language") or entry.get("language") or "unknown").lower().strip() or "unknown"
        cases.append((entry, repo, commit, language))
    return cases


def _finding_claim(
    category: str,
    finding: dict[str, Any],
    repo: str,
    commit: str,
    language: str = "",
) -> tuple[tuple[Any, ...], dict[str, Any]] | None:
    file_path = clean_relative_path(finding.get("file"))
    if file_path is None:
        return None
    line = parse_line(finding.get("line"))
    if language in CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE and finding.get("block_line") is not None:
        # A configuration claim is about the block that declares the resource; tools differ only in which of its lines they print.
        line = parse_line(finding.get("block_line"))
    if category == DEAD_CODE:
        kind = normalize_kind(str(finding.get("rule_id") or ""), str(finding.get("message") or ""))
        symbol = normalize_symbol(finding.get("symbol"), kind, file_path)
        key = (DEAD_CODE, repo, commit, file_path, line, symbol)
        return key, {"kind": kind, "symbol": symbol}
    family = claim_family(finding, language)
    key = (SECURITY, repo, commit, file_path, line, family)
    return key, {"family": family}


def collect_pools(
    run_results: dict[str, Any],
    manifest: dict[str, Any],
) -> tuple[dict[tuple[str, str, str], dict[str, Any]], dict[tuple[Any, ...], dict[str, Any]]]:
    strata: dict[tuple[str, str, str], dict[str, Any]] = {}
    claims: dict[tuple[Any, ...], dict[str, Any]] = {}
    for entry, repo, commit, language in _cohort_cases(run_results, manifest):
        for category in CATEGORIES:
            runs = entry.get(RUN_FIELDS[category]) or {}
            for scanner, run in sorted(runs.items()):
                if not isinstance(run, dict) or run.get("status") == "skipped_unsupported_language":
                    continue
                stratum = strata.setdefault(
                    (category, language, str(scanner)),
                    {
                        "runs_ok": 0,
                        "runs_not_ok": 0,
                        "raw_findings": 0,
                        "unlabelable_findings": 0,
                        "claims": {},
                    },
                )
                if run.get("status") != "ok":
                    stratum["runs_not_ok"] += 1
                    continue
                stratum["runs_ok"] += 1
                for finding in run.get("findings") or []:
                    if not isinstance(finding, dict):
                        continue
                    stratum["raw_findings"] += 1
                    built = _finding_claim(category, finding, repo, commit, language)
                    if built is None:
                        stratum["unlabelable_findings"] += 1
                        continue
                    key, attrs = built
                    rule_id = str(finding.get("rule_id") or "")
                    own = stratum["claims"].setdefault(key, {"rule_ids": set(), "findings": 0})
                    own["rule_ids"].add(rule_id)
                    own["findings"] += 1
                    info = claims.setdefault(
                        key,
                        {"language": language, "kinds": set(), "by_scanner": {}},
                    )
                    if "kind" in attrs:
                        info["kinds"].add(attrs["kind"])
                    by_scanner = info["by_scanner"].setdefault(str(scanner), {"rule_ids": set(), "findings": 0, "unlisted": 0})
                    by_scanner["rule_ids"].add(rule_id)
                    by_scanner["findings"] += 1
                    by_scanner["unlisted"] += finding.get("listed") is False
    return strata, claims


def _choose_kind(kinds: set[str]) -> str:
    for kind in _KIND_PRECEDENCE:
        if kind in kinds:
            return kind
    return "other"


def _location(file_path: str, line: int) -> str:
    return f"{file_path}:{line}" if line > 0 else f"{file_path} (line not reported)"


def dead_code_claim(kind: str, symbol: str, file_path: str, line: int) -> str:
    where = _location(file_path, line)
    if kind == "file":
        return f"The file `{file_path}` is never imported, loaded or otherwise used, so it can be deleted."
    if not symbol:
        return f"The code at {where} is never used, so it can be removed."
    templates = {
        "import": "The import of `{s}` at {w} is never used, so it can be removed.",
        "variable": "The variable `{s}` assigned at {w} is never read, so the assignment can be removed.",
        "parameter": "The parameter `{s}` at {w} is never used, so it can be removed.",
        "attribute": "The member `{s}` at {w} is never used, so it can be removed.",
        "export": "The export `{s}` at {w} is never imported or used, so it can be removed.",
        "type": "The type `{s}` at {w} is never used, so it can be removed.",
        "other": "The code element `{s}` at {w} is never used, so it can be removed.",
    }
    template = templates.get(kind, "The {k} `{s}` defined at {w} is never used, so it can be removed.")
    return template.format(s=symbol, w=where, k=kind)


def security_claim(family: str, file_path: str, line: int, language: str = "") -> str:
    where = _location(file_path, line)
    if language in CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE:
        if family == UNSPECIFIED_FAMILY:
            return f"The configuration block at {where} has a security weakness (the kind of weakness is not specified)."
        return f"The configuration block at {where} has this weakness: {family_description(family)}."
    if family == UNSPECIFIED_FAMILY:
        return f"The code at {where} has a security weakness (the kind of weakness is not specified)."
    return f"The code at {where} has a security weakness: {family_description(family)}."


def permalink(repo: str, commit: str, file_path: str, line: int) -> str:
    url = f"https://github.com/{repo}/blob/{commit}/{quote(file_path)}"
    return f"{url}#L{line}" if line > 0 else url


def packet_item(item_id: str, key: tuple[Any, ...], info: dict[str, Any]) -> dict[str, Any]:
    category, repo, commit, file_path, line, last = key
    item: dict[str, Any] = {
        "item_id": item_id,
        "category": category,
        "language": info["language"],
        "repo": repo,
        "commit_sha": commit,
        "file": file_path,
        "line": line,
        "permalink": permalink(repo, commit, file_path, line),
    }
    if category == DEAD_CODE:
        kind = _choose_kind(info["kinds"])
        item.update(kind=kind, symbol=last, claim=dead_code_claim(kind, last, file_path, line))
    else:
        item.update(family=last, claim=security_claim(last, file_path, line, info["language"]))
    return validate_packet_item(item)


def _token_pattern(token: str, *, ignore_case: bool) -> re.Pattern[str]:
    flags = re.IGNORECASE if ignore_case else 0
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(token) + r"(?![A-Za-z0-9])", flags)


def scan_for_tool_identity(
    items: list[dict[str, Any]],
    tool_names: set[str],
    rule_ids: set[str],
) -> dict[str, Any]:
    patterns = [_token_pattern(n, ignore_case=True) for n in sorted(tool_names) if n]
    patterns += [_token_pattern(r, ignore_case=False) for r in sorted(rule_ids) if len(r) >= 3]
    generated_hits: list[str] = []
    repo_text_items = 0
    for item in items:
        repo_text = " ".join(str(item.get(f) or "") for f in ("repo", "file", "symbol"))
        generated = str(item["claim"])
        for value in (str(item.get("file") or ""), str(item.get("symbol") or "")):
            if value:
                generated = generated.replace(value, " ")
        generated += " " + " ".join(str(item.get(f) or "") for f in ("category", "language", "kind", "family"))
        if any(p.search(generated) for p in patterns):
            generated_hits.append(item["item_id"])
        if any(p.search(repo_text) for p in patterns):
            repo_text_items += 1
    return {"generated_text_hits": generated_hits, "items_whose_repo_text_mentions_a_tool_name_or_rule_id": repo_text_items}


def build_packet(
    run_results: dict[str, Any],
    manifest: dict[str, Any],
    *,
    seed: str,
    per_tool: int,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    if per_tool <= 0:
        raise ValueError("per_tool must be positive")
    strata, claims = collect_pools(run_results, manifest)

    key_to_id: dict[tuple[Any, ...], str] = {}
    id_to_key: dict[str, tuple[Any, ...]] = {}
    for key in claims:
        item_id = item_id_for(seed, key)
        if item_id in id_to_key and id_to_key[item_id] != key:
            raise ValueError(f"item id collision on {item_id}; choose a different seed")
        key_to_id[key] = item_id
        id_to_key[item_id] = key

    strata_out: list[dict[str, Any]] = []
    sampled_in: dict[str, list[str]] = {}
    for (category, language, scanner), stratum in sorted(strata.items()):
        name = f"{category}/{language}/{scanner}"
        pool = sorted(stratum["claims"])
        seed_material = f"{seed}:{category}:{language}:{scanner}"
        picked_ids = sorted(key_to_id[k] for k in deterministic_sample(pool, seed_material, per_tool))
        for item_id in picked_ids:
            sampled_in.setdefault(item_id, []).append(name)
        strata_out.append(
            {
                "stratum": name,
                "category": category,
                "language": language,
                "scanner": scanner,
                "seed_material": seed_material,
                "runs_ok": stratum["runs_ok"],
                "runs_not_ok": stratum["runs_not_ok"],
                "raw_findings": stratum["raw_findings"],
                "unlabelable_findings": stratum["unlabelable_findings"],
                "distinct_claims": len(pool),
                "sampled": len(picked_ids),
                "item_ids": picked_ids,
            }
        )

    items = [packet_item(item_id, id_to_key[item_id], claims[id_to_key[item_id]]) for item_id in sorted(sampled_in)]

    key_items: dict[str, Any] = {}
    for item_id in sorted(sampled_in):
        info = claims[id_to_key[item_id]]
        key_items[item_id] = {
            "category": id_to_key[item_id][0],
            "language": info["language"],
            **({"family": id_to_key[item_id][5]} if info["language"] in CLOUD_SOURCE_EXTENSIONS_BY_LANGUAGE else {}),
            "sampled_in": sorted(sampled_in[item_id]),
            "flagged_by": [
                {
                    "scanner": scanner,
                    "rule_ids": sorted(detail["rule_ids"]),
                    "findings": detail["findings"],
                    **({"unlisted": True} if detail["unlisted"] == detail["findings"] else {}),
                }
                for scanner, detail in sorted(info["by_scanner"].items())
            ],
        }

    tool_names = set(KNOWN_TOOL_NAMES)
    rule_ids: set[str] = set()
    for (_, _, scanner), stratum in strata.items():
        tool_names.add(scanner)
        for detail in stratum["claims"].values():
            rule_ids.update(r for r in detail["rule_ids"] if r)
    leak_scan = scan_for_tool_identity(items, tool_names, rule_ids)
    if leak_scan["generated_text_hits"]:
        raise ValueError(f"generated packet text names a tool or rule for items {leak_scan['generated_text_hits']}")

    key = {
        "schema_version": 1,
        "seed": seed,
        "per_tool": per_tool,
        "item_id_scheme": ITEM_ID_SCHEME,
        "strata": strata_out,
        "items": key_items,
    }
    return items, key, leak_scan


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Sample cohort findings per (category, language, scanner) into a tool-blind labeling packet and a sealed key."
    )
    parser.add_argument("--run-results", required=True, help="run_results.json from run_benchmark.py")
    parser.add_argument("--manifest", required=True, help="manifest.json the run used")
    parser.add_argument("--out-dir", required=True, help="Directory for packet.jsonl, key.json and commitment.json")
    parser.add_argument("--per-tool", type=int, default=25, help="Distinct claims to sample per stratum (default: 25)")
    parser.add_argument("--seed", default=None, help="Sampling seed (default: manifest_sha256 from run_results)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    run_results_path = Path(args.run_results)
    manifest_path = Path(args.manifest)
    run_results = json.loads(run_results_path.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    manifest_sha = sha256_path(manifest_path)
    recorded_sha = str(run_results.get("manifest_sha256") or "")
    if recorded_sha != manifest_sha:
        print(
            f"Error: manifest sha256 {manifest_sha} does not match run_results manifest_sha256 {recorded_sha or '(missing)'}",
            file=sys.stderr,
        )
        return 2
    seed = args.seed if args.seed is not None else recorded_sha
    seed_source = "cli" if args.seed is not None else "run_results.manifest_sha256"

    items, key, leak_scan = build_packet(run_results, manifest, seed=seed, per_tool=args.per_tool)

    out_dir = Path(args.out_dir)
    packet_path = out_dir / "packet.jsonl"
    write_text_atomic(packet_path, "".join(dumps_line(item) + "\n" for item in items))
    packet_sha = sha256_path(packet_path)

    key.update(
        packet_sha256=packet_sha,
        run_results_sha256=sha256_path(run_results_path),
        manifest_sha256=manifest_sha,
        seed_source=seed_source,
    )
    key_path = out_dir / "key.json"
    write_json_atomic(key_path, key)

    commitment = {
        "schema_version": 1,
        "seed": seed,
        "seed_source": seed_source,
        "per_tool": args.per_tool,
        "item_id_scheme": ITEM_ID_SCHEME,
        "run_results_sha256": key["run_results_sha256"],
        "manifest_sha256": manifest_sha,
        "packet_sha256": packet_sha,
        "key_sha256": sha256_path(key_path),
        "items": len(items),
        "strata": len(key["strata"]),
        "leak_scan": leak_scan,
    }
    write_json_atomic(out_dir / "commitment.json", commitment)
    print(
        f"Wrote {len(items)} items from {len(key['strata'])} strata -> {packet_path}\n"
        f"packet sha256 {packet_sha}\nkey sha256 {commitment['key_sha256']} (publish commitment.json before labeling; keep key.json sealed)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
