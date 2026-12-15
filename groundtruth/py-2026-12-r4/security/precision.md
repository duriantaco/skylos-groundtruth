# Precision on the blind labeled sample

- Packet sha256: `668f2b2c81aa9b90526a683d28f4aaa0a340b4eaea5b1c8d7fe946603dcc211a`
- Key sha256: `8463d2d81c693bc7d8bef7ff6fba0ab486b6d828dd0e681128dafac1de8f76a2`
- Final labels sha256: `4aa33e22b64eaac9e4aa877d3fe2855c46ca37c8c4a3f07f2d7309bbec62b7d7`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| python | bandit | 135 | 135 | 2.3% [0.8%, 6.5%] (3/132) | 0/3 | 2.3% [0.8%, 6.5%] (3/132) | 0/3 | 0/0/0 |
| python | codeql | 25 | 25 | 26.7% [10.9%, 52.0%] (4/15) | 0/10 | 26.7% [10.9%, 52.0%] (4/15) | 0/10 | 0/0/0 |
| python | dlint | 17 | 17 | 0.0% [0.0%, 18.4%] (0/17) | 0/0 | 0.0% [0.0%, 18.4%] (0/17) | 0/0 | 0/0/0 |
| python | ruff | 128 | 128 | 2.4% [0.8%, 6.8%] (3/126) | 0/2 | 2.4% [0.8%, 6.8%] (3/126) | 0/2 | 0/0/0 |
| python | semgrep | 38 | 38 | 29.6% [15.9%, 48.5%] (8/27) | 0/11 | 29.6% [15.9%, 48.5%] (8/27) | 0/11 | 0/0/0 |
| python | semgrep_audit | 17 | 17 | 0.0% [0.0%, 18.4%] (0/17) | 0/0 | 0.0% [0.0%, 18.4%] (0/17) | 0/0 | 0/0/0 |
| python | skylos | 174 | 174 | 6.6% [3.5%, 12.1%] (9/136) | 0/38 | 6.6% [3.5%, 12.1%] (9/136) | 0/38 | 0/0/0 |
| python | skylos_frozen | 174 | 174 | 6.6% [3.5%, 12.1%] (9/136) | 0/38 | 6.6% [3.5%, 12.1%] (9/136) | 0/38 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 361 | 88.6% | 0.534 |
| security | python | 361 | 88.6% | 0.534 |

## Coverage

- Packet items: 361; labeled by both AI labelers: 361
- Final provenance: pending_adjudication 50, unanimous_ai 311
