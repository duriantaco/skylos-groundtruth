# Tests fixed by the plan of go-2026-12-r2

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: semgrep)
- **H_GO1**: does not hold (p Holm 0.0938, repo-level p Holm 1.0000; better: skylos)
- **H_GO2**: does not hold (p Holm 0.1205, repo-level p Holm 1.0000; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 8/37 vs 7/29 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Dead definitions: Skylos vs go_deadcode | only Skylos right 6, only go_deadcode right 0 | 0.0312 | 0.0938 | 1.0000 | no | no |
| Security precision: Skylos vs gosec | 8/37 vs 4/55 | 0.0603 | 0.1205 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep_audit | 8/37 vs 0/24 | 0.0177 | 0.0177 | 0.2500 | yes | no |
