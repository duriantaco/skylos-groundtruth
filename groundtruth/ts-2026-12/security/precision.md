# Precision on the blind labeled sample

- Packet sha256: `6b50e456bbdbc106a6eb5ad281b067763e77b6ff251908bf10a4be32cd0cee99`
- Key sha256: `0c121f9c7ed6ed9884904ff02a8f3fd1a4d118650cafeeda9b3a5b0d9e3ad499`
- Final labels sha256: `7cdf1778662851a630b9c643e886ee9265b923a7b3293fb1458a9327999ae136`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| typescript | codeql | 3 | 3 | 0.0% [0.0%, 56.1%] (0/3) | 0/0 | 0.0% [0.0%, 56.1%] (0/3) | 0/0 | 0/0/0 |
| typescript | semgrep | 19 | 19 | 0.0% [0.0%, 43.4%] (0/5) | 0/14 | 21.1% [8.5%, 43.3%] (4/19) | 0/0 | 4/10/0 |
| typescript | semgrep_audit | 0 | 0 | n/a (0/0) | 0/0 | n/a (0/0) | 0/0 | 0/0/0 |
| typescript | skylos | 34 | 34 | 0.0% [0.0%, 24.2%] (0/12) | 0/22 | 14.7% [6.4%, 30.1%] (5/34) | 0/0 | 5/17/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 47 | 44.7% | 0.049 |
| security | typescript | 47 | 44.7% | 0.049 |

## Coverage

- Packet items: 47; labeled by both AI labelers: 47
- Final provenance: adjudicated 27, unanimous_ai 20
