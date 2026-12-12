# Tests fixed by the plan of ts-2026-12

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 0.7059, repo-level p Holm 1.0000; better: semgrep)
- **H_TS1**: does not hold (p Holm 0.2204, repo-level p Holm 1.0000; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 5/34 vs 4/19 | 0.7059 | 0.7059 | 1.0000 | no | no |
| Dead definitions: Skylos vs knip | only Skylos right 21, only knip right 11 | 0.1102 | 0.2204 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs codeql | 5/34 vs 0/3 | 1.0000 | 1.0000 | 0.5000 | no | no |
| Security precision: Skylos vs semgrep_audit | 5/34 vs 0/0 | 1.0000 | 1.0000 | n/a | no | no |
