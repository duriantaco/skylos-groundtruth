# Tests fixed by the plan of go-2026-12-r3

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 0.7355, repo-level p Holm 1.0000; better: skylos)
- **H_GO2**: does not hold (p Holm 0.0109, repo-level p Holm 1.0000; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 7/58 vs 3/37 | 0.7355 | 0.7355 | 1.0000 | no | no |
| Security precision: Skylos vs gosec | 7/58 vs 8/290 | 0.0055 | 0.0109 | 1.0000 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep_audit | 7/58 vs 2/64 | 0.0839 | 0.0839 | 1.0000 | no | no |
