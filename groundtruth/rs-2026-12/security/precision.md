# Precision on the blind labeled sample

- Packet sha256: `7c52f7f917910df9c7b3f890b0b20ece3a1ac8d34e34df034f4bd5d6e3339fd3`
- Key sha256: `b5e14e1332c367f10aa64e1860391a702e1242bf73c1cf74558bec11cfe89664`
- Final labels sha256: `a9320d5d3d5680255b0b0de48f0263bc0e3d33640260e8fb5604217331b5e296`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| rust | semgrep | 26 | 26 | 33.3% [9.7%, 70.0%] (2/6) | 0/20 | 38.5% [22.4%, 57.5%] (10/26) | 0/0 | 8/12/0 |
| rust | semgrep_audit | 0 | 0 | n/a (0/0) | 0/0 | n/a (0/0) | 0/0 | 0/0/0 |
| rust | skylos | 59 | 59 | 10.5% [2.9%, 31.4%] (2/19) | 0/40 | 16.9% [9.5%, 28.5%] (10/59) | 0/0 | 8/32/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 63 | 39.7% | 0.095 |
| security | rust | 63 | 39.7% | 0.095 |

## Coverage

- Packet items: 63; labeled by both AI labelers: 63
- Final provenance: adjudicated 40, unanimous_ai 23
