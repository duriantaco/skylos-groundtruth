#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from groundtruth.action_tag_view import in_scoring_scope, scoring_scope
from labeling.merge_labels import ADJUDICATED, SINGLE_AI, UNANIMOUS
from labeling.schema import (
    CATEGORIES,
    NEGATIVE_LABEL,
    POSITIVE_LABEL,
    UNSURE,
    read_jsonl,
    sha256_path,
    write_json_atomic,
    write_text_atomic,
)

Z95 = 1.959963984540054
VIEWS = {
    "ai_unanimous": frozenset({UNANIMOUS, SINGLE_AI}),
    "with_adjudication": frozenset({UNANIMOUS, SINGLE_AI, ADJUDICATED}),
}


def wilson_interval(successes: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = successes / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def cohens_kappa(pairs: list[tuple[str, str]]) -> float | None:
    n = len(pairs)
    if n == 0:
        return None
    left = Counter(a for a, _ in pairs)
    right = Counter(b for _, b in pairs)
    observed = sum(1 for a, b in pairs if a == b) / n
    expected = sum(left[c] * right[c] for c in set(left) | set(right)) / (n * n)
    if expected >= 1.0:
        return None
    return (observed - expected) / (1.0 - expected)


def view_counts(category: str, item_ids: list[str], final: dict[str, dict[str, Any]], accepted: frozenset[str]) -> dict[str, Any]:
    positive, negative = POSITIVE_LABEL[category], NEGATIVE_LABEL[category]
    tp = fp = 0
    excluded: Counter[str] = Counter()
    for item_id in item_ids:
        record = final.get(item_id)
        if record is None or record.get("provenance") not in accepted or record.get("label") is None:
            excluded["unresolved"] += 1
        elif record["label"] == positive:
            tp += 1
        elif record["label"] == negative:
            fp += 1
        else:
            excluded[str(record["label"])] += 1
    decided = tp + fp
    interval = wilson_interval(tp, decided)
    excluded_keys = ("test_only", UNSURE, "unresolved") if category == "dead_code" else (UNSURE, "unresolved")
    return {
        "sampled": len(item_ids),
        "tp": tp,
        "fp": fp,
        "excluded": {k: excluded.get(k, 0) for k in excluded_keys},
        "precision": tp / decided if decided else None,
        "ci95_low": interval[0] if interval else None,
        "ci95_high": interval[1] if interval else None,
    }


def adjudication_effect(category: str, item_ids: list[str], final: dict[str, dict[str, Any]]) -> dict[str, int]:
    labels = Counter(
        final[i]["label"] for i in item_ids if i in final and final[i].get("provenance") == ADJUDICATED
    )
    return {
        "items": sum(labels.values()),
        "tp": labels.get(POSITIVE_LABEL[category], 0),
        "fp": labels.get(NEGATIVE_LABEL[category], 0),
        "other": sum(labels.values()) - labels.get(POSITIVE_LABEL[category], 0) - labels.get(NEGATIVE_LABEL[category], 0),
    }


def agreement(
    labels_a: dict[str, dict[str, Any]],
    labels_b: dict[str, dict[str, Any]],
    language_of: dict[str, str],
) -> dict[str, Any]:
    groups: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for item_id in sorted(set(labels_a) & set(labels_b)):
        category = str(labels_a[item_id].get("category"))
        pair = (str(labels_a[item_id].get("label")), str(labels_b[item_id].get("label")))
        groups[(category, "all")].append(pair)
        groups[(category, language_of.get(item_id, "unknown"))].append(pair)
    out: dict[str, Any] = {}
    for (category, language), pairs in sorted(groups.items()):
        kappa = cohens_kappa(pairs)
        out.setdefault(category, {})[language] = {
            "items_labeled_by_both": len(pairs),
            "raw_agreement": sum(1 for a, b in pairs if a == b) / len(pairs),
            "cohens_kappa": kappa,
        }
    return out


def _audited(final: dict[str, dict[str, Any]], item_ids: Any) -> list[tuple[str, str]]:
    return [
        (str(final[i]["label"]), str(final[i]["audit"]["label"]))
        for i in item_ids
        if i in final and final[i].get("audit") and final[i].get("provenance") == SINGLE_AI
    ]


def _audit_pairs(final: dict[str, dict[str, Any]], item_ids: Any) -> tuple[list[tuple[str, str]], int]:
    """Audited (AI, human) label pairs the human could decide, and how many the human marked unsure."""
    audited = _audited(final, item_ids)
    decided = [pair for pair in audited if pair[1] != UNSURE]
    return decided, len(audited) - len(decided)


def audit_agreement(final: dict[str, dict[str, Any]], language_of: dict[str, str]) -> dict[str, Any]:
    """How often the blind human audit gave the single AI labeler's label."""
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for item_id, record in sorted(final.items()):
        if record.get("audit") and record.get("provenance") == SINGLE_AI:
            category = str(record.get("category"))
            groups[(category, "all")].append(item_id)
            groups[(category, language_of.get(item_id, "unknown"))].append(item_id)
    out: dict[str, Any] = {}
    for (category, language), ids in sorted(groups.items()):
        pairs, unsure = _audit_pairs(final, ids)
        out.setdefault(category, {})[language] = {
            "items_audited": len(pairs),
            "auditor_unsure": unsure,
            "raw_agreement": sum(1 for a, b in pairs if a == b) / len(pairs) if pairs else None,
            "cohens_kappa": cohens_kappa(pairs),
        }
    return out


def score(
    key: dict[str, Any],
    final: dict[str, dict[str, Any]],
    labels_a: dict[str, dict[str, Any]],
    labels_b: dict[str, dict[str, Any]] | None,
    *,
    plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    scope = scoring_scope(plan)
    strata_out: list[dict[str, Any]] = []
    for stratum in key.get("strata") or []:
        category = stratum["category"]
        item_ids = list(stratum["item_ids"])
        if scope and category == "security":
            item_ids = [item_id for item_id in item_ids
                        if in_scoring_scope(key["items"][item_id], stratum["scanner"], scope)]
        strata_out.append(
            {
                "stratum": stratum["stratum"],
                "category": category,
                "language": stratum["language"],
                "scanner": stratum["scanner"],
                "distinct_claims": stratum["distinct_claims"],
                "raw_findings": stratum["raw_findings"],
                "unlabelable_findings": stratum["unlabelable_findings"],
                "runs_ok": stratum["runs_ok"],
                "runs_not_ok": stratum["runs_not_ok"],
                "views": {name: view_counts(category, item_ids, final, accepted) for name, accepted in VIEWS.items()},
                "adjudicated": adjudication_effect(category, item_ids, final),
                **({} if labels_b is not None else {"audit": _stratum_audit(final, item_ids)}),
            }
        )
    provenance = Counter(str(r.get("provenance")) for r in final.values())
    language_of = {item_id: info.get("language", "unknown") for item_id, info in (key.get("items") or {}).items()}
    coverage = {
        "packet_items": len(key.get("items") or {}),
        "final_records": len(final),
        "provenance": dict(sorted(provenance.items())),
        "labeled_by_a": len(labels_a),
    }
    scope_field = {"security_scope": scope} if scope else {}
    if labels_b is None:
        return {
            **scope_field,
            "labeler_mode": "single",
            "strata": strata_out,
            "audit_agreement": audit_agreement(final, language_of),
            "coverage": {**coverage, "audited": sum(1 for r in final.values() if r.get("audit"))},
        }
    return {
        **scope_field,
        "labeler_mode": "two",
        "strata": strata_out,
        "agreement": agreement(labels_a, labels_b, language_of),
        "coverage": {
            **coverage,
            "labeled_by_b": len(labels_b),
            "labeled_by_both": len(set(labels_a) & set(labels_b)),
        },
    }


def _stratum_audit(final: dict[str, dict[str, Any]], item_ids: list[str]) -> dict[str, int]:
    pairs, unsure = _audit_pairs(final, item_ids)
    return {"items": len(pairs), "agree": sum(1 for a, b in pairs if a == b), "auditor_unsure": unsure}


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{100 * value:.1f}%"


def _view_cell(view: dict[str, Any]) -> str:
    if view["precision"] is None:
        return f"n/a ({view['tp']}/{view['tp'] + view['fp']})"
    return f"{_pct(view['precision'])} [{_pct(view['ci95_low'])}, {_pct(view['ci95_high'])}] ({view['tp']}/{view['tp'] + view['fp']})"


def _markdown_intro(report: dict[str, Any]) -> list[str]:
    labelers = ", ".join(f"{m['labeler']} ({m['vendor']}, {m['model']})" for m in report["labelers"])
    single = report.get("labeler_mode") == "single"
    lines = [
        "# Precision on the blind labeled sample",
        "",
        f"- Packet sha256: `{report['packet_sha256']}`",
        f"- Key sha256: `{report['key_sha256']}`",
        f"- Final labels sha256: `{report['final_labels_sha256']}`",
        f"- AI labeler{'' if single else 's'}: {labelers}",
        "",
        "Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another "
        "tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, "
        "`alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, "
        "`false_positive` is FP, `unsure` is excluded and counted.",
        "",
    ]
    if report.get("security_scope"):
        scope_flags = report["security_scope"]
        parts = []
        if scope_flags.get("listed_only"):
            parts.append("Only findings each scanner lists are scored in the security sample.")
            if scope_flags.get("without_action_tags"):
                parts.append("GitHub Action tag findings are excluded.")
        if scope_flags.get("without_hardening"):
            parts.append("Claims of the hardening families (customer-managed keys, resilience, housekeeping) are excluded.")
        if scope_flags.get("without_supply_chain"):
            parts.append("Supply-chain claims (references by a movable tag or version range) are excluded.")
        lines += [" ".join(parts), ""]
    if single:
        return lines + [
            "One AI labeler labeled every item. A human never changes a label the AI gave; the human only decides "
            "items the AI marked `unsure` or answered invalidly, and blindly re-labels a seeded audit sample whose "
            "agreement with the AI is reported below.",
            "",
            "- **AI only**: the AI labeler's own labels. No human input.",
            "- **With adjudication**: the same plus the human decision on every item the AI could not settle. "
            "The Adjudicated column shows how many of the tool's items a human decided and which way.",
            "",
        ]
    return lines + [
        "- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.",
        "- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. "
        "The Adjudicated column shows how many of the tool's items were decided that way and how; "
        "`adjudications.jsonl` names the adjudicator of each.",
        "",
    ]


def _markdown_strata(report: dict[str, Any]) -> list[str]:
    single = report.get("labeler_mode") == "single"
    ai_title = "AI-only precision" if single else "AI-unanimous precision"
    lines: list[str] = []
    for category in CATEGORIES:
        rows = [s for s in report["strata"] if s["category"] == category]
        if not rows:
            continue
        title = "Dead code" if category == "dead_code" else "Security"
        excluded_header = "Excluded (test_only/unsure/unresolved)" if category == "dead_code" else "Excluded (unsure/unresolved)"
        audit_header = " | Audit agrees" if single else ""
        lines += [
            f"## {title}",
            "",
            f"| Language | Tool | Distinct claims | Sampled | {ai_title} | {excluded_header} | With adjudication | {excluded_header} | Adjudicated (TP/FP/other){audit_header} |",
            "|---|---|---:|---:|---|---|---|---|---|" + ("---|" if single else ""),
        ]
        for row in rows:
            ai, adj = row["views"]["ai_unanimous"], row["views"]["with_adjudication"]
            effect = row["adjudicated"]
            audit_cell = f" | {row['audit']['agree']}/{row['audit']['items']}" if single else ""
            lines.append(
                f"| {row['language']} | {row['scanner']} | {row['distinct_claims']} | {ai['sampled']} | {_view_cell(ai)} | "
                f"{'/'.join(str(v) for v in ai['excluded'].values())} | {_view_cell(adj)} | "
                f"{'/'.join(str(v) for v in adj['excluded'].values())} | {effect['tp']}/{effect['fp']}/{effect['other']}{audit_cell} |"
            )
        lines.append("")
    return lines


def _markdown_agreement(report: dict[str, Any]) -> list[str]:
    single = report.get("labeler_mode") == "single"
    title = "Agreement between the blind human audit and the AI labeler" if single else "Agreement between the AI labelers"
    count_key = "items_audited" if single else "items_labeled_by_both"
    unsure_header = " | Auditor unsure (not counted)" if single else ""
    lines = [
        f"## {title}",
        "",
        f"| Category | Language | Items | Raw agreement | Cohen's kappa{unsure_header} |",
        "|---|---|---:|---:|---:|" + ("---:|" if single else ""),
    ]
    for category, by_language in report["audit_agreement" if single else "agreement"].items():
        for language, stats in by_language.items():
            kappa = "n/a" if stats["cohens_kappa"] is None else f"{stats['cohens_kappa']:.3f}"
            unsure_cell = f" | {stats['auditor_unsure']}" if single else ""
            lines.append(f"| {category} | {language} | {stats[count_key]} | {_pct(stats['raw_agreement'])} | {kappa}{unsure_cell} |")
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    coverage = report["coverage"]
    provenance = ", ".join(f"{k} {v}" for k, v in coverage["provenance"].items()) or "none"
    if report.get("labeler_mode") == "single":
        labeled = f"- Packet items: {coverage['packet_items']}; labeled by the AI: {coverage['labeled_by_a']}; audited: {coverage['audited']}"
    else:
        labeled = f"- Packet items: {coverage['packet_items']}; labeled by both AI labelers: {coverage['labeled_by_both']}"
    lines = _markdown_intro(report) + _markdown_strata(report) + _markdown_agreement(report)
    lines += ["", "## Coverage", "", labeled, f"- Final provenance: {provenance}", ""]
    return "\n".join(lines)


def _load_label_file(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
    records = {str(r["item_id"]): r for r in read_jsonl(path)}
    first = next(iter(records.values()), {})
    meta = {
        "labeler": str(first.get("labeler") or path.stem),
        "vendor": str(first.get("vendor") or ""),
        "model": str(first.get("model") or ""),
        "packet_sha256": str(first.get("packet_sha256") or ""),
        "sha256": sha256_path(path),
    }
    return records, meta


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Per-tool precision with Wilson intervals from the sealed key and the final labels.")
    parser.add_argument("--key", required=True, help="key.json from make_packet.py")
    parser.add_argument("--final", required=True, help="final_labels.jsonl from merge_labels.py")
    parser.add_argument("--labels-a", required=True, help="First AI labeler's labels-<name>.jsonl (for kappa)")
    parser.add_argument("--labels-b", default=None, help="Second AI labeler's labels-<name>.jsonl (for kappa); omit for one labeler")
    parser.add_argument("--plan", type=Path, help="Round plan that specifies which security findings count")
    parser.add_argument("--out-json", required=True, help="Output precision JSON")
    parser.add_argument("--out-md", required=True, help="Output precision Markdown")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    key_path, final_path = Path(args.key), Path(args.final)
    key = json.loads(key_path.read_text(encoding="utf-8"))
    final = {str(r["item_id"]): r for r in read_jsonl(final_path)}
    labels_a, meta_a = _load_label_file(Path(args.labels_a))
    labels_b, meta_b = (None, None) if args.labels_b is None else _load_label_file(Path(args.labels_b))
    plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan is not None else None

    packet_sha = str(key.get("packet_sha256") or "")
    mismatched = {r.get("packet_sha256") for r in final.values()} - {packet_sha}
    for meta in (meta_a, meta_b):
        if meta and meta["packet_sha256"] and meta["packet_sha256"] != packet_sha:
            mismatched.add(meta["packet_sha256"])
    if mismatched:
        print(f"Error: labels were made for packet(s) {sorted(map(str, mismatched))}, key is for {packet_sha}", file=sys.stderr)
        return 2
    unknown = sorted(set(final) - set(key.get("items") or {}))
    if unknown:
        print(f"Error: final labels contain items not in the key: {unknown[:5]}", file=sys.stderr)
        return 2

    report = {
        "schema_version": 1,
        "packet_sha256": packet_sha,
        "key_sha256": sha256_path(key_path),
        "final_labels_sha256": sha256_path(final_path),
        "labelers": [meta_a] if meta_b is None else [meta_a, meta_b],
        **score(key, final, labels_a, labels_b, plan=plan),
    }
    write_json_atomic(Path(args.out_json), report)
    write_text_atomic(Path(args.out_md), render_markdown(report))
    print(f"Wrote {args.out_json} and {args.out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
