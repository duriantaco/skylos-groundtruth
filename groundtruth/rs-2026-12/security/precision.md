# Precision on the blind labeled sample

- Packet sha256: `7c52f7f917910df9c7b3f890b0b20ece3a1ac8d34e34df034f4bd5d6e3339fd3`
- Key sha256: `b5e14e1332c367f10aa64e1860391a702e1242bf73c1cf74558bec11cfe89664`
- Final labels sha256: `2f17c14a3f771071fa5ddffec8b9797bee5912df9469e6979653736fa6ca4a05`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the human adjudication of every disagreement. The Adjudicated column shows how many of the tool's items a human decided and which way.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| rust | semgrep | 26 | 26 | 33.3% [9.7%, 70.0%] (2/6) | 0/20 | 33.3% [9.7%, 70.0%] (2/6) | 0/20 | 0/0/0 |
| rust | semgrep_audit | 0 | 0 | n/a (0/0) | 0/0 | n/a (0/0) | 0/0 | 0/0/0 |
| rust | skylos | 59 | 59 | 10.5% [2.9%, 31.4%] (2/19) | 0/40 | 10.5% [2.9%, 31.4%] (2/19) | 0/40 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 63 | 39.7% | 0.095 |
| security | rust | 63 | 39.7% | 0.095 |

## Coverage

- Packet items: 63; labeled by both AI labelers: 63
- Final provenance: pending_adjudication 40, unanimous_ai 23
