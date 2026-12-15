# Precision on the blind labeled sample

- Packet sha256: `8b8574cad0059a83d1cd4e8cd076b8e5ca00878c11e0f0ff7ab68f782b9aa524`
- Key sha256: `f9e23a4f16e32b68039ea310ca54070738ba4a8856c085ed1aed73ebad6ab115`
- Final labels sha256: `5f0b6dacaf2e21799f9af223cfb19d32ae2611f23fd24dfa6743823404cb88d2`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| rust | semgrep | 95 | 95 | 82.4% [71.6%, 89.6%] (56/68) | 0/27 | 82.4% [71.6%, 89.6%] (56/68) | 0/27 | 0/0/0 |
| rust | semgrep_audit | 0 | 0 | n/a (0/0) | 0/0 | n/a (0/0) | 0/0 | 0/0/0 |
| rust | skylos | 79 | 79 | 51.1% [37.0%, 65.0%] (23/45) | 0/34 | 51.1% [37.0%, 65.0%] (23/45) | 0/34 | 0/0/0 |
| rust | skylos_frozen | 79 | 79 | 51.1% [37.0%, 65.0%] (23/45) | 0/34 | 51.1% [37.0%, 65.0%] (23/45) | 0/34 | 0/0/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 129 | 75.2% | 0.586 |
| security | rust | 129 | 75.2% | 0.586 |

## Coverage

- Packet items: 129; labeled by both AI labelers: 129
- Final provenance: pending_adjudication 43, unanimous_ai 86
