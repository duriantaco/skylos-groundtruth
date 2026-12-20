# Precision on the blind labeled sample

- Packet sha256: `3232a1efc82acef1f65f174cf53e115db88ede8bbc1fc694e64d0daf1a388f00`
- Key sha256: `a85d3c8c0edb337fc968fa742ebb9203e9ea265a44d7cd238bd80e37f6beff69`
- Final labels sha256: `ecf7c7824ffcdc985afc5cc2d6c7400375427e3d1250094fc452c380ce5c9372`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

Only findings each scanner lists are scored in the security sample. GitHub Action tag findings are excluded.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| typescript | codeql | 11 | 11 | 12.5% [2.2%, 47.1%] (1/8) | 0/3 | 12.5% [2.2%, 47.1%] (1/8) | 0/3 | 0/0/0 |
| typescript | semgrep | 19 | 10 | 0.0% [0.0%, 32.4%] (0/8) | 0/2 | 0.0% [0.0%, 32.4%] (0/8) | 0/2 | 0/0/0 |
| typescript | semgrep_audit | 3 | 3 | 0.0% [0.0%, 56.1%] (0/3) | 0/0 | 0.0% [0.0%, 56.1%] (0/3) | 0/0 | 0/0/0 |
| typescript | skylos | 38 | 27 | 6.7% [1.2%, 29.8%] (1/15) | 0/12 | 6.7% [1.2%, 29.8%] (1/15) | 0/12 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 57 | 59.6% | 0.278 |
| security | typescript | 57 | 59.6% | 0.278 |

## Coverage

- Packet items: 57; labeled by both AI labelers: 57
- Final provenance: pending_adjudication 23, unanimous_ai 34
