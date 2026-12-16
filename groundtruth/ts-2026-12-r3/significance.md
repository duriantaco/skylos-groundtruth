# Tests fixed by the plan of ts-2026-12-r3

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 1/15 vs 0/8 | 1.0000 | 1.0000 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs codeql | 1/15 vs 1/8 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep_audit | 1/15 vs 0/3 | 1.0000 | 1.0000 | 1.0000 | no | no |
