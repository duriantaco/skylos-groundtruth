# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 76% (45/59, 64%-85%) | 48% (45/94, 38%-58%) |
| vulture | 42% (59/141, 34%-50%) | 63% (59/94, 53%-72%) |
| deadcode | 21% (64/307, 17%-26%) | 68% (64/94, 58%-77%) |
| dead | 41% (59/145, 33%-49%) | 63% (59/94, 53%-72%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (26/26, 87%-100%) | 93% (26/28, 77%-98%) |
| vulture | 100% (2/2, 34%-100%) | 7% (2/28, 2%-23%) |
| ruff_dead | 100% (27/27, 88%-100%) | 96% (27/28, 82%-99%) |
| deadcode | 10% (4/39, 4%-24%) | 14% (4/28, 6%-31%) |
| pylint_dead | 100% (27/27, 88%-100%) | 96% (27/28, 82%-99%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | jushengzhang/CE-Graph | ok | 30 | 0 | 0 |
| skylos | togethercomputer/HybridAgent | ok | 5 | 3 | 0 |
| skylos | kobimusic/dettato | ok | 22 | 22 | 0 |
| skylos | OliverDOU776/What-Do-Tabulated-Isotherms-Certify- | ok | 13 | 6 | 2 |
| skylos | kuskhan/jetendard | ok | 0 | 0 | 0 |
| skylos | wang2122/sprix-sage-router | ok | 0 | 0 | 0 |
| skylos | Charles-0509/Grok-Register | ok | 18 | 5 | 4 |
| skylos | SulgX/SulgX-Panel | ok | 78 | 41 | 3 |
| skylos | Doriandarko/texts-to-transformer | ok | 1 | 0 | 0 |
| skylos | squall01337/mixamo-llm-mocap | ok | 11 | 7 | 0 |
| skylos | yibie/awesome-jev | ok | 3 | 3 | 0 |
| skylos | nagisanzenin/engram | ok | 17 | 10 | 7 |
| vulture | jushengzhang/CE-Graph | ok | 25 | 15 | 0 |
| vulture | togethercomputer/HybridAgent | ok | 32 | 27 | 0 |
| vulture | kobimusic/dettato | ok | 39 | 3 | 0 |
| vulture | OliverDOU776/What-Do-Tabulated-Isotherms-Certify- | ok | 25 | 23 | 0 |
| vulture | kuskhan/jetendard | ok | 10 | 10 | 0 |
| vulture | wang2122/sprix-sage-router | ok | 3 | 1 | 0 |
| vulture | Charles-0509/Grok-Register | ok | 29 | 5 | 0 |
| vulture | SulgX/SulgX-Panel | ok | 205 | 23 | 146 |
| vulture | Doriandarko/texts-to-transformer | ok | 18 | 4 | 0 |
| vulture | squall01337/mixamo-llm-mocap | ok | 55 | 49 | 0 |
| vulture | yibie/awesome-jev | ok | 13 | 3 | 0 |
| vulture | nagisanzenin/engram | ok | 6 | 6 | 0 |
| ruff_dead | jushengzhang/CE-Graph | ok | 20 | 0 | 0 |
| ruff_dead | togethercomputer/HybridAgent | ok | 0 | 0 | 0 |
| ruff_dead | kobimusic/dettato | ok | 1 | 1 | 0 |
| ruff_dead | OliverDOU776/What-Do-Tabulated-Isotherms-Certify- | ok | 3 | 2 | 0 |
| ruff_dead | kuskhan/jetendard | ok | 0 | 0 | 0 |
| ruff_dead | wang2122/sprix-sage-router | ok | 0 | 0 | 0 |
| ruff_dead | Charles-0509/Grok-Register | ok | 7 | 1 | 0 |
| ruff_dead | SulgX/SulgX-Panel | ok | 10 | 7 | 3 |
| ruff_dead | Doriandarko/texts-to-transformer | ok | 0 | 0 | 0 |
| ruff_dead | squall01337/mixamo-llm-mocap | ok | 1 | 1 | 0 |
| ruff_dead | yibie/awesome-jev | ok | 0 | 0 | 0 |
| ruff_dead | nagisanzenin/engram | ok | 5 | 5 | 0 |
| deadcode | jushengzhang/CE-Graph | ok | 38 | 19 | 0 |
| deadcode | togethercomputer/HybridAgent | ok | 59 | 54 | 0 |
| deadcode | kobimusic/dettato | ok | 117 | 74 | 0 |
| deadcode | OliverDOU776/What-Do-Tabulated-Isotherms-Certify- | ok | 26 | 23 | 0 |
| deadcode | kuskhan/jetendard | ok | 10 | 10 | 0 |
| deadcode | wang2122/sprix-sage-router | ok | 3 | 1 | 0 |
| deadcode | Charles-0509/Grok-Register | ok | 96 | 55 | 0 |
| deadcode | SulgX/SulgX-Panel | ok | 3130 | 2443 | 520 |
| deadcode | Doriandarko/texts-to-transformer | ok | 110 | 61 | 0 |
| deadcode | squall01337/mixamo-llm-mocap | ok | 82 | 72 | 0 |
| deadcode | yibie/awesome-jev | ok | 15 | 4 | 0 |
| deadcode | nagisanzenin/engram | ok | 8 | 8 | 0 |
| dead | jushengzhang/CE-Graph | ok | 10 | 1 | 0 |
| dead | togethercomputer/HybridAgent | ok | 6 | 3 | 0 |
| dead | kobimusic/dettato | ok | 3 | 2 | 0 |
| dead | OliverDOU776/What-Do-Tabulated-Isotherms-Certify- | ok | 6 | 4 | 0 |
| dead | kuskhan/jetendard | ok | 0 | 0 | 0 |
| dead | wang2122/sprix-sage-router | ok | 53 | 0 | 0 |
| dead | Charles-0509/Grok-Register | ok | 26 | 3 | 0 |
| dead | SulgX/SulgX-Panel | ok | 198 | 21 | 141 |
| dead | Doriandarko/texts-to-transformer | ok | 14 | 0 | 0 |
| dead | squall01337/mixamo-llm-mocap | ok | 8 | 2 | 0 |
| dead | yibie/awesome-jev | ok | 1 | 1 | 0 |
| dead | nagisanzenin/engram | ok | 7 | 7 | 0 |
| pylint_dead | jushengzhang/CE-Graph | ok | 20 | 0 | 0 |
| pylint_dead | togethercomputer/HybridAgent | ok | 0 | 0 | 0 |
| pylint_dead | kobimusic/dettato | ok | 0 | 0 | 0 |
| pylint_dead | OliverDOU776/What-Do-Tabulated-Isotherms-Certify- | ok | 1 | 0 | 0 |
| pylint_dead | kuskhan/jetendard | ok | 0 | 0 | 0 |
| pylint_dead | wang2122/sprix-sage-router | ok | 0 | 0 | 0 |
| pylint_dead | Charles-0509/Grok-Register | ok | 6 | 0 | 0 |
| pylint_dead | SulgX/SulgX-Panel | ok | 3 | 0 | 3 |
| pylint_dead | Doriandarko/texts-to-transformer | ok | 0 | 0 | 0 |
| pylint_dead | squall01337/mixamo-llm-mocap | ok | 0 | 0 | 0 |
| pylint_dead | yibie/awesome-jev | ok | 0 | 0 | 0 |
| pylint_dead | nagisanzenin/engram | ok | 0 | 0 | 0 |
