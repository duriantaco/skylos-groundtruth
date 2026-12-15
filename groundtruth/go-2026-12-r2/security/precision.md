# Precision on the blind labeled sample

- Packet sha256: `a7158bd4d2081a4f8fe4fb90916c717ef250dbaffaaa7b704fff0818fa7492d8`
- Key sha256: `674fcd497e0443a6889631a5602bd45eebed7f369e45bdd52eb3bf2dd37feb22`
- Final labels sha256: `2f6282066db4536e86a9c052ec6a58a2c464828e7556701fddbc8162cc56765c`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| go | gosec | 97 | 97 | 7.3% [2.9%, 17.3%] (4/55) | 0/42 | 7.3% [2.9%, 17.3%] (4/55) | 0/42 | 0/0/0 |
| go | semgrep | 59 | 59 | 24.1% [12.2%, 42.1%] (7/29) | 0/30 | 24.1% [12.2%, 42.1%] (7/29) | 0/30 | 0/0/0 |
| go | semgrep_audit | 24 | 24 | 0.0% [0.0%, 13.8%] (0/24) | 0/0 | 0.0% [0.0%, 13.8%] (0/24) | 0/0 | 0/0/0 |
| go | skylos | 70 | 70 | 21.6% [11.4%, 37.2%] (8/37) | 0/33 | 21.6% [11.4%, 37.2%] (8/37) | 0/33 | 0/0/0 |
| go | skylos_frozen | 70 | 70 | 21.6% [11.4%, 37.2%] (8/37) | 0/33 | 21.6% [11.4%, 37.2%] (8/37) | 0/33 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 188 | 59.6% | 0.180 |
| security | go | 188 | 59.6% | 0.180 |

## Coverage

- Packet items: 188; labeled by both AI labelers: 188
- Final provenance: pending_adjudication 76, unanimous_ai 112
