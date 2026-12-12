# Tests fixed by the plan of go-2026-12

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 1.0000, repo-level p Holm 0.5625; better: semgrep)
- **H_GO1**: does not hold (p Holm 0.0010, repo-level p Holm 0.5000; better: go_deadcode)
- **H_GO2**: does not hold (p Holm 0.0001, repo-level p Holm 0.1875; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 13/132 vs 11/108 | 1.0000 | 1.0000 | 0.5625 | no | no |
| Dead definitions: Skylos vs go_deadcode | only Skylos right 0, only go_deadcode right 12 | 0.0005 | 0.0010 | 0.5000 | yes | no |
| Security precision: Skylos vs gosec | 13/132 vs 0/146 | 0.0000 | 0.0001 | 0.1875 | yes | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep_audit | 13/132 vs 0/17 | 0.3635 | 0.3635 | 0.0625 | no | no |
