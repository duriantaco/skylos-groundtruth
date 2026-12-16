# Precision on the blind labeled sample

- Packet sha256: `a960402999210ecf45c691604646cacee13ec34c892672c1ef07dfe83bb681ec`
- Key sha256: `f28410f507f02b6bf6c8468d29eedf5211d6ba8e50492e92803ef015f93509dc`
- Final labels sha256: `850800adeb3cc650da8f8dc457879d3ed838d8d3b0e4f119b7c8cfdf03dcef0c`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

Only findings each scanner lists are scored in the security sample. GitHub Action tag findings are excluded.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| python | bandit | 615 | 615 | 0.7% [0.3%, 1.7%] (4/601) | 0/14 | 0.7% [0.3%, 1.7%] (4/601) | 0/14 | 0/0/0 |
| python | codeql | 6 | 6 | 0.0% [0.0%, 43.4%] (0/5) | 0/1 | 0.0% [0.0%, 43.4%] (0/5) | 0/1 | 0/0/0 |
| python | dlint | 118 | 118 | 0.0% [0.0%, 3.2%] (0/116) | 0/2 | 0.0% [0.0%, 3.2%] (0/116) | 0/2 | 0/0/0 |
| python | ruff | 584 | 584 | 0.4% [0.1%, 1.3%] (2/564) | 0/20 | 0.4% [0.1%, 1.3%] (2/564) | 0/20 | 0/0/0 |
| python | semgrep | 58 | 39 | 0.0% [0.0%, 10.7%] (0/32) | 0/7 | 0.0% [0.0%, 10.7%] (0/32) | 0/7 | 0/0/0 |
| python | semgrep_audit | 35 | 35 | 0.0% [0.0%, 12.1%] (0/28) | 0/7 | 0.0% [0.0%, 12.1%] (0/28) | 0/7 | 0/0/0 |
| python | skylos | 81 | 52 | 33.3% [19.2%, 51.2%] (10/30) | 0/22 | 33.3% [19.2%, 51.2%] (10/30) | 0/22 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 751 | 90.8% | 0.284 |
| security | python | 751 | 90.8% | 0.284 |

## Coverage

- Packet items: 751; labeled by both AI labelers: 751
- Final provenance: pending_adjudication 70, unanimous_ai 681
