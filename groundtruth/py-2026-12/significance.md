| Comparison | Counts | p | p (Holm) | Repo-level p (Holm) | Holds at 0.05 | Holds across repos |
|---|---|---:|---:|---:|---|---|
| Dead definitions: Skylos vs vulture | only Skylos right 4, only vulture right 1 | 0.3750 | 1.0000 | 1.0000 | no | no |
| Dead imports: Skylos vs ruff_dead | only Skylos right 13, only ruff_dead right 0 | 0.0002 | 0.0020 | 1.0000 | yes | no |
| Dead imports: Skylos vs vulture | only Skylos right 7, only vulture right 0 | 0.0156 | 0.1094 | 1.0000 | no | no |
| Security precision: Skylos vs bandit | 4/11 vs 4/49 | 0.0309 | 0.1544 | 1.0000 | no | no |
| Security precision: Skylos vs codeql | 4/11 vs 1/3 | 1.0000 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs ruff | 4/11 vs 1/28 | 0.0169 | 0.1094 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep | 4/11 vs 2/11 | 0.6351 | 1.0000 | 1.0000 | no | no |
| Security precision: Skylos vs semgrep_audit | 4/11 vs 0/2 | 1.0000 | 1.0000 | n/a | no | no |
