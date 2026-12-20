# Tests fixed by the plan of ts-2026-12-r2

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 0.3538, repo-level p Holm 1.0000; better: semgrep)
- **H_TS1**: does not hold (p Holm 0.0008, repo-level p Holm 1.0000; better: knip)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 1/21 vs 1/5 | 0.3538 | 0.3538 | 1.0000 | no | no |
| Dead definitions: Skylos vs knip | only Skylos right 2, only knip right 18 | 0.0004 | 0.0008 | 1.0000 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs codeql | 1/21 vs 0/2 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep_audit | 1/21 vs 0/0 | 1.0000 | 1.0000 | n/a | no | no |
