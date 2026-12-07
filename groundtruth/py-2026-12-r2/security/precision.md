# Precision on the blind labeled sample

- Packet sha256: `1d4204692dc837ca9a2a64813144abc4baf67d1a368aa2003c8f5df7178a3bc8`
- Key sha256: `4aca744b8b49db8937eee2f8611eeabe0e1ed26ba295bcb0a8eb84719d4f96be`
- Final labels sha256: `982f4a4952cf44868bc32ef1abf8429c56096c30e6283abc30647475c1fafbb4`
- AI labeler: openai (api.openai.com, gpt-6.2-astra)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

One AI labeler labeled every item. A human never changes a label the AI gave; the human only decides items the AI marked `unsure` or answered invalidly, and blindly re-labels a seeded audit sample whose agreement with the AI is reported below.

- **AI only**: the AI labeler's own labels. No human input.
- **With adjudication**: the same plus the human decision on every item the AI could not settle. The Adjudicated column shows how many of the tool's items a human decided and which way.

## Security

| Language | Tool | Distinct claims | Sampled | AI-only precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) | Audit agrees |
|---|---|---:|---:|---|---|---|---|---|---|
| python | bandit | 259 | 259 | 1.9% [0.8%, 4.5%] (5/258) | 0/1 | 2.3% [1.1%, 5.0%] (6/259) | 0/0 | 1/0/0 | 4/4 |
| python | codeql | 33 | 33 | 33.3% [17.2%, 54.6%] (7/21) | 0/12 | 24.2% [12.8%, 41.0%] (8/33) | 0/0 | 1/11/0 | 0/0 |
| python | dlint | 72 | 72 | 0.0% [0.0%, 5.1%] (0/71) | 0/1 | 1.4% [0.2%, 7.5%] (1/72) | 0/0 | 1/0/0 | 1/1 |
| python | ruff | 235 | 235 | 0.9% [0.2%, 3.1%] (2/233) | 0/2 | 1.3% [0.4%, 3.7%] (3/235) | 0/0 | 1/1/0 | 4/4 |
| python | semgrep | 19 | 19 | 38.9% [20.3%, 61.4%] (7/18) | 0/1 | 36.8% [19.1%, 59.0%] (7/19) | 0/0 | 0/1/0 | 1/1 |
| python | semgrep_audit | 9 | 9 | 12.5% [2.2%, 47.1%] (1/8) | 0/1 | 11.1% [2.0%, 43.5%] (1/9) | 0/0 | 0/1/0 | 1/1 |
| python | skylos | 43 | 43 | 44.0% [26.7%, 62.9%] (11/25) | 0/18 | 37.2% [24.4%, 52.1%] (16/43) | 0/0 | 5/13/0 | 0/0 |

## Agreement between the blind human audit and the AI labeler

| Category | Language | Items | Raw agreement | Cohen's kappa | Auditor unsure (not counted) |
|---|---|---:|---:|---:|---:|
| security | all | 5 | 100.0% | n/a | 0 |
| security | python | 5 | 100.0% | n/a | 0 |

## Coverage

- Packet items: 342; labeled by the AI: 342; audited: 5
- Final provenance: adjudicated 27, single_ai 315
