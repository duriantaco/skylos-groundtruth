# Precision on the blind labeled sample

- Packet sha256: `f18e0039e79011a8230003368089a990d9daa49aba7a5c4f0c8ee17c3a5bb092`
- Key sha256: `fd46826e87ee5932ace0d183db0d0f8449f1f7c5aff8348f2198712c3799a2ba`
- Final labels sha256: `55945bdc857c5ab972340355c5375da9e45b919a3c3c5a88efa06aac8b4abfa2`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

Only findings each scanner lists are scored in the security sample. GitHub Action tag findings are excluded.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| rust | semgrep | 27 | 1 | n/a (0/0) | 0/1 | n/a (0/0) | 0/1 | 0/0/0 |
| rust | semgrep_audit | 1 | 1 | n/a (0/0) | 0/1 | n/a (0/0) | 0/1 | 0/0/0 |
| rust | skylos | 64 | 21 | 0.0% [0.0%, 25.9%] (0/11) | 0/10 | 0.0% [0.0%, 25.9%] (0/11) | 0/10 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 65 | 56.9% | 0.355 |
| security | rust | 65 | 56.9% | 0.355 |

## Coverage

- Packet items: 65; labeled by both AI labelers: 65
- Final provenance: pending_adjudication 31, unanimous_ai 34
