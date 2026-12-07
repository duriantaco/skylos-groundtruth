from __future__ import annotations

from typing import Any

CELL = {
    "cwe_exact_hit": "caught",
    "cwe_file_hit": "file only",
    "miss": "missed",
    "timeout": "timeout",
    "error": "error",
    "skipped_language": "n/a",
    "hit": "found",
}


def fmt_rate(r: dict[str, Any] | None) -> str:
    if not r or not r.get("n"):
        return "–"
    low, high = r["ci95_pct"]
    return f"{r['k']}/{r['n']} ({r['pct']:.0f}%, 95% CI {low:.0f}–{high:.0f}%)"


def fmt_num(value: Any) -> str:
    if value is None:
        return "–"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


IMPORTS_ONLY_SCANNERS = frozenset({"ruff_dead"})
NOT_CHECKED = "not checked (imports and locals only)"


def target_permalink(row: dict[str, Any]) -> str:
    targets = row.get("vulnerable_targets") or []
    if not targets:
        return f"https://github.com/{row['repo']}/commit/{row['vulnerable_commit_sha']}"
    first = targets[0]
    line = (first.get("ranges") or [{"start_line": 1}])[0]["start_line"]
    return f"https://github.com/{row['repo']}/blob/{row['vulnerable_commit_sha']}/{first['file']}#L{line}"


def _header(scorecard: dict[str, Any]) -> list[str]:
    pypi = scorecard.get("pypi_release_proof") or {}
    kind = scorecard.get("kind") or "batch"
    title = "Cumulative ledger" if kind == "ledger" else "Batch report"
    if scorecard.get("blindness_mode") != "strict_post_release":
        return [
            f"# NOT BLIND: development run with a hand-picked cutoff ({title.lower()})",
            "",
            f"- Cutoff `{scorecard.get('temporal_cutoff_utc')}` was chosen by hand, not taken from a PyPI release. "
            "Skylos may have been developed against these cases. Do not cite these numbers as blind.",
            "",
        ]
    lines = [
        f"# Skylos {pypi.get('version', '?')} blind benchmark: {title.lower()}",
        "",
        f"- Frozen release: `skylos=={pypi.get('version', '?')}`, last file uploaded to PyPI "
        f"`{pypi.get('published_at_utc', '?')}`",
        f"- Cutoff: only advisories and PRs published after `{scorecard.get('temporal_cutoff_utc')}` "
        f"(`{scorecard.get('blindness_mode')}`)",
        f"- Line tolerance: ±{scorecard.get('line_tolerance', 5)} lines around the patched hunk; "
        f"per-tool timeout {fmt_num(scorecard.get('timeout_seconds'))}s; timeouts and errors count as misses",
    ]
    if kind == "ledger":
        lines.append(f"- Batches merged: {len(scorecard.get('batches') or [])}")
        for problem in scorecard.get("chain_problems") or []:
            lines.append(f"- **Chain problem:** {problem}")
    else:
        lines.append(f"- Batch: `{scorecard.get('batch_label') or '-'}`, manifest sha256 `{scorecard.get('manifest_sha256')}`")
        lines.append(f"- Harness commit: `{scorecard.get('harness_commit') or 'unknown'}`")
        counts = scorecard.get("exclusions_audit_counts") or {}
        lines.append(
            f"- Exclusions logged with reasons in manifest.json: {counts.get('advisories', 0)} advisories, "
            f"{counts.get('dead_code_prs', 0)} PRs, {counts.get('repos', 0)} repos"
        )
    lines.append("")
    return lines


def _cve_matrix(scorecard: dict[str, Any]) -> list[str]:
    rows_by_scanner = (scorecard.get("details") or {}).get("cve_rows") or {}
    scanners = sorted(rows_by_scanner)
    if not scanners:
        return []
    by_case: dict[str, dict[str, Any]] = {}
    for scanner in scanners:
        for row in rows_by_scanner[scanner]:
            by_case.setdefault(row["case_id"], {"row": row, "cells": {}})["cells"][scanner] = row["cwe_outcome"]
    lines = ["### Every advisory", "", "| Advisory | Lang | CWE | Vulnerable code | " + " | ".join(scanners) + " |"]
    lines.append("|---|---|---|---|" + "---|" * len(scanners))
    for entry in sorted(by_case.values(), key=lambda e: str(e["row"].get("published_at") or "")):
        row = entry["row"]
        cells = [CELL.get(entry["cells"].get(s, ""), "–") for s in scanners]
        lines.append(
            f"| [{row.get('ghsa_id')}]({row.get('advisory_url')}) | {row.get('language')} | "
            f"{', '.join(row.get('cwes') or [])} | [code]({target_permalink(row)}) | " + " | ".join(cells) + " |"
        )
    lines.append("")
    return lines


def _skylos_losses(scorecard: dict[str, Any]) -> list[str]:
    rows_by_scanner = (scorecard.get("details") or {}).get("cve_rows") or {}
    skylos = {r["case_id"]: r for r in rows_by_scanner.get("skylos") or []}
    losses: list[str] = []
    for scanner, rows in sorted(rows_by_scanner.items()):
        if scanner == "skylos":
            continue
        for row in rows:
            ref = skylos.get(row["case_id"])
            if ref and row["cwe_outcome"] == "cwe_exact_hit" and ref["cwe_outcome"] != "cwe_exact_hit":
                rules = ", ".join(sorted({str(h.get("rule_id")) for h in row.get("cwe_exact_hits") or []}))
                losses.append(
                    f"- [{row.get('ghsa_id')}]({row.get('advisory_url')}): `{scanner}` caught it with {rules}; "
                    f"Skylos: {CELL.get(ref['cwe_outcome'], ref['cwe_outcome'])}"
                )
    if not losses:
        return []
    return ["### Advisories another tool caught and Skylos did not", "", *losses, ""]


def _security(scorecard: dict[str, Any]) -> list[str]:
    summary = (scorecard.get("summary") or {}).get("security_cves") or {}
    lines = ["## Category 1: Security", "", "### Advisories disclosed after the cutoff", ""]
    by_lang = summary.get("by_language") or {}
    if not by_lang:
        lines += ["No qualifying advisories yet.", ""]
    for lang in sorted(by_lang):
        lines += [
            f"**{lang}**",
            "",
            "| Tool | Cases | Caught at the vulnerable lines | Same, repos Skylos never references | Caught in the vulnerable file | Any rule at the lines | Timeouts / errors | Median alerts per repo | Median runtime (s) |",
            "|---|---:|---|---|---|---|---:|---:|---:|",
        ]
        for scanner, s in sorted(by_lang[lang].items()):
            lines.append(
                f"| `{scanner}` | {s['cases']} | {fmt_rate(s['caught_at_lines'])} | "
                f"{fmt_rate(s['caught_at_lines_unreferenced_repos'])} | {fmt_rate(s['caught_in_file'])} | "
                f"{fmt_rate(s['any_rule_at_lines'])} | {s['timeouts']} / {s['errors']} | "
                f"{fmt_num(s['median_alerts_per_repo'])} | {fmt_num(s['median_runtime_seconds'])} |"
            )
        paired = (summary.get("paired_vs_skylos_by_language") or {}).get(lang) or {}
        if paired:
            lines += ["", "| Compared with Skylos | Both caught | Only Skylos | Only the other tool | Neither |", "|---|---:|---:|---:|---:|"]
            for scanner, c in sorted(paired.items()):
                lines.append(f"| `{scanner}` | {c['both']} | {c['reference_only']} | {c['other_only']} | {c['neither']} |")
        lines.append("")
    lines += _skylos_losses(scorecard)
    lines += _cve_matrix(scorecard)
    cohort = ((scorecard.get("summary") or {}).get("security_cohort") or {}).get("by_language") or {}
    if cohort:
        lines += ["### Sampled repository cohort: alert volume and speed", ""]
        lines += _cohort_tables(cohort, "alerts")
    return lines


def _cohort_tables(by_lang: dict[str, Any], noun: str) -> list[str]:
    lines: list[str] = []
    for lang in sorted(by_lang):
        lines += [
            f"**{lang}**",
            "",
            f"| Tool | Repos | Completed | Timeouts / errors | Total {noun} | Median {noun} per repo | Median {noun} per kLOC | Median runtime (s) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for scanner, s in sorted(by_lang[lang].items()):
            lines.append(
                f"| `{scanner}` | {s['repos']} | {s['completed']} | {s['timeouts']} / {s['errors']} | {s['total_findings']} | "
                f"{fmt_num(s['median_findings_per_repo'])} | {fmt_num(s['median_findings_per_kloc'])} | "
                f"{fmt_num(s['median_runtime_seconds'])} |"
            )
        lines.append("")
    lines.append(
        f"Volume alone is not quality: precision comes from blind labels of a random sample of {noun} "
        "(see the labels report for this release, if published)."
    )
    lines.append("")
    return lines


def _dead_code(scorecard: dict[str, Any]) -> list[str]:
    summary = (scorecard.get("summary") or {}).get("dead_code_prs") or {}
    lines = ["## Category 2: Dead code", "", "### Cleanup PRs merged after the cutoff", ""]
    by_lang = summary.get("by_language") or {}
    if not by_lang:
        lines += ["No qualifying cleanup PRs yet.", ""]
    for lang in sorted(by_lang):
        lines += [
            f"**{lang}**",
            "",
            "| Tool | PRs | Removed functions/classes/files flagged | Same, repos Skylos never references | Removed imports flagged | PRs with any hit | Timeouts / errors | Median findings per repo |",
            "|---|---:|---|---|---|---|---:|---:|",
        ]
        for scanner, s in sorted(by_lang[lang].items()):
            lines.append(
                f"| `{scanner}` | {s['cases']} | "
                + (f"{NOT_CHECKED} | {NOT_CHECKED} | " if scanner in IMPORTS_ONLY_SCANNERS else
                   f"{fmt_rate(s['definitions_found'])} | {fmt_rate(s['definitions_found_unreferenced_repos'])} | ")
                + f"{fmt_rate(s['imports_found'])} | "
                f"{fmt_rate(s['prs_with_any_hit'])} | {s['timeouts']} / {s['errors']} | {fmt_num(s['median_findings_per_repo'])} |"
            )
        lines.append("")
    rows_by_scanner = (scorecard.get("details") or {}).get("dead_code_pr_rows") or {}
    if rows_by_scanner:
        scanners = sorted(s for s in rows_by_scanner if s not in IMPORTS_ONLY_SCANNERS)
        by_case: dict[str, dict[str, Any]] = {}
        for scanner in scanners:
            for row in rows_by_scanner[scanner]:
                entry = by_case.setdefault(row["case_id"], {"row": row, "cells": {}})
                if row["status"] == "ok":
                    entry["cells"][scanner] = f"{row['matched_definitions']}/{row['total_definitions']}"
                else:
                    entry["cells"][scanner] = CELL.get(row["outcome"], row["outcome"])
        lines += ["### Every cleanup PR (removed definitions flagged)", "", "| PR | Lang | " + " | ".join(scanners) + " |"]
        lines.append("|---|---|" + "---|" * len(scanners))
        for entry in by_case.values():
            row = entry["row"]
            lines.append(
                f"| [{row['repo']}#{row.get('pr_number')}]({row.get('pr_url')}) | {row['language']} | "
                + " | ".join(entry["cells"].get(s, "–") for s in scanners)
                + " |"
            )
        lines.append("")
    cohort = ((scorecard.get("summary") or {}).get("dead_code_cohort") or {}).get("by_language") or {}
    if cohort:
        lines += ["### Sampled repository cohort: finding volume and speed", ""]
        lines += _cohort_tables(cohort, "findings")
    return lines


def _tools(scorecard: dict[str, Any]) -> list[str]:
    versions = scorecard.get("scanner_versions") or {}
    commands = scorecard.get("scanner_commands") or {}
    lines = ["## Tools, versions and exact commands", "", "| Category | Tool | Version | Command |", "|---|---|---|---|"]
    for category in ("security", "dead_code"):
        for scanner, command in sorted((commands.get(category) or {}).items()):
            lines.append(f"| {category} | `{scanner}` | `{versions.get(scanner, '?')}` | `{command}` |")
    lines.append("")
    return lines


def render_markdown_report(scorecard: dict[str, Any]) -> str:
    lines = _header(scorecard) + _security(scorecard) + _dead_code(scorecard) + _tools(scorecard)
    return "\n".join(lines).rstrip() + "\n"
