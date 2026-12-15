# Precision on the blind labeled sample

- Packet sha256: `04831a5543e74fd9955396c7d10b3708e20da66fa9dc67fd75821b83c4bf2a2b`
- Key sha256: `30e40e048492efb77e115109b6239c5278f16b7d7746acc902e0ed4f6c2a8bea`
- Final labels sha256: `084b2299e84dd08b08bda19a6cfc6a6d17053fd87c80d89007e38ae4c93df681`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| typescript | codeql | 3 | 3 | 0.0% [0.0%, 65.8%] (0/2) | 0/1 | 0.0% [0.0%, 65.8%] (0/2) | 0/1 | 0/0/0 |
| typescript | semgrep | 9 | 9 | 20.0% [3.6%, 62.4%] (1/5) | 0/4 | 20.0% [3.6%, 62.4%] (1/5) | 0/4 | 0/0/0 |
| typescript | semgrep_audit | 0 | 0 | n/a (0/0) | 0/0 | n/a (0/0) | 0/0 | 0/0/0 |
| typescript | skylos | 38 | 38 | 4.8% [0.8%, 22.7%] (1/21) | 0/17 | 4.8% [0.8%, 22.7%] (1/21) | 0/17 | 0/0/0 |
| typescript | skylos_frozen | 38 | 38 | 4.8% [0.8%, 22.7%] (1/21) | 0/17 | 4.8% [0.8%, 22.7%] (1/21) | 0/17 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 45 | 60.0% | 0.072 |
| security | typescript | 45 | 60.0% | 0.072 |

## Coverage

- Packet items: 45; labeled by both AI labelers: 45
- Final provenance: pending_adjudication 18, unanimous_ai 27
