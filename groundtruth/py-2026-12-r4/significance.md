# Tests fixed by the plan of py-2026-12-r4

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and its corrected repo-level p are below 0.05.

- **H1**: does not hold (p Holm 0.0054, repo-level p Holm 1.0000; better: skylos)
- **H2**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: skylos)
- **H3**: does not hold (p Holm 0.0054, repo-level p Holm 1.0000; better: semgrep)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs vulture | only Skylos right 15, only vulture right 2 | 0.0023 | 0.0054 | 1.0000 | yes | no |
| Dead imports: Skylos vs ruff_dead | only Skylos right 1, only ruff_dead right 0 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep | 9/136 vs 8/27 | 0.0018 | 0.0054 | 1.0000 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs dead | only Skylos right 12, only dead right 2 | 0.0129 | 0.0906 | 1.0000 | no | no |
| Dead definitions: Skylos vs deadcode | only Skylos right 25, only deadcode right 2 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Dead imports: Skylos vs deadcode | only Skylos right 63, only deadcode right 0 | 0.0000 | 0.0000 | 0.6250 | yes | no |
| Dead imports: Skylos vs pylint_dead | only Skylos right 2, only pylint_dead right 0 | 0.5000 | 1.0000 | 1.0000 | no | no |
| Dead imports: Skylos vs vulture | only Skylos right 49, only vulture right 0 | 0.0000 | 0.0000 | 0.6250 | yes | no |
| Security precision: Skylos vs bandit | 9/136 vs 3/132 | 0.1374 | 0.6872 | 1.0000 | no | no |
| Security precision: Skylos vs codeql | 9/136 vs 4/15 | 0.0267 | 0.1604 | 1.0000 | no | no |
| Security precision: Skylos vs dlint | 9/136 vs 0/17 | 0.5984 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs ruff | 9/136 vs 3/126 | 0.1403 | 0.6872 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep_audit | 9/136 vs 0/17 | 0.5984 | 1.0000 | 1.0000 | no | no |
