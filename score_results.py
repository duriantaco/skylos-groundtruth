#!/usr/bin/env python3
"""Score one batch of benchmark runs.

Every rate is intention-to-treat: a timeout, crash or unparseable output on an
in-scope case counts as a miss, never as a smaller denominator. A tool is only
compared on cases in languages it supports, and every rate ships with its
count and a Wilson 95% interval.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from pathlib import Path
from typing import Any

from cwe_matching import finding_matches_case_cwes
from report_markdown import render_markdown_report

SKIPPED = "skipped_unsupported_language"
DEFINITION_KINDS = frozenset({"function", "class", "type", "symbol", "file"})


def wilson_interval(successes: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    if total <= 0:
        return 0.0, 0.0
    p = successes / total
    denom = 1.0 + z * z / total
    centre = p + z * z / (2.0 * total)
    margin = z * math.sqrt(p * (1.0 - p) / total + z * z / (4.0 * total * total))
    return max(0.0, (centre - margin) / denom), min(1.0, (centre + margin) / denom)


def rate(successes: int, total: int) -> dict[str, Any]:
    low, high = wilson_interval(successes, total)
    return {
        "k": successes,
        "n": total,
        "pct": round(100.0 * successes / total, 1) if total else None,
        "ci95_pct": [round(100.0 * low, 1), round(100.0 * high, 1)] if total else None,
    }


def _median(values: list[float], digits: int = 2) -> float | None:
    return round(statistics.median(values), digits) if values else None


def _alerts_per_kloc(count: int, loc: int) -> float | None:
    if loc <= 0:
        return None
    return round(1000.0 * count / loc, 2)


def _finding_matches_target(
    finding: dict[str, Any],
    targets: list[dict[str, Any]],
    *,
    line_tolerance: int,
) -> tuple[bool, bool]:
    file_path = str(finding.get("file") or "")
    line = int(finding.get("line") or 0)
    file_match = False
    for target in targets:
        if file_path != str(target.get("file") or ""):
            continue
        file_match = True
        for span in target.get("ranges") or []:
            start = max(1, int(span["start_line"]) - line_tolerance)
            end = int(span["end_line"]) + line_tolerance
            if start <= line <= end:
                return True, True
    return False, file_match


def _brief(finding: dict[str, Any]) -> dict[str, Any]:
    return {
        "rule_id": finding.get("rule_id"),
        "file": finding.get("file"),
        "line": finding.get("line"),
        "severity": finding.get("severity"),
    }


def _failure_outcome(status: str) -> str:
    return status if status in {"timeout", "error"} else "error"


def score_cve_case(
    case: dict[str, Any],
    scanner_run: dict[str, Any],
    *,
    line_tolerance: int = 5,
    source_loc: int = 0,
) -> dict[str, Any]:
    targets = case.get("vulnerable_targets") or []
    case_cwes = case.get("cwes") or []
    status = str(scanner_run.get("status") or "missing")
    findings = (scanner_run.get("findings") or []) if status == "ok" else []

    exact_hits: list[dict[str, Any]] = []
    file_hits: list[dict[str, Any]] = []
    cwe_exact_hits: list[dict[str, Any]] = []
    cwe_file_hits: list[dict[str, Any]] = []
    for finding in findings:
        is_exact, is_file = _finding_matches_target(finding, targets, line_tolerance=line_tolerance)
        cwe_ok = finding_matches_case_cwes(finding, case_cwes)
        if is_exact:
            exact_hits.append(finding)
            if cwe_ok:
                cwe_exact_hits.append(finding)
        elif is_file:
            file_hits.append(finding)
            if cwe_ok:
                cwe_file_hits.append(finding)

    if status == SKIPPED:
        outcome = cwe_outcome = "skipped_language"
    elif status != "ok":
        outcome = cwe_outcome = _failure_outcome(status)
    else:
        outcome = "exact_hit" if exact_hits else ("file_hit" if file_hits else "miss")
        cwe_outcome = "cwe_exact_hit" if cwe_exact_hits else ("cwe_file_hit" if cwe_file_hits else "miss")

    return {
        "case_id": case["case_id"],
        "ghsa_id": case.get("ghsa_id"),
        "cve_id": case.get("cve_id"),
        "repo": case["repo"],
        "language": str(case.get("language") or case.get("ecosystem") or "").lower(),
        "published_at": case.get("published_at"),
        "vulnerable_commit_sha": case["vulnerable_commit_sha"],
        "advisory_url": case.get("advisory_url"),
        "cwes": case_cwes,
        "repo_referenced": bool(case.get("repo_referenced_in_skylos_source")),
        "outcome": outcome,
        "cwe_outcome": cwe_outcome,
        "status": status,
        "elapsed_seconds": scanner_run.get("elapsed_seconds"),
        "source_loc": source_loc,
        "total_repo_alerts": len(findings),
        "exact_hits": [_brief(f) for f in exact_hits],
        "file_hits": [_brief(f) for f in file_hits],
        "cwe_exact_hits": [_brief(f) for f in cwe_exact_hits],
        "cwe_file_hits": [_brief(f) for f in cwe_file_hits],
        "vulnerable_targets": targets,
    }


def summarize_cve_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    in_scope = [r for r in rows if r["status"] != SKIPPED]
    completed = [r for r in in_scope if r["status"] == "ok"]
    n = len(in_scope)
    cwe_exact = sum(1 for r in in_scope if r["cwe_outcome"] == "cwe_exact_hit")
    cwe_file = sum(1 for r in in_scope if r["cwe_outcome"] in {"cwe_exact_hit", "cwe_file_hit"})
    raw_exact = sum(1 for r in in_scope if r["outcome"] == "exact_hit")
    raw_file = sum(1 for r in in_scope if r["outcome"] in {"exact_hit", "file_hit"})
    alerts = [int(r["total_repo_alerts"]) for r in completed]
    per_kloc = [
        v
        for v in (_alerts_per_kloc(int(r["total_repo_alerts"]), int(r.get("source_loc") or 0)) for r in completed)
        if v is not None
    ]
    runtimes = [float(r["elapsed_seconds"]) for r in completed if r.get("elapsed_seconds") is not None]
    return {
        "cases": n,
        "completed": len(completed),
        "timeouts": sum(1 for r in in_scope if r["status"] == "timeout"),
        "errors": sum(1 for r in in_scope if r["status"] not in {"ok", "timeout"}),
        "caught_at_lines": rate(cwe_exact, n),
        "caught_at_lines_unreferenced_repos": rate(
            sum(1 for r in in_scope if r["cwe_outcome"] == "cwe_exact_hit" and not r.get("repo_referenced")),
            sum(1 for r in in_scope if not r.get("repo_referenced")),
        ),
        "caught_in_file": rate(cwe_file, n),
        "any_rule_at_lines": rate(raw_exact, n),
        "any_rule_in_file": rate(raw_file, n),
        "total_alerts": sum(alerts),
        "median_alerts_per_repo": _median([float(a) for a in alerts], 1),
        "median_alerts_per_kloc": _median(per_kloc),
        "median_runtime_seconds": _median(runtimes),
    }


def paired_against(
    rows_by_scanner: dict[str, list[dict[str, Any]]],
    reference: str,
    *,
    hit_outcomes: frozenset[str] = frozenset({"cwe_exact_hit"}),
) -> dict[str, dict[str, int]]:
    ref_rows = {r["case_id"]: r for r in rows_by_scanner.get(reference) or []}
    result: dict[str, dict[str, int]] = {}
    for scanner, rows in rows_by_scanner.items():
        if scanner == reference:
            continue
        counts = {"both": 0, "reference_only": 0, "other_only": 0, "neither": 0}
        for row in rows:
            ref = ref_rows.get(row["case_id"])
            if ref is None or row["status"] == SKIPPED or ref["status"] == SKIPPED:
                continue
            ref_hit = ref["cwe_outcome"] in hit_outcomes
            other_hit = row["cwe_outcome"] in hit_outcomes
            if ref_hit and other_hit:
                counts["both"] += 1
            elif ref_hit:
                counts["reference_only"] += 1
            elif other_hit:
                counts["other_only"] += 1
            else:
                counts["neither"] += 1
        if sum(counts.values()):
            result[scanner] = counts
    return result


def _dead_code_finding_matches_symbol(
    finding: dict[str, Any],
    target: dict[str, Any],
    *,
    line_tolerance: int,
) -> bool:
    if str(finding.get("file") or "") != str(target.get("file") or ""):
        return False
    target_kind = str(target.get("kind") or "")
    target_sym = str(target.get("symbol") or "").strip()
    finding_sym = str(finding.get("symbol") or "").strip()
    finding_rule = str(finding.get("rule_id") or "").lower()

    if target_kind == "file":
        return "unused_file" in finding_rule or finding_rule in {"sky-u006", "knip:files"}
    if target_sym and finding_sym:
        if finding_sym == target_sym or finding_sym.endswith(f".{target_sym}"):
            return True
    target_line = int(target.get("line") or 0)
    finding_line = int(finding.get("line") or 0)
    if target_line > 0 and finding_line > 0 and abs(finding_line - target_line) <= line_tolerance:
        return not finding_sym or not target_sym or finding_sym == target_sym
    return False


def _symbol_group(target: dict[str, Any]) -> str:
    return "definitions" if str(target.get("kind") or "") in DEFINITION_KINDS else "imports"


def score_dead_code_pr_case(
    case: dict[str, Any],
    scanner_run: dict[str, Any],
    *,
    line_tolerance: int = 5,
) -> dict[str, Any]:
    targets = case.get("removed_symbols") or []
    status = str(scanner_run.get("status") or "missing")
    findings = (scanner_run.get("findings") or []) if status == "ok" else []

    totals = {"definitions": 0, "imports": 0}
    matched = {"definitions": 0, "imports": 0}
    matched_names: list[str] = []
    for target in targets:
        group = _symbol_group(target)
        totals[group] += 1
        if any(_dead_code_finding_matches_symbol(f, target, line_tolerance=line_tolerance) for f in findings):
            matched[group] += 1
            matched_names.append(str(target.get("symbol") or target.get("file")))

    if status == SKIPPED:
        outcome = "skipped_language"
    elif status != "ok":
        outcome = _failure_outcome(status)
    else:
        outcome = "hit" if matched_names else "miss"

    return {
        "case_id": case["case_id"],
        "repo": case["repo"],
        "pr_number": case.get("pr_number"),
        "pr_url": case.get("pr_url"),
        "pr_title": case.get("pr_title"),
        "language": str(case.get("language") or "").lower(),
        "parent_commit_sha": case.get("parent_commit_sha"),
        "repo_referenced": bool(case.get("repo_referenced_in_skylos_source")),
        "status": status,
        "outcome": outcome,
        "elapsed_seconds": scanner_run.get("elapsed_seconds"),
        "total_definitions": totals["definitions"],
        "matched_definitions": matched["definitions"],
        "total_imports": totals["imports"],
        "matched_imports": matched["imports"],
        "matched_symbol_names": matched_names,
        "total_repo_findings": len(findings),
    }


def summarize_dead_code_pr_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    in_scope = [r for r in rows if r["status"] != SKIPPED]
    completed = [r for r in in_scope if r["status"] == "ok"]
    defs_total = sum(int(r["total_definitions"]) for r in in_scope)
    defs_hit = sum(int(r["matched_definitions"]) for r in in_scope)
    imports_total = sum(int(r["total_imports"]) for r in in_scope)
    imports_hit = sum(int(r["matched_imports"]) for r in in_scope)
    counts = [float(r["total_repo_findings"]) for r in completed]
    runtimes = [float(r["elapsed_seconds"]) for r in completed if r.get("elapsed_seconds") is not None]
    return {
        "cases": len(in_scope),
        "completed": len(completed),
        "timeouts": sum(1 for r in in_scope if r["status"] == "timeout"),
        "errors": sum(1 for r in in_scope if r["status"] not in {"ok", "timeout"}),
        "definitions_found": rate(defs_hit, defs_total),
        "definitions_found_unreferenced_repos": rate(
            sum(int(r["matched_definitions"]) for r in in_scope if not r.get("repo_referenced")),
            sum(int(r["total_definitions"]) for r in in_scope if not r.get("repo_referenced")),
        ),
        "imports_found": rate(imports_hit, imports_total),
        "prs_with_any_hit": rate(sum(1 for r in in_scope if r["outcome"] == "hit"), len(in_scope)),
        "median_findings_per_repo": _median(counts, 1),
        "median_runtime_seconds": _median(runtimes),
    }


def repo_run_row(case: dict[str, Any], entry: dict[str, Any], run: dict[str, Any] | None) -> dict[str, Any]:
    run = run or {"status": entry.get("checkout_status") or "missing", "findings": []}
    status = str(run.get("status") or "missing")
    findings = (run.get("findings") or []) if status == "ok" else []
    return {
        "case_id": case["case_id"],
        "repo": case["repo"],
        "language": str(case.get("language") or "").lower(),
        "commit_sha": case.get("commit_sha"),
        "status": status,
        "findings": len(findings),
        "high_or_critical": sum(
            1 for f in findings if str(f.get("severity") or "").upper() in {"CRITICAL", "HIGH"}
        ),
        "source_loc": int(entry.get("source_loc") or 0),
        "elapsed_seconds": run.get("elapsed_seconds"),
    }


def summarize_repo_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    in_scope = [r for r in rows if r["status"] != SKIPPED]
    completed = [r for r in in_scope if r["status"] == "ok"]
    per_kloc = [
        v for v in (_alerts_per_kloc(int(r["findings"]), int(r["source_loc"])) for r in completed) if v is not None
    ]
    runtimes = [float(r["elapsed_seconds"]) for r in completed if r.get("elapsed_seconds") is not None]
    return {
        "repos": len(in_scope),
        "completed": len(completed),
        "timeouts": sum(1 for r in in_scope if r["status"] == "timeout"),
        "errors": sum(1 for r in in_scope if r["status"] not in {"ok", "timeout"}),
        "total_findings": sum(int(r["findings"]) for r in completed),
        "high_or_critical": sum(int(r["high_or_critical"]) for r in completed),
        "median_findings_per_repo": _median([float(r["findings"]) for r in completed], 1),
        "median_findings_per_kloc": _median(per_kloc),
        "median_runtime_seconds": _median(runtimes),
    }


def _by_language(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row.get("language") or "unknown"), []).append(row)
    return grouped


def _per_language(rows_by_scanner: dict[str, list[dict[str, Any]]], summarize) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for scanner, rows in rows_by_scanner.items():
        for lang, lang_rows in _by_language(rows).items():
            if all(r["status"] == SKIPPED for r in lang_rows):
                continue
            out.setdefault(lang, {})[scanner] = summarize(lang_rows)
    return out


def summarize_details(details: dict[str, Any]) -> dict[str, Any]:
    """Recompute every aggregate from per-case rows.

    Batch scorecards and the cumulative ledger share this function, so a sum of
    batches is scored exactly like a single batch.
    """
    cve_rows: dict[str, list[dict[str, Any]]] = details.get("cve_rows") or {}
    pr_rows: dict[str, list[dict[str, Any]]] = details.get("dead_code_pr_rows") or {}
    sec_repo_rows: dict[str, list[dict[str, Any]]] = details.get("security_repo_rows") or {}
    dc_repo_rows: dict[str, list[dict[str, Any]]] = details.get("dead_code_repo_rows") or {}

    cve_by_lang_rows: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for scanner, rows in cve_rows.items():
        for lang, lang_rows in _by_language(rows).items():
            cve_by_lang_rows.setdefault(lang, {})[scanner] = lang_rows

    return {
        "security_cves": {
            "by_language": _per_language(cve_rows, summarize_cve_rows),
            "paired_vs_skylos_by_language": {
                lang: paired_against(rows_by_scanner, "skylos")
                for lang, rows_by_scanner in cve_by_lang_rows.items()
                if "skylos" in rows_by_scanner
            },
        },
        "dead_code_prs": {"by_language": _per_language(pr_rows, summarize_dead_code_pr_rows)},
        "security_cohort": {"by_language": _per_language(sec_repo_rows, summarize_repo_rows)},
        "dead_code_cohort": {"by_language": _per_language(dc_repo_rows, summarize_repo_rows)},
    }


def _runs_for(entry: dict[str, Any], key: str) -> dict[str, Any]:
    runs = entry.get(key)
    if runs:
        return runs
    return (entry.get("scanner_runs") or {}) if key == "security_runs" else {}


def _missing_run(entry: dict[str, Any]) -> dict[str, Any]:
    return {"status": entry.get("checkout_status") or "missing", "findings": []}


def build_details(
    manifest: dict[str, Any],
    run_results: dict[str, Any],
    *,
    line_tolerance: int = 5,
) -> dict[str, Any]:
    sec_scanners = list(run_results.get("security_scanners") or [])
    dc_scanners = list(run_results.get("dead_code_scanners") or [])
    by_case_id = {r["case_id"]: r for r in (run_results.get("case_results") or [])}
    cve_rows: dict[str, list[dict[str, Any]]] = {s: [] for s in sec_scanners}
    pr_rows: dict[str, list[dict[str, Any]]] = {s: [] for s in dc_scanners}
    sec_repo_rows: dict[str, list[dict[str, Any]]] = {s: [] for s in sec_scanners}
    dc_repo_rows: dict[str, list[dict[str, Any]]] = {s: [] for s in dc_scanners}

    for case in manifest.get("cve_cases") or []:
        entry = by_case_id.get(case["case_id"]) or {}
        loc = int(entry.get("source_loc") or 0)
        for scanner in sec_scanners:
            run = _runs_for(entry, "security_runs").get(scanner) or _missing_run(entry)
            cve_rows[scanner].append(score_cve_case(case, run, line_tolerance=line_tolerance, source_loc=loc))
    for case in manifest.get("dead_code_pr_cases") or []:
        entry = by_case_id.get(case["case_id"]) or {}
        for scanner in dc_scanners:
            run = _runs_for(entry, "dead_code_runs").get(scanner) or _missing_run(entry)
            pr_rows[scanner].append(score_dead_code_pr_case(case, run, line_tolerance=line_tolerance))
    for case in manifest.get("repo_cases") or []:
        entry = by_case_id.get(case["case_id"]) or {}
        for scanner in sec_scanners:
            sec_repo_rows[scanner].append(repo_run_row(case, entry, _runs_for(entry, "security_runs").get(scanner)))
        for scanner in dc_scanners:
            dc_repo_rows[scanner].append(repo_run_row(case, entry, _runs_for(entry, "dead_code_runs").get(scanner)))

    def nonempty(rows: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
        return {k: v for k, v in rows.items() if v}

    return {
        "cve_rows": nonempty(cve_rows),
        "dead_code_pr_rows": nonempty(pr_rows),
        "security_repo_rows": nonempty(sec_repo_rows),
        "dead_code_repo_rows": nonempty(dc_repo_rows),
    }


def build_scorecard(
    manifest: dict[str, Any],
    run_results: dict[str, Any],
    *,
    line_tolerance: int = 5,
) -> dict[str, Any]:
    details = build_details(manifest, run_results, line_tolerance=line_tolerance)
    return {
        "schema_version": 3,
        "kind": "batch",
        "batch_label": manifest.get("batch_label") or "",
        "harness_commit": manifest.get("harness_commit") or "",
        "line_tolerance": line_tolerance,
        "blindness_mode": manifest.get("blindness_mode") or run_results.get("blindness_mode") or "unknown",
        "temporal_cutoff_utc": manifest.get("temporal_cutoff_utc"),
        "collected_at_utc": manifest.get("generated_at_utc"),
        "finished_at_utc": run_results.get("finished_at_utc"),
        "pypi_release_proof": manifest.get("pypi_release_proof"),
        "manifest_sha256": run_results.get("manifest_sha256") or "",
        "selection_rules": manifest.get("selection_rules") or {},
        "batch_accounting": manifest.get("batch_accounting") or {},
        "previous_batches": manifest.get("previous_batches") or [],
        "runner": run_results.get("runner") or {},
        "timeout_seconds": run_results.get("timeout_seconds"),
        "security_scanners": list(run_results.get("security_scanners") or []),
        "dead_code_scanners": list(run_results.get("dead_code_scanners") or []),
        "scanner_versions": run_results.get("scanner_versions") or {},
        "scanner_commands": run_results.get("scanner_commands") or {},
        "scanner_scopes": run_results.get("scanner_scopes") or {},
        "exclusions_audit_counts": {
            "advisories": len(manifest.get("excluded_advisories_audit") or []),
            "dead_code_prs": len(manifest.get("excluded_dead_code_prs_audit") or []),
            "repos": len(manifest.get("excluded_repos_audit") or []),
        },
        "details": details,
        "summary": summarize_details(details),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Score one benchmark batch.")
    parser.add_argument("manifest", help="Path to manifest.json")
    parser.add_argument("run_results", help="Path to run_results.json")
    parser.add_argument(
        "--line-tolerance",
        type=int,
        default=5,
        help="Lines of slack around the vulnerable or removed hunk (default: 5).",
    )
    parser.add_argument("--out-json", default="results/scorecard.json")
    parser.add_argument("--out-md", default="results/REPORT.md")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    run_results = json.loads(Path(args.run_results).read_text(encoding="utf-8"))
    scorecard = build_scorecard(manifest, run_results, line_tolerance=args.line_tolerance)
    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(scorecard, indent=2) + "\n", encoding="utf-8")
    out_md = Path(args.out_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(render_markdown_report(scorecard), encoding="utf-8")
    print(f"Wrote scorecard -> {out_json}, report -> {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
