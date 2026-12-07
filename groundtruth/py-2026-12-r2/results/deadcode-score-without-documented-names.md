# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 27% (7/26, 14%-46%) | 100% (7/7, 65%-100%) |
| vulture | 19% (7/36, 10%-35%) | 100% (7/7, 65%-100%) |
| deadcode | 7% (7/103, 3%-13%) | 100% (7/7, 65%-100%) |
| dead | 19% (7/37, 9%-34%) | 100% (7/7, 65%-100%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 88% (7/8, 53%-98%) | 70% (7/10, 40%-89%) |
| vulture | 80% (4/5, 38%-96%) | 40% (4/10, 17%-69%) |
| ruff_dead | 89% (8/9, 57%-98%) | 80% (8/10, 49%-94%) |
| deadcode | 14% (5/35, 6%-29%) | 50% (5/10, 24%-76%) |
| pylint_dead | 88% (7/8, 53%-98%) | 70% (7/10, 40%-89%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | MaxHu-xuan/task-state-guard | ok | 0 | 0 | 0 |
| skylos | daimon3332/OutlookRegister | ok | 4 | 3 | 0 |
| skylos | Ch921-cell/Remember-R1 | ok | 44 | 15 | 0 |
| skylos | strongshuai/proxy-checker | ok | 13 | 3 | 8 |
| skylos | Moh4696/cinematic-skill | ok | 19 | 10 | 7 |
| vulture | MaxHu-xuan/task-state-guard | ok | 3 | 3 | 0 |
| vulture | daimon3332/OutlookRegister | ok | 7 | 6 | 0 |
| vulture | Ch921-cell/Remember-R1 | ok | 53 | 36 | 0 |
| vulture | strongshuai/proxy-checker | ok | 25 | 6 | 1 |
| vulture | Moh4696/cinematic-skill | ok | 21 | 8 | 8 |
| ruff_dead | MaxHu-xuan/task-state-guard | ok | 0 | 0 | 0 |
| ruff_dead | daimon3332/OutlookRegister | ok | 0 | 0 | 0 |
| ruff_dead | Ch921-cell/Remember-R1 | ok | 18 | 10 | 0 |
| ruff_dead | strongshuai/proxy-checker | ok | 0 | 0 | 0 |
| ruff_dead | Moh4696/cinematic-skill | ok | 10 | 9 | 0 |
| deadcode | MaxHu-xuan/task-state-guard | ok | 3 | 3 | 0 |
| deadcode | daimon3332/OutlookRegister | ok | 8 | 7 | 0 |
| deadcode | Ch921-cell/Remember-R1 | ok | 361 | 298 | 0 |
| deadcode | strongshuai/proxy-checker | ok | 160 | 98 | 0 |
| deadcode | Moh4696/cinematic-skill | ok | 31 | 11 | 8 |
| dead | MaxHu-xuan/task-state-guard | ok | 1 | 1 | 0 |
| dead | daimon3332/OutlookRegister | ok | 2 | 1 | 0 |
| dead | Ch921-cell/Remember-R1 | ok | 27 | 15 | 0 |
| dead | strongshuai/proxy-checker | ok | 21 | 2 | 0 |
| dead | Moh4696/cinematic-skill | ok | 22 | 9 | 8 |
| pylint_dead | MaxHu-xuan/task-state-guard | ok | 0 | 0 | 0 |
| pylint_dead | daimon3332/OutlookRegister | ok | 0 | 0 | 0 |
| pylint_dead | Ch921-cell/Remember-R1 | ok | 6 | 0 | 0 |
| pylint_dead | strongshuai/proxy-checker | ok | 0 | 0 | 0 |
| pylint_dead | Moh4696/cinematic-skill | ok | 2 | 0 | 0 |
