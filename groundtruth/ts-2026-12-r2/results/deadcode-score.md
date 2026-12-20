# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 4% (1/28, 1%-18%) | 50% (1/2, 9%-91%) |
| skylos_frozen | 4% (1/28, 1%-18%) | 50% (1/2, 9%-91%) |
| knip | 8% (1/12, 1%-35%) | 50% (1/2, 9%-91%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (2/2, 34%-100%) | 100% (2/2, 34%-100%) |
| skylos_frozen | 100% (2/2, 34%-100%) | 100% (2/2, 34%-100%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | CristianOlivera1/Aura | ok | 6 | 0 | 0 |
| skylos | mahdidavoodi7/react-native-continued-task | ok | 0 | 0 | 0 |
| skylos | gokulrajaram/ProductSpec | ok | 11 | 1 | 0 |
| skylos | Vistyy/nopus | ok | 3 | 1 | 0 |
| skylos | ai-builders-foundation/ai-builders-curriculum | ok | 31 | 3 | 18 |
| skylos | fayazara/robot-heads | ok | 3 | 0 | 0 |
| skylos_frozen | CristianOlivera1/Aura | ok | 6 | 0 | 0 |
| skylos_frozen | mahdidavoodi7/react-native-continued-task | ok | 0 | 0 | 0 |
| skylos_frozen | gokulrajaram/ProductSpec | ok | 11 | 1 | 0 |
| skylos_frozen | Vistyy/nopus | ok | 3 | 1 | 0 |
| skylos_frozen | ai-builders-foundation/ai-builders-curriculum | ok | 31 | 3 | 18 |
| skylos_frozen | fayazara/robot-heads | ok | 3 | 0 | 0 |
| knip | CristianOlivera1/Aura | ok | 6 | 0 | 0 |
| knip | mahdidavoodi7/react-native-continued-task | ok | 3 | 0 | 1 |
| knip | gokulrajaram/ProductSpec | ok | 0 | 0 | 0 |
| knip | Vistyy/nopus | ok | 2 | 0 | 0 |
| knip | ai-builders-foundation/ai-builders-curriculum | error | 0 | 0 | 0 |
| knip | fayazara/robot-heads | ok | 3 | 0 | 0 |
