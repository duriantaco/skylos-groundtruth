# Tests fixed by the plan of go-2026-12

## Primary claims

Decision rule: a primary claim holds only if both its corrected item-level p and corrected repo-level p are below 0.05.

- **H3**: does not hold (p Holm 1.0000, repo-level p Holm 1.0000; better: semgrep)
- **H_GO1**: does not hold (p Holm 0.0015, repo-level p Holm 0.7500; better: go_deadcode)
- **H_GO2**: does not hold (p Holm 0.1011, repo-level p Holm 1.0000; better: skylos)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep | 2/33 vs 2/22 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Dead definitions: Skylos vs go_deadcode | only Skylos right 0, only go_deadcode right 12 | 0.0005 | 0.0015 | 0.7500 | yes | no |
| Security precision: Skylos vs gosec | 2/33 vs 0/112 | 0.0506 | 0.1011 | 1.0000 | no | no |

## Secondary comparisons (descriptive)

| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Security precision: Skylos vs semgrep_audit | 2/33 vs 0/16 | 1.0000 | 1.0000 | 0.5000 | no | no |
