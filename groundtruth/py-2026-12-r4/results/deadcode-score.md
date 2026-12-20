# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (22/22, 85%-100%) | 88% (22/25, 70%-96%) |
| skylos_frozen | 100% (21/21, 85%-100%) | 84% (21/25, 65%-94%) |
| vulture | 62% (23/37, 46%-76%) | 92% (23/25, 75%-98%) |
| deadcode | 49% (23/47, 35%-63%) | 92% (23/25, 75%-98%) |
| dead | 68% (23/34, 51%-81%) | 92% (23/25, 75%-98%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (54/54, 93%-100%) | 100% (54/54, 93%-100%) |
| skylos_frozen | 100% (53/53, 93%-100%) | 98% (53/54, 90%-100%) |
| vulture | 100% (5/5, 57%-100%) | 9% (5/54, 4%-20%) |
| ruff_dead | 100% (53/53, 93%-100%) | 98% (53/54, 90%-100%) |
| deadcode | 33% (9/27, 19%-52%) | 17% (9/54, 9%-29%) |
| pylint_dead | 100% (52/52, 93%-100%) | 96% (52/54, 87%-99%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 44 | 5 | 0 |
| skylos | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| skylos | Nanako0129/pilotfish | ok | 2 | 0 | 0 |
| skylos | Pyromind-Dynamics/PyroDash | ok | 4 | 3 | 0 |
| skylos | Leron-X/leronx | ok | 18 | 3 | 0 |
| skylos | secwind7/polytech-tree | ok | 78 | 21 | 47 |
| skylos | jayergood/MultiAgent-Search | ok | 14 | 2 | 0 |
| skylos | MORTEN-BUUR/nordef-matrix-open-control | ok | 0 | 0 | 0 |
| skylos_frozen | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 44 | 5 | 0 |
| skylos_frozen | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| skylos_frozen | Nanako0129/pilotfish | ok | 2 | 0 | 0 |
| skylos_frozen | Pyromind-Dynamics/PyroDash | ok | 4 | 3 | 0 |
| skylos_frozen | Leron-X/leronx | ok | 18 | 3 | 0 |
| skylos_frozen | secwind7/polytech-tree | ok | 78 | 21 | 47 |
| skylos_frozen | jayergood/MultiAgent-Search | ok | 12 | 2 | 0 |
| skylos_frozen | MORTEN-BUUR/nordef-matrix-open-control | ok | 0 | 0 | 0 |
| vulture | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 50 | 31 | 0 |
| vulture | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| vulture | Nanako0129/pilotfish | ok | 0 | 0 | 0 |
| vulture | Pyromind-Dynamics/PyroDash | ok | 5 | 4 | 0 |
| vulture | Leron-X/leronx | ok | 57 | 38 | 0 |
| vulture | secwind7/polytech-tree | ok | 3 | 1 | 0 |
| vulture | jayergood/MultiAgent-Search | ok | 13 | 3 | 0 |
| vulture | MORTEN-BUUR/nordef-matrix-open-control | ok | 3 | 3 | 0 |
| ruff_dead | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 24 | 1 | 0 |
| ruff_dead | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| ruff_dead | Nanako0129/pilotfish | ok | 2 | 0 | 0 |
| ruff_dead | Pyromind-Dynamics/PyroDash | ok | 0 | 0 | 0 |
| ruff_dead | Leron-X/leronx | ok | 12 | 2 | 0 |
| ruff_dead | secwind7/polytech-tree | ok | 14 | 5 | 0 |
| ruff_dead | jayergood/MultiAgent-Search | ok | 9 | 0 | 0 |
| ruff_dead | MORTEN-BUUR/nordef-matrix-open-control | ok | 0 | 0 | 0 |
| deadcode | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 109 | 85 | 0 |
| deadcode | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| deadcode | Nanako0129/pilotfish | ok | 0 | 0 | 0 |
| deadcode | Pyromind-Dynamics/PyroDash | ok | 6 | 5 | 0 |
| deadcode | Leron-X/leronx | ok | 74 | 49 | 2 |
| deadcode | secwind7/polytech-tree | ok | 9 | 6 | 0 |
| deadcode | jayergood/MultiAgent-Search | ok | 64 | 32 | 0 |
| deadcode | MORTEN-BUUR/nordef-matrix-open-control | ok | 3 | 3 | 0 |
| dead | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 18 | 1 | 0 |
| dead | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| dead | Nanako0129/pilotfish | ok | 0 | 0 | 0 |
| dead | Pyromind-Dynamics/PyroDash | ok | 3 | 2 | 0 |
| dead | Leron-X/leronx | ok | 20 | 7 | 0 |
| dead | secwind7/polytech-tree | ok | 5 | 4 | 0 |
| dead | jayergood/MultiAgent-Search | ok | 11 | 2 | 0 |
| dead | MORTEN-BUUR/nordef-matrix-open-control | ok | 0 | 0 | 0 |
| pylint_dead | yuedai-pbc/FINESSE-Financial-Reasoning-Agent | ok | 23 | 0 | 0 |
| pylint_dead | lvzuojing/mcd-wrapped | ok | 0 | 0 | 0 |
| pylint_dead | Nanako0129/pilotfish | ok | 2 | 0 | 0 |
| pylint_dead | Pyromind-Dynamics/PyroDash | ok | 0 | 0 | 0 |
| pylint_dead | Leron-X/leronx | ok | 10 | 0 | 0 |
| pylint_dead | secwind7/polytech-tree | ok | 9 | 0 | 0 |
| pylint_dead | jayergood/MultiAgent-Search | ok | 8 | 0 | 0 |
| pylint_dead | MORTEN-BUUR/nordef-matrix-open-control | ok | 0 | 0 | 0 |
