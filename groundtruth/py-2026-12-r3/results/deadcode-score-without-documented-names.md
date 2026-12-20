# Dead code against whole-repository labels

## Definitions

| Tool | Precision | Recall |
|---|---|---|
| skylos | 71% (15/21, 50%-86%) | 94% (15/16, 72%-99%) |
| vulture | 60% (15/25, 41%-77%) | 94% (15/16, 72%-99%) |
| deadcode | 58% (15/26, 39%-74%) | 94% (15/16, 72%-99%) |
| dead | 31% (11/35, 19%-48%) | 69% (11/16, 44%-86%) |

## Imports

| Tool | Precision | Recall |
|---|---|---|
| skylos | 100% (19/19, 83%-100%) | 79% (19/24, 60%-91%) |
| vulture | 100% (6/6, 61%-100%) | 25% (6/24, 12%-45%) |
| ruff_dead | 69% (18/26, 50%-83%) | 75% (18/24, 55%-88%) |
| deadcode | 100% (10/10, 72%-100%) | 42% (10/24, 24%-61%) |
| pylint_dead | 100% (18/18, 82%-100%) | 75% (18/24, 55%-88%) |

## Runs

| Tool | Repo | Status | Findings | Other kinds | Unmatched |
|---|---|---|---|---|---|
| skylos | nolangz/pixel2motion | ok | 1 | 1 | 0 |
| skylos | yo-WASSUP/Good-Badminton | ok | 23 | 4 | 5 |
| skylos | skilltraining-project/skill-training | ok | 0 | 0 | 0 |
| skylos | fuxiaoai/tidings-rss | ok | 4 | 3 | 0 |
| skylos | anthropics/single-agent-loop-kit | ok | 2 | 0 | 0 |
| skylos | miqdadbadjuber/anti-slop | ok | 12 | 8 | 0 |
| skylos | elliottdehn/open-jobs | ok | 39 | 21 | 12 |
| skylos | trustybird/AvenCores-open-antigravity-patcher | ok | 18 | 4 | 0 |
| vulture | nolangz/pixel2motion | ok | 2 | 2 | 0 |
| vulture | yo-WASSUP/Good-Badminton | ok | 41 | 25 | 4 |
| vulture | skilltraining-project/skill-training | ok | 0 | 0 | 0 |
| vulture | fuxiaoai/tidings-rss | ok | 0 | 0 | 0 |
| vulture | anthropics/single-agent-loop-kit | ok | 7 | 0 | 0 |
| vulture | miqdadbadjuber/anti-slop | ok | 9 | 5 | 0 |
| vulture | elliottdehn/open-jobs | ok | 12 | 8 | 0 |
| vulture | trustybird/AvenCores-open-antigravity-patcher | ok | 13 | 3 | 0 |
| ruff_dead | nolangz/pixel2motion | ok | 0 | 0 | 0 |
| ruff_dead | yo-WASSUP/Good-Badminton | ok | 15 | 3 | 1 |
| ruff_dead | skilltraining-project/skill-training | ok | 0 | 0 | 0 |
| ruff_dead | fuxiaoai/tidings-rss | ok | 1 | 0 | 0 |
| ruff_dead | anthropics/single-agent-loop-kit | ok | 1 | 0 | 0 |
| ruff_dead | miqdadbadjuber/anti-slop | ok | 1 | 1 | 0 |
| ruff_dead | elliottdehn/open-jobs | ok | 8 | 3 | 2 |
| ruff_dead | trustybird/AvenCores-open-antigravity-patcher | ok | 15 | 0 | 0 |
| deadcode | nolangz/pixel2motion | ok | 2 | 2 | 0 |
| deadcode | yo-WASSUP/Good-Badminton | ok | 50 | 34 | 4 |
| deadcode | skilltraining-project/skill-training | ok | 0 | 0 | 0 |
| deadcode | fuxiaoai/tidings-rss | ok | 0 | 0 | 0 |
| deadcode | anthropics/single-agent-loop-kit | ok | 7 | 0 | 0 |
| deadcode | miqdadbadjuber/anti-slop | ok | 12 | 8 | 0 |
| deadcode | elliottdehn/open-jobs | ok | 28 | 23 | 0 |
| deadcode | trustybird/AvenCores-open-antigravity-patcher | ok | 21 | 7 | 0 |
| dead | nolangz/pixel2motion | ok | 0 | 0 | 0 |
| dead | yo-WASSUP/Good-Badminton | ok | 14 | 6 | 4 |
| dead | skilltraining-project/skill-training | ok | 0 | 0 | 0 |
| dead | fuxiaoai/tidings-rss | ok | 0 | 0 | 0 |
| dead | anthropics/single-agent-loop-kit | ok | 3 | 0 | 0 |
| dead | miqdadbadjuber/anti-slop | ok | 3 | 3 | 0 |
| dead | elliottdehn/open-jobs | ok | 27 | 5 | 0 |
| dead | trustybird/AvenCores-open-antigravity-patcher | ok | 11 | 1 | 0 |
| pylint_dead | nolangz/pixel2motion | ok | 0 | 0 | 0 |
| pylint_dead | yo-WASSUP/Good-Badminton | ok | 7 | 0 | 1 |
| pylint_dead | skilltraining-project/skill-training | ok | 0 | 0 | 0 |
| pylint_dead | fuxiaoai/tidings-rss | ok | 1 | 0 | 0 |
| pylint_dead | anthropics/single-agent-loop-kit | ok | 0 | 0 | 0 |
| pylint_dead | miqdadbadjuber/anti-slop | ok | 0 | 0 | 0 |
| pylint_dead | elliottdehn/open-jobs | ok | 4 | 0 | 0 |
| pylint_dead | trustybird/AvenCores-open-antigravity-patcher | ok | 7 | 0 | 0 |
