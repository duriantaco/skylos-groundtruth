#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from labeling.schema import (
    LABELS_BY_CATEGORY,
    UNSURE,
    read_jsonl,
    read_packet,
    sha256_path,
    write_json_atomic,
    write_jsonl_atomic,
)

UNANIMOUS = "unanimous_ai"
SINGLE_AI = "single_ai"
ADJUDICATED = "adjudicated"
PENDING = "pending_adjudication"
MISSING = "missing_ai_label"
_OPINION_FIELDS = ("label", "confidence", "reason", "evidence_lines", "valid")
DEFAULT_AUDIT_PER_GROUP = 5
_ITEM_CONTEXT_FIELDS = ("category", "language", "repo", "commit_sha", "file", "line", "kind", "symbol", "family", "claim", "permalink")


class MergeError(ValueError):
    pass


def load_labels(path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    records = read_jsonl(path)
    by_id: dict[str, dict[str, Any]] = {}
    meta: dict[str, set[str]] = {"labeler": set(), "vendor": set(), "model": set(), "packet_sha256": set()}
    for record in records:
        item_id = str(record.get("item_id") or "")
        if item_id in by_id:
            raise MergeError(f"{path}: duplicate label for item {item_id}")
        by_id[item_id] = record
        for field in meta:
            meta[field].add(str(record.get(field) or ""))
    for field, values in meta.items():
        if len(values) > 1:
            raise MergeError(f"{path}: records disagree on {field}: {sorted(values)}")
    summary = {field: (next(iter(values)) if values else "") for field, values in meta.items()}
    summary["sha256"] = sha256_path(path)
    summary["records"] = len(by_id)
    return by_id, summary


def load_adjudications(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for number, record in enumerate(read_jsonl(path), 1):
        extra = set(record) - {"item_id", "label", "note", "adjudicator"}
        if extra:
            raise MergeError(f"{path}:{number}: unexpected fields {sorted(extra)}")
        item_id = str(record.get("item_id") or "")
        note = record.get("note")
        if not item_id or not isinstance(record.get("label"), str):
            raise MergeError(f"{path}:{number}: item_id and label are required")
        if not isinstance(note, str) or not note.strip():
            raise MergeError(f"{path}:{number}: a non-empty note is required for every adjudication")
        if item_id in out:
            raise MergeError(f"{path}:{number}: item {item_id} adjudicated twice")
        out[item_id] = record
    return out


def load_audits(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    for number, record in enumerate(read_jsonl(path), 1):
        extra = set(record) - {"item_id", "label", "note", "auditor"}
        if extra:
            raise MergeError(f"{path}:{number}: unexpected fields {sorted(extra)}")
        item_id = str(record.get("item_id") or "")
        if not item_id or not isinstance(record.get("label"), str):
            raise MergeError(f"{path}:{number}: item_id and label are required")
        if item_id in out:
            raise MergeError(f"{path}:{number}: item {item_id} audited twice")
        out[item_id] = record
    return out


def audit_sample(
    items: list[dict[str, Any]],
    labels: dict[str, dict[str, Any]],
    packet_sha256: str,
    per_group: int,
    by_label: bool = False,
) -> list[str]:
    """Item ids for the blind human audit of a single AI labeler.

    Per (category, language), the ``per_group`` items whose seeded hash sorts
    first among the items the AI labeled with a label that counts. The seed is
    the packet hash, which is published before labeling starts. With ``by_label`` the groups are also split by
    the AI's label, so a rare label such as ``dead`` is audited as often as a common one.
    """
    groups: dict[tuple[str, ...], list[str]] = {}
    for item in items:
        record = labels.get(item["item_id"])
        if record is None or not record.get("valid") or record.get("label") == UNSURE:
            continue
        key = (item["category"], item["language"]) + ((str(record.get("label")),) if by_label else ())
        groups.setdefault(key, []).append(item["item_id"])
    chosen: list[str] = []
    for _, ids in sorted(groups.items()):
        ids.sort(key=lambda item_id: hashlib.sha256(f"{packet_sha256}:audit:{item_id}".encode()).hexdigest())
        chosen.extend(ids[:per_group])
    return sorted(chosen)


def _opinion(record: dict[str, Any]) -> dict[str, Any]:
    return {field: record.get(field) for field in _OPINION_FIELDS}


def _disagreement_type(*opinions: dict[str, Any]) -> str:
    if not all(opinion.get("valid") for opinion in opinions):
        return "invalid_ai_output"
    labels = [opinion["label"] for opinion in opinions]
    if len(labels) == 1:
        return "ai_unsure"
    if all(label == UNSURE for label in labels):
        return "both_unsure" if len(labels) == 2 else "all_unsure"
    if len(set(labels) - {UNSURE}) == 1:
        return "one_unsure" if labels.count(UNSURE) == 1 else "some_unsure"
    return "conflict"


def _shuffled_opinions(item_id: str, named: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    ordered = sorted(named, key=lambda pair: hashlib.sha256(f"{item_id}:{pair[0]}".encode()).hexdigest())
    return [_opinion(record) for _, record in ordered]


def _agreed_label(*opinions: dict[str, Any]) -> str | None:
    """The label every labeler gave, or None when one differs, is unsure or gave no valid answer."""
    labels = {opinion["label"] if opinion.get("valid") else UNSURE for opinion in opinions}
    return labels.pop() if len(labels) == 1 and UNSURE not in labels else None


def _check_label(category: str, label: str, what: str) -> None:
    if label not in LABELS_BY_CATEGORY[category]:
        raise MergeError(f"{what} uses label {label!r}, not one of {LABELS_BY_CATEGORY[category]}")


def merge(
    items: list[dict[str, Any]],
    labels_a: dict[str, dict[str, Any]],
    labels_b: dict[str, dict[str, Any]] | None,
    name_a: str,
    name_b: str | None,
    adjudications: dict[str, dict[str, Any]],
    packet_sha256: str,
    audits: dict[str, dict[str, Any]] | None = None,
    audit_ids: list[str] | None = None,
    third: tuple[str, dict[str, dict[str, Any]]] | None = None,
    two_alive: bool = False,
    stopped: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Final labels and the adjudication queue.

    With two labelers or three (``third``), items all of them give the same counted label are final and
    every other item is queued. With one (``labels_b`` is None), its counted
    labels are final, its ``unsure`` and invalid answers are queued, and the
    blind audit labels for ``audit_ids`` are recorded next to the AI label
    without replacing it.

    With ``two_alive`` and three labelers, an item that two of them call ``alive`` is final without the third opinion.

    A labeler in ``stopped`` labels no more: its labels so far count, but no item waits for it. Such an item is
    complete once every other labeler has labeled it and it has at least two labels.
    """
    single = labels_b is None
    named_sets = [(name_a, labels_a)] + ([] if single else [(name_b, labels_b)]) + ([third] if third else [])
    audits = audits or {}
    audit_set = set(audit_ids or ())
    by_id = {item["item_id"]: item for item in items}
    stray = sorted(set().union(*(labels for _, labels in named_sets)) - set(by_id))
    if stray:
        raise MergeError(f"labels reference items that are not in the packet: {stray[:5]}")
    unasked = sorted(set(audits) - audit_set)
    if unasked:
        raise MergeError(f"audits are only accepted for items in the audit sample; these are not: {unasked[:5]}")

    final: list[dict[str, Any]] = []
    queue: list[dict[str, Any]] = []
    queued: set[str] = set()
    counts = {SINGLE_AI if single else UNANIMOUS: 0, ADJUDICATED: 0, PENDING: 0, MISSING: 0}
    for item_id in sorted(by_id):
        item = by_id[item_id]
        category = item["category"]
        named = [(name, labels.get(item_id)) for name, labels in named_sets]
        present = [(name, opinion) for name, opinion in named if opinion is not None]
        given = [opinion for _, opinion in present]
        enough = two_alive and len(named) == 3 and len(given) == 2 and _agreed_label(*given) == "alive"
        lacking = [name for name, opinion in named if opinion is None and name not in stopped]
        missing = (bool(lacking) or len(given) < 2 if stopped else len(given) < len(named)) and not enough
        ai_labels = {name: opinion.get("label") if opinion else None for name, opinion in named}
        record: dict[str, Any] = {
            "item_id": item_id,
            "category": category,
            "packet_sha256": packet_sha256,
            "ai_labels": ai_labels,
            "adjudication": None,
        }
        agreed = None if missing else _agreed_label(*given)
        if missing:
            record.update(label=None, provenance=MISSING)
        elif agreed is not None:
            record.update(label=agreed, provenance=SINGLE_AI if single else UNANIMOUS)
        else:
            queued.add(item_id)
            queue.append(
                {
                    "item_id": item_id,
                    **{field: item[field] for field in _ITEM_CONTEXT_FIELDS if field in item},
                    "disagreement": _disagreement_type(*given),
                    "allowed_labels": list(LABELS_BY_CATEGORY[category]),
                    "opinions": _shuffled_opinions(item_id, present),
                }
            )
            decision = adjudications.get(item_id)
            if decision is None:
                record.update(label=None, provenance=PENDING)
            else:
                _check_label(category, decision["label"], f"adjudication for {item_id}")
                record.update(
                    label=decision["label"],
                    provenance=ADJUDICATED,
                    adjudication={
                        "label": decision["label"],
                        "note": decision["note"].strip(),
                        "adjudicator": decision.get("adjudicator"),
                    },
                )
        if item_id in audit_set:
            check = audits.get(item_id)
            if check is not None:
                _check_label(category, check["label"], f"audit for {item_id}")
            record["audit"] = None if check is None else {
                "label": check["label"],
                "note": str(check.get("note") or "").strip(),
                "auditor": check.get("auditor"),
            }
        counts[record["provenance"]] += 1
        final.append(record)

    not_queued = sorted(set(adjudications) - queued)
    if not_queued:
        raise MergeError(
            f"adjudications are only accepted for items in the disagreement queue; these are not queued: {not_queued[:5]}"
        )
    return final, queue, counts


def audit_queue(items: list[dict[str, Any]], audit_ids: list[str]) -> list[dict[str, Any]]:
    """The audit items as the auditor sees them: the claim, never an AI label."""
    by_id = {item["item_id"]: item for item in items}
    return [
        {
            "item_id": item_id,
            **{field: by_id[item_id][field] for field in _ITEM_CONTEXT_FIELDS if field in by_id[item_id]},
            "allowed_labels": list(LABELS_BY_CATEGORY[by_id[item_id]["category"]]),
        }
        for item_id in audit_ids
    ]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Merge blind AI label files. With two labelers, agreements become final and everything else goes to the "
            "adjudication queue. With one, its counted labels become final, its unsure or invalid answers go to the "
            "queue, and a seeded sample of its labels goes to a blind human audit."
        )
    )
    parser.add_argument("labels_a", help="labels-<name>.jsonl from the first labeler")
    parser.add_argument("labels_b", nargs="?", default=None, help="labels-<name>.jsonl from the second labeler (omit for one labeler)")
    parser.add_argument("labels_c", nargs="?", default=None, help="labels-<name>.jsonl from a third labeler (optional)")
    parser.add_argument("--packet", required=True, help="packet.jsonl the labelers used")
    parser.add_argument("--adjudications", default=None, help="adjudications.jsonl with item_id, label, note")
    parser.add_argument("--audits", default=None, help="One labeler only: audits.jsonl with item_id, label and an optional note")
    parser.add_argument(
        "--audit-per-group",
        type=int,
        default=DEFAULT_AUDIT_PER_GROUP,
        help=f"One labeler only: audited items per (category, language) (default: {DEFAULT_AUDIT_PER_GROUP})",
    )
    parser.add_argument(
        "--audit-by-label",
        action="store_true",
        help="One labeler only: draw --audit-per-group items for each AI label within each (category, language)",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Directory for final_labels.jsonl, adjudication_queue.jsonl, audit_queue.jsonl (one labeler) and merge_summary.json",
    )
    parser.add_argument(
        "--run-manifest",
        default=None,
        help="Merge only the items of the repositories in this run-manifest.json, for a round that was cut after labeling began",
    )
    parser.add_argument(
        "--two-alive",
        action="store_true",
        help="Three labelers only: two valid alive labels are final; any other item still needs all three",
    )
    parser.add_argument(
        "--stopped",
        action="append",
        default=[],
        metavar="LABELER",
        help="A labeler that labels no more: its labels so far count, and an item is complete once every other labeler has labeled it",
    )
    parser.add_argument(
        "--allow-same-vendor",
        action="store_true",
        help="Permit two labelers from the same vendor (breaks the cross-vendor design; recorded in the summary)",
    )
    return parser


def _load_inputs(args: argparse.Namespace, packet_sha: str) -> tuple[Any, ...]:
    labels_a, meta_a = load_labels(Path(args.labels_a))
    labels_b, meta_b = (None, None) if args.labels_b is None else load_labels(Path(args.labels_b))
    labels_c, meta_c = (None, None) if args.labels_c is None else load_labels(Path(args.labels_c))
    metas = [meta for meta in (meta_a, meta_b, meta_c) if meta is not None]
    if meta_b is not None:
        if len({meta["labeler"] for meta in metas}) < len(metas):
            raise MergeError("two label files come from the same labeler name")
        if len({meta["vendor"] for meta in metas}) < len(metas) and not args.allow_same_vendor:
            raise MergeError(f"two labelers use the same vendor ({[meta['vendor'] for meta in metas]}); the design needs different vendors")
    elif args.audits and not Path(args.audits).exists():
        raise MergeError(f"audit file {args.audits} does not exist")
    for meta in metas:
        if meta["records"] and meta["packet_sha256"] != packet_sha:
            raise MergeError(f"labeler {meta['labeler']} labeled packet {meta['packet_sha256']}, not {packet_sha}")
    if args.audit_per_group < 0:
        raise MergeError("--audit-per-group must be zero or more")
    if meta_b is not None and args.audits:
        raise MergeError("--audits applies only to a single labeler")
    return labels_a, meta_a, labels_b, meta_b, labels_c, meta_c


def _stopped(args: argparse.Namespace, *metas: dict[str, Any] | None) -> frozenset[str]:
    names = {meta["labeler"] for meta in metas if meta is not None}
    if args.stopped and (len(names) < 2 or set(args.stopped) - names or len(names - set(args.stopped)) < 2):
        raise MergeError(f"--stopped must name labelers of these files and leave at least two others, not {args.stopped}")
    return frozenset(args.stopped)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    packet_path = Path(args.packet)
    adjudication_path = Path(args.adjudications) if args.adjudications else None
    audit_path = Path(args.audits) if args.audits else None
    try:
        items = read_packet(packet_path)
        packet_sha = sha256_path(packet_path)
        labels_a, meta_a, labels_b, meta_b, labels_c, meta_c = _load_inputs(args, packet_sha)
        if args.run_manifest:
            kept = {case["repo"] for case in json.loads(Path(args.run_manifest).read_text(encoding="utf-8"))["repo_cases"]}
            items = [item for item in items if item["repo"] in kept]
            in_round = {item["item_id"] for item in items}
            labels_a, labels_b, labels_c = (
                None if labels is None else {item_id: row for item_id, row in labels.items() if item_id in in_round}
                for labels in (labels_a, labels_b, labels_c)
            )
        single = labels_b is None
        audit_ids = audit_sample(items, labels_a, packet_sha, args.audit_per_group, args.audit_by_label) if single else []
        final, queue, counts = merge(
            items,
            labels_a,
            labels_b,
            meta_a["labeler"],
            None if single else meta_b["labeler"],
            load_adjudications(adjudication_path),
            packet_sha,
            audits=load_audits(audit_path),
            audit_ids=audit_ids,
            third=None if labels_c is None else (meta_c["labeler"], labels_c),
            two_alive=args.two_alive,
            stopped=_stopped(args, meta_a, meta_b, meta_c),
        )
    except (MergeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    write_jsonl_atomic(out_dir / "final_labels.jsonl", final)
    write_jsonl_atomic(out_dir / "adjudication_queue.jsonl", queue)
    summary: dict[str, Any] = {
        "schema_version": 1,
        "labeler_mode": "single" if single else "two" if meta_c is None else "three",
        "packet_sha256": packet_sha,
        "labelers": [meta for meta in (meta_a, meta_b, meta_c) if meta is not None],
        "same_vendor_allowed": bool(args.allow_same_vendor),
        **({"stopped": sorted(args.stopped)} if args.stopped else {}),
        **({"final_on_two_alive": sum(list(r["ai_labels"].values()).count(None) == 1 and r["provenance"] == UNANIMOUS for r in final)}
           if args.two_alive else {}),
        "adjudications_sha256": sha256_path(adjudication_path) if adjudication_path and adjudication_path.exists() else None,
        "items": len(items),
        "provenance_counts": counts,
        "queue_size": len(queue),
        "final_labels_sha256": sha256_path(out_dir / "final_labels.jsonl"),
        "adjudication_queue_sha256": sha256_path(out_dir / "adjudication_queue.jsonl"),
    }
    audited = 0
    if single:
        write_jsonl_atomic(out_dir / "audit_queue.jsonl", audit_queue(items, audit_ids))
        audited = sum(1 for record in final if record.get("audit"))
        summary.update(
            audit_per_group=args.audit_per_group,
            audit_by_label=args.audit_by_label,
            audit_size=len(audit_ids),
            audited=audited,
            audits_sha256=sha256_path(audit_path) if audit_path and audit_path.exists() else None,
            audit_queue_sha256=sha256_path(out_dir / "audit_queue.jsonl"),
        )
    write_json_atomic(out_dir / "merge_summary.json", summary)
    agreed = counts[SINGLE_AI] if single else counts[UNANIMOUS]
    audit_note = f"; audit {audited}/{len(audit_ids)} done" if single else ""
    print(
        f"{agreed} {'AI-labeled' if single else 'unanimous'}, {counts[ADJUDICATED]} adjudicated, {counts[PENDING]} pending, "
        f"{counts[MISSING]} missing an AI label; queue has {len(queue)} items{audit_note} -> {out_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
