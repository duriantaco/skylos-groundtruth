# Tests fixed by the plan of py-2026-12-r6

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and its corrected repo-level p are below 0.05.

- **H1**: does not hold (p Holm 0.0000, repo-level p Holm 0.3906; better: skylos)
- **H2**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: ruff_dead)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs vulture | only Skylos right 81, only vulture right 27 | 0.0000 | 0.0000 | 0.3906 | yes | no |
| Dead imports: Skylos vs ruff_dead | only Skylos right 1, only ruff_dead right 2 | 1.0000 | 1.0000 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs dead | only Skylos right 85, only dead right 27 | 0.0000 | 0.0000 | 0.7500 | yes | no |
| Dead definitions: Skylos vs deadcode | only Skylos right 233, only deadcode right 23 | 0.0000 | 0.0000 | 0.0781 | yes | no |
| Dead imports: Skylos vs deadcode | only Skylos right 59, only deadcode right 0 | 0.0000 | 0.0000 | 0.2500 | yes | no |
| Dead imports: Skylos vs pylint_dead | only Skylos right 1, only pylint_dead right 2 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Dead imports: Skylos vs vulture | only Skylos right 24, only vulture right 0 | 0.0000 | 0.0000 | 0.7500 | yes | no |
