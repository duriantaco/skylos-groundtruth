# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 42% (14/33, 27%-59%) | 93% (14/15, 70%-99%) |
| vulture | 34% (15/44, 22%-49%) | 100% (15/15, 80%-100%) |
| deadcode | 14% (15/111, 8%-21%) | 100% (15/15, 80%-100%) |
| dead | 33% (15/45, 21%-48%) | 100% (15/15, 80%-100%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 88% (7/8, 53%-98%) | 100% (7/7, 65%-100%) |
| vulture | 80% (4/5, 38%-96%) | 57% (4/7, 25%-84%) |
| ruff_dead | 88% (7/8, 53%-98%) | 100% (7/7, 65%-100%) |
| deadcode | 15% (5/33, 7%-31%) | 71% (5/7, 36%-92%) |
| pylint_dead | 88% (7/8, 53%-98%) | 100% (7/7, 65%-100%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | MaxHu-xuan/task-state-guard | ok | 0 | 0 | 0 |
| skylos | daimon3332/OutlookRegister | ok | 4 | 3 | 0 |
| skylos | Ch921-cell/Remember-R1 | ok | 44 | 15 | 0 |
| skylos | strongshuai/proxy-checker | ok | 13 | 3 | 8 |
| skylos | Moh4696/cinematic-skill | ok | 19 | 10 | 0 |
| vulture | MaxHu-xuan/task-state-guard | ok | 3 | 3 | 0 |
| vulture | daimon3332/OutlookRegister | ok | 7 | 6 | 0 |
| vulture | Ch921-cell/Remember-R1 | ok | 53 | 36 | 0 |
| vulture | strongshuai/proxy-checker | ok | 25 | 6 | 1 |
| vulture | Moh4696/cinematic-skill | ok | 21 | 8 | 0 |
| ruff_dead | MaxHu-xuan/task-state-guard | ok | 0 | 0 | 0 |
| ruff_dead | daimon3332/OutlookRegister | ok | 0 | 0 | 0 |
| ruff_dead | Ch921-cell/Remember-R1 | ok | 18 | 10 | 1 |
| ruff_dead | strongshuai/proxy-checker | ok | 0 | 0 | 0 |
| ruff_dead | Moh4696/cinematic-skill | ok | 10 | 9 | 0 |
| deadcode | MaxHu-xuan/task-state-guard | ok | 3 | 3 | 0 |
| deadcode | daimon3332/OutlookRegister | ok | 8 | 7 | 0 |
| deadcode | Ch921-cell/Remember-R1 | ok | 361 | 298 | 2 |
| deadcode | strongshuai/proxy-checker | ok | 160 | 98 | 0 |
| deadcode | Moh4696/cinematic-skill | ok | 31 | 11 | 0 |
| dead | MaxHu-xuan/task-state-guard | ok | 1 | 1 | 0 |
| dead | daimon3332/OutlookRegister | ok | 2 | 1 | 0 |
| dead | Ch921-cell/Remember-R1 | ok | 27 | 15 | 0 |
| dead | strongshuai/proxy-checker | ok | 21 | 2 | 0 |
| dead | Moh4696/cinematic-skill | ok | 22 | 9 | 0 |
| pylint_dead | MaxHu-xuan/task-state-guard | ok | 0 | 0 | 0 |
| pylint_dead | daimon3332/OutlookRegister | ok | 0 | 0 | 0 |
| pylint_dead | Ch921-cell/Remember-R1 | ok | 6 | 0 | 0 |
| pylint_dead | strongshuai/proxy-checker | ok | 0 | 0 | 0 |
| pylint_dead | Moh4696/cinematic-skill | ok | 2 | 0 | 0 |
