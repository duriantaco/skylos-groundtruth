# Tests fixed by the plan of py-2026-12-r2

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and its corrected repo-level p are below 0.05. With five repositories the smallest possible repo-level p is 0.0625, so this round cannot confirm a claim; it can contradict one, and it sizes the confirmatory round.

- **H1**: does not hold (p Holm 0.6662, repo-level p Holm 1.0000; better: skylos)
- **H2**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: ruff_dead)
- **H3**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs vulture | only Skylos right 26, only vulture right 17 | 0.2221 | 0.6662 | 1.0000 | no | no |
| Dead imports: Skylos vs ruff_dead | only Skylos right 0, only ruff_dead right 1 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep | 16/43 vs 7/19 | 1.0000 | 1.0000 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs dead | only Skylos right 27, only dead right 17 | 0.1742 | 0.8709 | 1.0000 | no | no |
| Dead definitions: Skylos vs deadcode | only Skylos right 77, only deadcode right 1 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Dead imports: Skylos vs deadcode | only Skylos right 32, only deadcode right 1 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Dead imports: Skylos vs pylint_dead | only Skylos right 1, only pylint_dead right 1 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Dead imports: Skylos vs vulture | only Skylos right 4, only vulture right 1 | 0.3750 | 0.9656 | 1.0000 | no | no |
| Security precision: Skylos vs bandit | 16/43 vs 6/259 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Security precision: Skylos vs codeql | 16/43 vs 8/33 | 0.3200 | 0.9656 | 1.0000 | no | no |
| Security precision: Skylos vs dlint | 16/43 vs 1/72 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Security precision: Skylos vs ruff | 16/43 vs 3/235 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Security precision: Skylos vs semgrep_audit | 16/43 vs 1/9 | 0.2414 | 0.9656 | 1.0000 | no | no |
