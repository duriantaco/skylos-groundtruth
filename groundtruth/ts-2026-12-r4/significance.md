# Tests fixed by the plan of ts-2026-12-r4

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H_TS1**: does not hold (p Holm 0.2863, repo-level p Holm 0.5938; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs knip | only Skylos right 14, only knip right 8 | 0.2863 | 0.2863 | 0.5938 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
