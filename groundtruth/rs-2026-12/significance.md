# Tests fixed by the plan of rs-2026-12

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 0.0503, repo-level p Holm 0.2500; better: semgrep)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 10/59 vs 10/26 | 0.0503 | 0.0503 | 0.2500 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep_audit | 10/59 vs 0/0 | 1.0000 | 1.0000 | n/a | no | no |
