# Tests fixed by the plan of py-2026-12-r6

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and its corrected repo-level p are below 0.05.

- **H1**: does not hold (p Holm 0.0635, repo-level p Holm 0.5938; better: skylos)
- **H2**: does not hold (p Holm 0.0000, repo-level p Holm 0.5000; better: ruff_dead)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs vulture | only Skylos right 82, only vulture right 59 | 0.0635 | 0.0635 | 0.5938 | no | no |
| Dead imports: Skylos vs ruff_dead | only Skylos right 0, only ruff_dead right 27 | 0.0000 | 0.0000 | 0.5000 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs dead | only Skylos right 86, only dead right 59 | 0.0305 | 0.0610 | 1.0000 | no | no |
| Dead definitions: Skylos vs deadcode | only Skylos right 243, only deadcode right 64 | 0.0000 | 0.0000 | 0.0391 | yes | yes |
| Dead imports: Skylos vs deadcode | only Skylos right 37, only deadcode right 4 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Dead imports: Skylos vs pylint_dead | only Skylos right 0, only pylint_dead right 27 | 0.0000 | 0.0000 | 1.0000 | yes | no |
| Dead imports: Skylos vs vulture | only Skylos right 0, only vulture right 2 | 0.5000 | 0.5000 | 1.0000 | no | no |
