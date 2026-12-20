# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 54% (7/13, 29%-77%) | 88% (7/8, 53%-98%) |
| vulture | 42% (5/12, 19%-68%) | 62% (5/8, 31%-86%) |
| ruff_dead | n/a | 0% (0/8, 0%-32%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (7/7, 65%-100%) | 50% (7/14, 27%-73%) |
| vulture | n/a | 0% (0/14, 0%-22%) |
| ruff_dead | 35% (7/20, 18%-57%) | 50% (7/14, 27%-73%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | konlu/story-studio | ok | 9 | 3 | 0 |
| skylos | VoxDance-Lab/VoxMel | ok | 31 | 17 | 0 |
| skylos | speridlabs/idol-sdk | ok | 7 | 7 | 0 |
| vulture | konlu/story-studio | ok | 4 | 4 | 0 |
| vulture | VoxDance-Lab/VoxMel | ok | 28 | 16 | 0 |
| vulture | speridlabs/idol-sdk | ok | 1 | 1 | 0 |
| ruff_dead | konlu/story-studio | ok | 7 | 0 | 0 |
| ruff_dead | VoxDance-Lab/VoxMel | ok | 4 | 0 | 0 |
| ruff_dead | speridlabs/idol-sdk | ok | 10 | 1 | 0 |
