# Precision on the blind labeled sample

- Packet sha256: `2dfb09967f26b8625dd1917ca9632e3acf30496021b5402e39f2ef1dfa1b869f`
- Key sha256: `7b919ef5a6508998f200d5a8f576edf6b75cbe061accd3321e2fd6fe212df5c1`
- Final labels sha256: `412b4e96554b0afecdb365628942154c7ba94ba3a17eec24f7e97d565369d784`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the human adjudication of every disagreement. The Adjudicated column shows how many of the tool's items a human decided and which way.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| python | bandit | 261 | 261 | 0.0% [0.0%, 1.9%] (0/198) | 0/63 | 0.0% [0.0%, 1.9%] (0/198) | 0/63 | 0/0/0 |
| python | codeql | 50 | 50 | 0.0% [0.0%, 22.8%] (0/13) | 0/37 | 0.0% [0.0%, 22.8%] (0/13) | 0/37 | 0/0/0 |
| python | dlint | 21 | 21 | 5.3% [0.9%, 24.6%] (1/19) | 0/2 | 5.3% [0.9%, 24.6%] (1/19) | 0/2 | 0/0/0 |
| python | ruff | 247 | 247 | 0.0% [0.0%, 2.1%] (0/183) | 0/64 | 0.0% [0.0%, 2.1%] (0/183) | 0/64 | 0/0/0 |
| python | semgrep | 147 | 147 | 0.0% [0.0%, 5.1%] (0/71) | 0/76 | 0.0% [0.0%, 5.1%] (0/71) | 0/76 | 0/0/0 |
| python | semgrep_audit | 33 | 33 | 0.0% [0.0%, 14.3%] (0/23) | 0/10 | 0.0% [0.0%, 14.3%] (0/23) | 0/10 | 0/0/0 |
| python | skylos | 127 | 127 | 0.0% [0.0%, 8.4%] (0/42) | 0/85 | 0.0% [0.0%, 8.4%] (0/42) | 0/85 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 520 | 59.8% | 0.053 |
| security | python | 520 | 59.8% | 0.053 |

## Coverage

- Packet items: 520; labeled by both AI labelers: 520
- Final provenance: pending_adjudication 217, unanimous_ai 303
