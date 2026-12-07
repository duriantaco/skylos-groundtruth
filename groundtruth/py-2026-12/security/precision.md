# Precision on the blind labeled sample

- Packet sha256: `cfc5d7a4c931f6ace64915b27b540191fff33f14d6e48835f0e6e56749e06a61`
- Key sha256: `1139c4ddb24b019b260f5da53bd8e555712f6cc73686a2e7c13c50ea863d5dd1`
- Final labels sha256: `e3d2c729c9a81eb5f6d03c1603be22f76896eb67056ed3e09a2dabcf32f70943`
- AI labeler: openai (api.openai.com, gpt-6.2-astra)

Precision = TP / (TP + FP) over the distinct claims drawn from that tool's own stratum only; items another tool's stratum pulled in are not counted. 95% intervals are Wilson score intervals. Dead code: `dead` is TP, `alive` is FP, `test_only` and `unsure` are excluded and counted. Security: `true_positive` is TP, `false_positive` is FP, `unsure` is excluded and counted.

One AI labeler labeled every item. A human never changes a label the AI gave; the human only decides items the AI marked `unsure` or answered invalidly, and blindly re-labels a seeded audit sample whose agreement with the AI is reported below.

- **AI only**: the AI labeler's own labels. No human input.
- **With adjudication**: the same plus the human decision on every item the AI could not settle. The Adjudicated column shows how many of the tool's items a human decided and which way.

## Security

| Language | Tool | Distinct claims | Sampled | AI-only precision | Excluded (unsure/unresolved) | With adjudication | Excluded (unsure/unresolved) | Adjudicated (TP/FP/other) | Audit agrees |
|---|---|---:|---:|---|---|---|---|---|---|
| python | bandit | 50 | 50 | 6.4% [2.2%, 17.2%] (3/47) | 0/3 | 8.2% [3.2%, 19.2%] (4/49) | 1/0 | 1/1/1 | 4/5 |
| python | codeql | 3 | 3 | 33.3% [6.1%, 79.2%] (1/3) | 0/0 | 33.3% [6.1%, 79.2%] (1/3) | 0/0 | 0/0/0 | 0/1 |
| python | ruff | 28 | 28 | 3.7% [0.7%, 18.3%] (1/27) | 0/1 | 3.6% [0.6%, 17.7%] (1/28) | 0/0 | 0/1/0 | 3/4 |
| python | semgrep | 11 | 11 | 11.1% [2.0%, 43.5%] (1/9) | 0/2 | 18.2% [5.1%, 47.7%] (2/11) | 0/0 | 1/1/0 | 0/0 |
| python | semgrep_audit | 2 | 2 | 0.0% [0.0%, 79.3%] (0/1) | 0/1 | 0.0% [0.0%, 65.8%] (0/2) | 0/0 | 0/1/0 | 0/0 |
| python | skylos | 13 | 13 | 33.3% [12.1%, 64.6%] (3/9) | 0/4 | 36.4% [15.2%, 64.6%] (4/11) | 2/0 | 1/1/2 | 0/0 |

## Agreement between the blind human audit and the AI labeler

| Category | Language | Items | Raw agreement | Cohen's kappa | Auditor unsure (not counted) |
|---|---|---:|---:|---:|---:|
| security | all | 5 | 80.0% | 0.000 | 0 |
| security | python | 5 | 80.0% | 0.000 | 0 |

## Coverage

- Packet items: 66; labeled by the AI: 66; audited: 5
- Final provenance: adjudicated 6, single_ai 60
