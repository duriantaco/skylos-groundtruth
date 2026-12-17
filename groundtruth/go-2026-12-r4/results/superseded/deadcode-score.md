# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 67% (2/3, 21%-94%) | 5% (2/42, 1%-16%) |
| go_deadcode | 3% (1/31, 1%-16%) | 2% (1/42, 0%-12%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | n/a | n/a |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | JuliusBrussee/caveman-browse | ok | 12 | 1 | 11 |
| skylos | eust-w/CSNative | ok | 2 | 0 | 0 |
| skylos | yuruyurau/sketch | ok | 0 | 0 | 0 |
| skylos | frankkk96/FlashQwen | ok | 1 | 0 | 0 |
| skylos | xinxinshuhao-create/lobsterai2api | ok | 0 | 0 | 0 |
| skylos | erfnzdeh/my.edu.sharif.edu-sniper | ok | 1 | 1 | 0 |
| skylos | Continuum-AI-Corp/scuttle | ok | 0 | 0 | 0 |
| skylos | TurtleReside/Gemini-Config-Checker- | ok | 5 | 0 | 5 |
| go_deadcode | JuliusBrussee/caveman-browse | ok | 0 | 0 | 0 |
| go_deadcode | eust-w/CSNative | error | 0 | 0 | 0 |
| go_deadcode | yuruyurau/sketch | ok | 1 | 0 | 1 |
| go_deadcode | frankkk96/FlashQwen | ok | 1 | 0 | 0 |
| go_deadcode | xinxinshuhao-create/lobsterai2api | ok | 0 | 0 | 0 |
| go_deadcode | erfnzdeh/my.edu.sharif.edu-sniper | ok | 0 | 0 | 0 |
| go_deadcode | Continuum-AI-Corp/scuttle | ok | 30 | 0 | 0 |
| go_deadcode | TurtleReside/Gemini-Config-Checker- | ok | 0 | 0 | 0 |
