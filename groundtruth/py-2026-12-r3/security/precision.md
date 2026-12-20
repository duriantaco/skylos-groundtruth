# Precision on the blind labeled sample

- Packet sha256: `2dfb09967f26b8625dd1917ca9632e3acf30496021b5402e39f2ef1dfa1b869f`
- Key sha256: `7b919ef5a6508998f200d5a8f576edf6b75cbe061accd3321e2fd6fe212df5c1`
- Final labels sha256: `a9a27b8d75a0b05959e8f0e06f3164f13ec46b1f30a49b6f6e5d5747387e5928`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| python | bandit | 261 | 261 | 0.0% [0.0%, 1.9%] (0/198) | 0/63 | 1.1% [0.4%, 3.3%] (3/261) | 0/0 | 3/60/0 |
| python | codeql | 50 | 50 | 0.0% [0.0%, 22.8%] (0/13) | 0/37 | 2.0% [0.4%, 10.5%] (1/50) | 0/0 | 1/36/0 |
| python | dlint | 21 | 21 | 5.3% [0.9%, 24.6%] (1/19) | 0/2 | 4.8% [0.8%, 22.7%] (1/21) | 0/0 | 0/2/0 |
| python | ruff | 247 | 247 | 0.0% [0.0%, 2.1%] (0/183) | 0/64 | 0.8% [0.2%, 2.9%] (2/247) | 0/0 | 2/62/0 |
| python | semgrep | 147 | 147 | 0.0% [0.0%, 5.1%] (0/71) | 0/76 | 4.1% [1.9%, 8.6%] (6/147) | 0/0 | 6/70/0 |
| python | semgrep_audit | 33 | 33 | 0.0% [0.0%, 14.3%] (0/23) | 0/10 | 3.0% [0.5%, 15.3%] (1/33) | 0/0 | 1/9/0 |
| python | skylos | 127 | 127 | 0.0% [0.0%, 8.4%] (0/42) | 0/85 | 1.6% [0.4%, 5.6%] (2/127) | 0/0 | 2/83/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 520 | 59.8% | 0.053 |
| security | python | 520 | 59.8% | 0.053 |

## Coverage

- Packet items: 520; labeled by both AI labelers: 520
- Final provenance: adjudicated 217, unanimous_ai 303
