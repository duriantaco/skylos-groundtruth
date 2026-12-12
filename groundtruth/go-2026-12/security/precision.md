# Precision on the blind labeled sample

- Packet sha256: `dfe4a361944e40d30488beee23233f4c5168f13576fb9a7b6f7c4ceeec0b1df4`
- Key sha256: `28fb4ab160f1e9f8c9eef01f32b4d22dcf3e7563f6fa8cd91d0c7691141764d1`
- Final labels sha256: `94282f4c564113436de3aa997a65f367863d8773655d30b11bfeabdbeff06d29`
- AI labelers: codex (openai, gpt-6.2-sol), claude (anthropic, sonnet)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

- **AI-unanimous**: only items both AI labelers gave the same non-unsure label. No human input.
- **With adjudication**: AI-unanimous items plus the adjudicator's label for every disagreement. The Adjudicated column shows how many of the tool's items were decided that way and how; `adjudications.jsonl` names the adjudicator of each.

## Security

| Language | Tool | Distinct claims | Sampled | AI-unanimous precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) |
|---|---|---:|---:|---|---|---|---|---|
| go | gosec | 146 | 146 | 0.0% [0.0%, 3.3%] (0/112) | 0/34 | 0.0% [0.0%, 2.6%] (0/146) | 0/0 | 0/34/0 |
| go | semgrep | 108 | 108 | 9.1% [2.5%, 27.8%] (2/22) | 0/86 | 10.2% [5.8%, 17.3%] (11/108) | 0/0 | 9/77/0 |
| go | semgrep_audit | 17 | 17 | 0.0% [0.0%, 19.4%] (0/16) | 0/1 | 0.0% [0.0%, 18.4%] (0/17) | 0/0 | 0/1/0 |
| go | skylos | 132 | 132 | 6.1% [1.7%, 19.6%] (2/33) | 0/99 | 9.8% [5.8%, 16.1%] (13/132) | 0/0 | 11/88/0 |

## Agreement between the AI labelers

| Category | Language | Items | Raw agreement | Cohen's kappa |
|---|---|---:|---:|---:|
| security | all | 287 | 54.7% | 0.062 |
| security | go | 287 | 54.7% | 0.062 |

## Coverage

- Packet items: 287; labeled by both AI labelers: 287
- Final provenance: adjudicated 134, unanimous_ai 153
