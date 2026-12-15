# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (3/3, 44%-100%) | 100% (3/3, 44%-100%) |
| skylos_frozen | 33% (3/9, 12%-65%) | 100% (3/3, 44%-100%) |
| go_deadcode | 33% (3/9, 12%-65%) | 100% (3/3, 44%-100%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | n/a | n/a |
| skylos_frozen | n/a | n/a |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | pgrundev/pgbook | ok | 0 | 0 | 0 |
| skylos | KJGX66F/HomeIPHunter | ok | 1 | 0 | 0 |
| skylos | ahmadpiran/restoredrill | ok | 0 | 0 | 0 |
| skylos | arvingarciabtw/ditto | ok | 0 | 0 | 0 |
| skylos | KJGX66F/FreeNodePanel | ok | 1 | 1 | 0 |
| skylos | eamonhou/eamon-claw | ok | 2 | 0 | 0 |
| skylos_frozen | pgrundev/pgbook | ok | 0 | 0 | 0 |
| skylos_frozen | KJGX66F/HomeIPHunter | ok | 1 | 0 | 0 |
| skylos_frozen | ahmadpiran/restoredrill | ok | 0 | 0 | 0 |
| skylos_frozen | arvingarciabtw/ditto | ok | 0 | 0 | 0 |
| skylos_frozen | KJGX66F/FreeNodePanel | ok | 1 | 1 | 0 |
| skylos_frozen | eamonhou/eamon-claw | ok | 8 | 0 | 0 |
| go_deadcode | pgrundev/pgbook | ok | 0 | 0 | 0 |
| go_deadcode | KJGX66F/HomeIPHunter | ok | 3 | 0 | 0 |
| go_deadcode | ahmadpiran/restoredrill | ok | 1 | 0 | 0 |
| go_deadcode | arvingarciabtw/ditto | error | 0 | 0 | 0 |
| go_deadcode | KJGX66F/FreeNodePanel | ok | 0 | 0 | 0 |
| go_deadcode | eamonhou/eamon-claw | ok | 8 | 0 | 0 |
