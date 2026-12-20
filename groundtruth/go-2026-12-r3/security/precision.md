# Precision on the blind labeled sample

- Packet sha256: `4befc68a19026a285983ecc48c1b0248e8ab5ced64b29ef27b175db6ce46f941`
- Key sha256: `f20e2bb33c20332fe32bf3a9a2294fdfdeca0b8f3e4fd52002c974693c2fed65`
- Final labels sha256: `a7810ce8c8605a68c555697094eedbddc98db0c4c55601f95a0691536cf94484`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

Only findings each scanner lists are scored in the security sample. GitHub Action tag findings are excluded.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| go | gosec | 355 | 355 | 2.8% [1.4%, 5.3%] (8/290) | 0/65 | 2.8% [1.4%, 5.3%] (8/290) | 0/65 | 0/0/0 |
| go | semgrep | 123 | 58 | 8.1% [2.8%, 21.3%] (3/37) | 0/21 | 8.1% [2.8%, 21.3%] (3/37) | 0/21 | 0/0/0 |
| go | semgrep_audit | 68 | 68 | 3.1% [0.9%, 10.7%] (2/64) | 0/4 | 3.1% [0.9%, 10.7%] (2/64) | 0/4 | 0/0/0 |
| go | skylos | 147 | 79 | 12.1% [6.0%, 22.9%] (7/58) | 0/21 | 12.1% [6.0%, 22.9%] (7/58) | 0/21 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 536 | 72.8% | 0.221 |
| security | go | 536 | 72.8% | 0.221 |

## Coverage

- Packet items: 536; labeled by both AI labelers: 536
- Final provenance: pending_adjudication 153, unanimous_ai 383
