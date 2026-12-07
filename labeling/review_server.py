#!/usr/bin/env python3
"""A local page for the maintainer's decisions and blind audit.

Decisions are the items the AI could not settle (``adjudication_queue.jsonl``):
the page shows the AI's opinion and needs a label and a note. Audit items
(``audit_queue.jsonl``) show only the claim and the evidence; the AI's label
is shown after the audit label is saved, and a saved audit label cannot be
changed. Answers are written to ``--adjudications`` and ``--audits`` after
every save. The server listens on 127.0.0.1 only.
"""
from __future__ import annotations

import argparse
import html
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

_BENCH_ROOT = Path(__file__).resolve().parent.parent
if str(_BENCH_ROOT) not in sys.path:
    sys.path.insert(0, str(_BENCH_ROOT))

from labeling.schema import ITEM_ID_RE, read_jsonl, write_jsonl_atomic

DECIDE = "decide"
AUDIT = "audit"
_MAX_FORM_BYTES = 64 * 1024
UNSURE_NOTE = "The evidence and the code at the linked commit do not settle it."
_STYLE = """
body{font:15px/1.5 -apple-system,system-ui,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#1d1d1f}
pre{background:#f5f5f7;padding:12px;overflow:auto;font:12px/1.45 ui-monospace,Menlo,monospace;max-height:60vh}
.muted{color:#6e6e73}.card{border:1px solid #d2d2d7;border-radius:8px;padding:12px 16px;margin:12px 0}
label.opt{display:inline-block;margin:4px 12px 4px 0;font-weight:600}textarea{width:100%;height:70px}
button{font-size:15px;padding:6px 18px}table{border-collapse:collapse}td,th{padding:3px 10px;text-align:left}
.done{color:#1a7f37}.todo{color:#b35900}
"""


class ReviewError(ValueError):
    pass


def _load_answers(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    return {str(record["item_id"]): record for record in read_jsonl(path)}


class ReviewState:
    def __init__(
        self,
        *,
        decide_queue: list[dict[str, Any]],
        audit_queue: list[dict[str, Any]],
        ai_labels: dict[str, dict[str, Any]],
        evidence_dir: Path,
        adjudications_path: Path,
        audits_path: Path,
        reviewer: str | None,
    ) -> None:
        self.items: dict[str, tuple[str, dict[str, Any]]] = {}
        for kind, queue in ((DECIDE, decide_queue), (AUDIT, audit_queue)):
            for item in queue:
                item_id = str(item["item_id"])
                if not ITEM_ID_RE.match(item_id):
                    raise ReviewError(f"bad item id {item_id!r}")
                if item_id in self.items:
                    raise ReviewError(f"item {item_id} is in both queues")
                self.items[item_id] = (kind, item)
        self.order = [i for i, (k, _) in self.items.items() if k == DECIDE] + [
            i for i, (k, _) in self.items.items() if k == AUDIT
        ]
        self.ai_labels = ai_labels
        self.evidence_dir = evidence_dir
        self.paths = {DECIDE: adjudications_path, AUDIT: audits_path}
        self.answers = {DECIDE: _load_answers(adjudications_path), AUDIT: _load_answers(audits_path)}
        self.reviewer = reviewer
        self._lock = threading.Lock()

    def answer_of(self, item_id: str) -> dict[str, Any] | None:
        kind, _ = self.items[item_id]
        return self.answers[kind].get(item_id)

    def next_open(self) -> str | None:
        return next((i for i in self.order if self.answer_of(i) is None), None)

    def save(self, item_id: str, label: str, note: str) -> None:
        with self._lock:
            self._save(item_id, label, note)

    def _save(self, item_id: str, label: str, note: str) -> None:
        if item_id not in self.items:
            raise ReviewError("unknown item")
        kind, item = self.items[item_id]
        if label not in item["allowed_labels"]:
            raise ReviewError(f"label must be one of {item['allowed_labels']}")
        note = note.strip()
        if kind == DECIDE and not note:
            raise ReviewError("a decision needs a short note saying why")
        if kind == AUDIT and item_id in self.answers[AUDIT]:
            raise ReviewError("an audit label is final once saved")
        record: dict[str, Any] = {"item_id": item_id, "label": label, "note": note}
        if self.reviewer:
            record["adjudicator" if kind == DECIDE else "auditor"] = self.reviewer
        self.answers[kind][item_id] = record
        ordered = [self.answers[kind][i] for i in self.order if i in self.answers[kind]]
        write_jsonl_atomic(self.paths[kind], ordered)

    def evidence(self, item_id: str) -> str:
        path = self.evidence_dir / f"{item_id}.txt"
        return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else "(no evidence file)"


def _opinion_html(opinion: dict[str, Any], title: str) -> str:
    lines = ", ".join(str(line) for line in opinion.get("evidence_lines") or [])
    return (
        f'<div class="card"><b>{html.escape(title)}: {html.escape(str(opinion.get("label")))}</b> '
        f'<span class="muted">confidence {html.escape(str(opinion.get("confidence")))}</span>'
        f"<p>{html.escape(str(opinion.get('reason') or ''))}</p>"
        f'<p class="muted">Cited lines: {html.escape(lines) or "none"}</p></div>'
    )


def _claim_html(item: dict[str, Any]) -> str:
    permalink = str(item.get("permalink") or "")
    link = (
        f'<a href="{html.escape(permalink)}" target="_blank" rel="noopener noreferrer">open on GitHub</a>'
        if permalink.startswith("https://github.com/")
        else ""
    )
    return (
        f"<h2>{html.escape(str(item.get('claim') or ''))}</h2>"
        f'<p class="muted">{html.escape(str(item.get("category")))} / {html.escape(str(item.get("language")))} · '
        f"{html.escape(str(item.get('repo')))} · {html.escape(str(item.get('file')))}:{html.escape(str(item.get('line')))} "
        f"{link}</p>"
    )


def render_item(state: ReviewState, item_id: str, error: str = "") -> str:
    kind, item = state.items[item_id]
    answer = state.answer_of(item_id)
    position = state.order.index(item_id) + 1
    parts = [
        f'<p><a href="/">all items</a> · item {position} of {len(state.order)} · '
        f"{'decision (the AI could not settle it)' if kind == DECIDE else 'blind audit (the AI answer shows after you save)'}</p>",
        _claim_html(item),
    ]
    if error:
        parts.append(f'<p class="todo"><b>{html.escape(error)}</b></p>')
    if kind == DECIDE:
        parts += [_opinion_html(op, "AI opinion") for op in item.get("opinions") or []]
    elif answer is not None:
        parts.append(f'<div class="card"><b>Your audit label: {html.escape(str(answer["label"]))}</b>'
                     f"<p>{html.escape(str(answer.get('note') or ''))}</p></div>")
        ai = state.ai_labels.get(item_id)
        if ai is not None:
            parts.append(_opinion_html(ai, "AI label"))
    if kind == DECIDE or answer is None:
        current = (answer or {}).get("label")
        options = "".join(
            f'<label class="opt"><input type="radio" name="label" value="{html.escape(label)}"'
            f'{" checked" if label == current else ""} required> {html.escape(label)}</label>'
            for label in item["allowed_labels"]
        )
        note_hint = "Why (required)" if kind == DECIDE else "Note (optional)"
        parts.append(
            f'<form method="post" action="/item/{item_id}"><div>{options}</div>'
            f"<p>{note_hint}:<br><textarea name=\"note\">{html.escape(str((answer or {}).get('note') or ''))}</textarea></p>"
            f"<button>Save and go to the next item</button></form>"
        )
        if "unsure" in item["allowed_labels"]:
            parts.append(
                f'<form method="post" action="/item/{item_id}"><input type="hidden" name="label" value="unsure">'
                f'<input type="hidden" name="note" value="{html.escape(UNSURE_NOTE)}">'
                "<button>Unsure: not enough context</button></form>"
            )
    elif state.next_open():
        parts.append(f'<p><a href="/item/{state.next_open()}">next open item</a></p>')
    parts.append(f"<h3>Evidence</h3><pre>{html.escape(state.evidence(item_id))}</pre>")
    return _page(f"Review {item_id}", "".join(parts))


def render_index(state: ReviewState) -> str:
    done = sum(1 for i in state.order if state.answer_of(i) is not None)
    rows = []
    for item_id in state.order:
        kind, item = state.items[item_id]
        answer = state.answer_of(item_id)
        status = f'<span class="done">{html.escape(answer["label"])}</span>' if answer else '<span class="todo">open</span>'
        rows.append(
            f'<tr><td><a href="/item/{item_id}">{item_id}</a></td><td>{kind}</td>'
            f"<td>{html.escape(str(item.get('category')))}/{html.escape(str(item.get('language')))}</td>"
            f"<td>{html.escape(str(item.get('repo')))}</td><td>{status}</td></tr>"
        )
    nxt = state.next_open()
    start = f'<p><a href="/item/{nxt}"><b>Continue with the next open item</b></a></p>' if nxt else "<p><b>All done.</b></p>"
    body = (
        f"<h1>Blind label review</h1><p>{done} of {len(state.order)} answered. Decisions come first, then the blind "
        "audit. The page never shows which tool flagged an item.</p>"
        f"{start}<table><tr><th>Item</th><th>Type</th><th>Category</th><th>Repo</th><th>Status</th></tr>{''.join(rows)}</table>"
    )
    return _page("Blind label review", body)


def _page(title: str, body: str) -> str:
    return (
        f"<!doctype html><html><head><meta charset=utf-8><title>{html.escape(title)}</title>"
        f"<style>{_STYLE}</style></head><body>{body}</body></html>"
    )


def make_handler(state: ReviewState, port: int) -> type[BaseHTTPRequestHandler]:
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send(self, status: int, body: str, location: str | None = None) -> None:
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'")
            if location:
                self.send_header("Location", location)
            self.end_headers()
            self.wfile.write(data)

        def _item_id(self) -> str | None:
            path = urlsplit(self.path).path
            if not path.startswith("/item/"):
                return None
            item_id = path[len("/item/"):]
            return item_id if item_id in state.items else None

        def _trusted(self) -> bool:
            if self.headers.get("Host") not in allowed_hosts:
                return False
            origin = self.headers.get("Origin")
            return origin is None or urlsplit(origin).netloc in allowed_hosts

        def do_GET(self) -> None:
            if not self._trusted():
                self._send(403, "forbidden")
            elif urlsplit(self.path).path == "/":
                self._send(200, render_index(state))
            elif (item_id := self._item_id()) is not None:
                self._send(200, render_item(state, item_id))
            else:
                self._send(404, "not found")

        def do_POST(self) -> None:
            item_id = self._item_id()
            length = int(self.headers.get("Content-Length") or 0)
            if not self._trusted() or item_id is None or length > _MAX_FORM_BYTES:
                self._send(403, "forbidden")
                return
            form = parse_qs(self.rfile.read(length).decode("utf-8", errors="replace"))
            try:
                state.save(item_id, (form.get("label") or [""])[0], (form.get("note") or [""])[0])
            except ReviewError as exc:
                self._send(400, render_item(state, item_id, str(exc)))
                return
            kind, _ = state.items[item_id]
            target = f"/item/{item_id}" if kind == AUDIT else (f"/item/{state.next_open()}" if state.next_open() else "/")
            self._send(303, "", location=target)

    return Handler


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Serve the decision and blind audit queues on 127.0.0.1.")
    parser.add_argument("--queue", required=True, help="adjudication_queue.jsonl from merge_labels.py")
    parser.add_argument("--audit-queue", default=None, help="audit_queue.jsonl from merge_labels.py (one labeler)")
    parser.add_argument("--labels", default=None, help="The AI labeler's labels-<name>.jsonl, shown after each audit answer")
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--adjudications", required=True, help="Where decisions are written")
    parser.add_argument("--audits", default=None, help="Where audit labels are written")
    parser.add_argument("--reviewer", default=None, help="Name recorded with each answer")
    parser.add_argument("--port", type=int, default=8765)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.audit_queue and not args.audits:
        print("Error: --audit-queue needs --audits", file=sys.stderr)
        return 2
    state = ReviewState(
        decide_queue=read_jsonl(Path(args.queue)),
        audit_queue=read_jsonl(Path(args.audit_queue)) if args.audit_queue else [],
        ai_labels={str(r["item_id"]): r for r in read_jsonl(Path(args.labels))} if args.labels else {},
        evidence_dir=Path(args.evidence_dir),
        adjudications_path=Path(args.adjudications),
        audits_path=Path(args.audits) if args.audits else Path(args.adjudications).with_name("audits.jsonl"),
        reviewer=args.reviewer,
    )
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state, args.port))
    print(f"Review at http://127.0.0.1:{args.port}/ ({len(state.order)} items)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
