# Tests fixed by the plan of rs-2026-12-r2

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 0.0007, repo-level p Holm 1.0000; better: semgrep)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 23/45 vs 56/68 | 0.0007 | 0.0007 | 1.0000 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep_audit | 23/45 vs 0/0 | 1.0000 | 1.0000 | n/a | no | no |
