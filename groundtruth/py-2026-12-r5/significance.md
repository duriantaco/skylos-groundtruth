# Tests fixed by the plan of py-2026-12-r5

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and its corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 0.0003, repo-level p Holm 0.2500; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 10/30 vs 0/32 | 0.0003 | 0.0003 | 0.2500 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs bandit | 10/30 vs 4/601 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Security precision: Skylos vs codeql | 10/30 vs 0/5 | 0.2915 | 0.2915 | 1.0000 | no | no |
| Security precision: Skylos vs dlint | 10/30 vs 0/116 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Security precision: Skylos vs ruff | 10/30 vs 2/564 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Security precision: Skylos vs semgrep_audit | 10/30 vs 0/28 | 0.0008 | 0.0017 | 1.0000 | yes | no |
