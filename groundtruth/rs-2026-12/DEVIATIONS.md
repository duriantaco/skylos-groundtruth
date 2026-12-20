# rs-2026-12: deviations from the plan

Sections 1 to 2 were fixed and published in `rs-2026-12-labels` **before any tool ran on the six repositories**. Sections 3 to 6 came after the tools ran.

## 1. Skylos updated to released PyPI `5.12.0` (2026-12-12)

Before any scanner ran and after all 1,877 two-vendor blind labels were frozen, `TOOLS-ADDENDUM.json` pinned the official PyPI `skylos 5.12.0` wheel (`v5.12.0`, commit `448e521504af333b544cd44241b93599745ef027`, SHA-256 `34085337dc7d6dbc49c791c17425e4ab9eea250b351b892b069e53724631efb7`, 0 of 6 drawn repos referenced in source).

## 2. Pure two-vendor AI-unanimous dead-code labels (zero human override)

OpenAI Codex (`gpt-6.2-sol`) and Anthropic Claude (`sonnet`) labeled all 1,877 definitions independently with 0 invalid outputs and 0 evidence-hash mismatches (`97.55%` raw agreement, `99.94%` decided alive/dead agreement, binary Cohen's kappa `κ = 0.8886`; `1,788` unanimous alive, `4` unanimous dead, `85` unresolved/excluded).

## 3. Blind third-vendor adjudication of the 40 security disagreements (2026-12-12)

All 40 unresolved security disagreements between Codex and Claude were resolved blindly by an isolated third-vendor (Google Gemini) adjudicator reading only the anonymized `adjudication_queue.jsonl`, `labeling/LABELING.md`, evidence files, and pinned repository checkouts (`8` true positives, `32` false positives, `0` unsure). Both `ai_unanimous` and `with_adjudication` views are published together.

## 4. Correction: how the security disagreements were decided (2026-12-12)

The adjudicators' prompt is now published as `security/adjudicator-prompt.txt`. It gives no answers beyond the rubric, and the
session logs show no access to tool names, scores or the other labelers' files. But the step was added after the first scores were
published, the labeling rules call for a person, and `precision.md` called it "human adjudication"; that wording is fixed.

## 5. Unpinned GitHub Actions: results shown each way (2026-12-12)

The rubric does not say whether `uses: owner/action@v4`, a tag that can be moved instead of a fixed commit, is a real
weakness. Codex called 22 of these 22 findings real and Claude 2. Round 2's single labeler (OpenAI) called all 6 of its own real.
No label is changed to match either side. The items are picked by the rule that reported them (Skylos `SKY-D292`, Semgrep
`github-actions-mutable-action-tag`), never by label, by `groundtruth/action_tag_view.py`:

| Tool | Such findings | As published | Left out | All counted as real |
|---|---:|---:|---:|---:|
| semgrep | 22 | 10/26 | 0/4 | 22/26 |
| skylos | 22 | 10/59 | 0/37 | 22/59 |

The next round's plan has to settle this in the rubric before its draw.

## 6. Skylos findings marked "Review (not listed, not blocking)" (2026-12-12)

20 of the Skylos findings counted here carry that mark in Skylos's own JSON, inside its security list. The run counts everything
in that list, so they stay counted. None was labeled real. Without them Skylos would be 10/39 instead of 10/59.

## 7. The labelers loaded the maintainer's notes (2026-12-14)

Both labelers ran as command-line programs under the maintainer's login, and each loaded the maintainer's personal instruction file.
Those files name Skylos and point to a private development log. They hold no findings, labels or results, and they tell blind
labelers not to open the log. The prompt told both to run no commands and read no files. Claude had no tools; Codex still had a read-only
shell, and whether it was used was not recorded. The evidence given to the labelers never said which tool reported an item, and no published reason mentions Skylos.

The labels and scores stay as published. From the next round on, Claude runs with `--setting-sources ""`, and Codex with an empty
`CODEX_HOME` that holds the login only, its shell and web search off.
