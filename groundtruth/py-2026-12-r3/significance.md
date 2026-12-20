# Tests fixed by the plan of py-2026-12-r3

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and its corrected repo-level p are below 0.05.

- **H1**: does not hold (p Holm 0.2500, repo-level p Holm 1.0000; better: skylos)
- **H2**: does not hold (p Holm 0.0117, repo-level p Holm 1.0000; better: skylos)
- **H3**: does not hold (p Holm 0.2925, repo-level p Holm 1.0000; better: semgrep)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs vulture | only Skylos right 4, only vulture right 0 | 0.1250 | 0.2500 | 1.0000 | no | no |
| Dead imports: Skylos vs ruff_dead | only Skylos right 9, only ruff_dead right 0 | 0.0039 | 0.0117 | 1.0000 | yes | no |
| Security precision: Skylos vs semgrep | 2/127 vs 6/147 | 0.2925 | 0.2925 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs dead | only Skylos right 26, only dead right 4 | 0.0001 | 0.0006 | 1.0000 | yes | no |
| Dead definitions: Skylos vs deadcode | only Skylos right 5, only deadcode right 0 | 0.0625 | 0.4375 | 1.0000 | no | no |
| Dead imports: Skylos vs deadcode | only Skylos right 9, only deadcode right 0 | 0.0039 | 0.0312 | 0.6250 | yes | no |
| Dead imports: Skylos vs pylint_dead | only Skylos right 2, only pylint_dead right 1 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Dead imports: Skylos vs vulture | only Skylos right 13, only vulture right 0 | 0.0002 | 0.0022 | 0.6250 | yes | no |
| Security precision: Skylos vs bandit | 2/127 vs 3/261 | 0.6640 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs codeql | 2/127 vs 1/50 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs dlint | 2/127 vs 1/21 | 0.3703 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs ruff | 2/127 vs 2/247 | 0.6072 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep_audit | 2/127 vs 1/33 | 0.5024 | 1.0000 | 1.0000 | no | no |
