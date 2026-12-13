# go-2026-12: deviations from the plan

Sections 1 to 3 were fixed and published in `go-2026-12-labels` **before any tool ran on the six repositories**. Sections 4 to 7 came after the tools ran.

## 1. Skylos updated to released PyPI `5.12.0` (2026-12-12)

Before any scanner ran and after all 1,742 two-vendor blind labels were frozen, `TOOLS-ADDENDUM.json` pinned the official PyPI `skylos 5.12.0` wheel (`v5.12.0`, commit `448e521504af333b544cd44241b93599745ef027`, SHA-256 `34085337dc7d6dbc49c791c17425e4ab9eea250b351b892b069e53724631efb7`, 0 of 6 drawn repos referenced in source).

## 2. Pure two-vendor AI-unanimous dead-code labels (zero human override)

OpenAI Codex (`gpt-6.2-sol`) and Anthropic Claude (`sonnet`) labeled all 1,742 definitions independently with 0 invalid outputs and 0 evidence-hash mismatches (`99.54%` raw agreement, `100.00%` decided alive/dead agreement, binary Cohen's kappa `κ = 1.0000`; `1,712` unanimous alive, `19` unanimous dead, `1` unanimous test_only, `10` unresolved/excluded).

## 3. Mirror copies in the mechanical draw

Three of the six mechanically drawn Go repositories (`MatinSenPai/Gemini-Config-Checker`, `VisionWormStudio/Gemini-Config-Checker-`, `Violetnyudress/Gemini-Config-Checker-`) were published on GitHub as non-fork mirror copies of the same 279-definition codebase (`fork: false`). To preserve the pre-registered draw without post-hoc replacement, all six repositories are kept in the primary run, and a deduplicated 4-repository sensitivity score is reported alongside it.

## 4. Blind third-vendor adjudication of the 134 security disagreements (2026-12-12)

All 134 unresolved security disagreements between Codex and Claude were resolved blindly by isolated third-vendor (Google Gemini) adjudicators reading only the anonymized `adjudication_queue.jsonl`, `labeling/LABELING.md`, evidence files, and pinned repository checkouts (`11` true positives, `123` false positives, `0` unsure; identical code locations across the three `Gemini-Config-Checker*` mirrors received identical labels). Both `ai_unanimous` and `with_adjudication` views are published together.

## 5. Correction: go deadcode's findings were dropped (2026-12-12)

The first results said `go deadcode` found none of the 19 dead functions and failed on 4 of the 6 repositories. Both were errors
in this benchmark, not in the tool:

- `common.py` read each finding's file from `Position.Filename`. `deadcode -json` calls it `Position.File`, so all 20 findings
  were skipped without a message. The raw output in `results/raw.tar.gz` always had them.
- `deadcode -json` prints `null` when nothing is dead. `run_benchmark.py` took that for an error.

| Dead functions | Published first | Corrected |
|---|---:|---:|
| go deadcode, right when it reports | no reports | 15/18 |
| go deadcode, dead functions found | 0/19 | 15/19 |
| Skylos, right when it reports | 0/12 | 0/12 |
| Skylos, dead functions found | 0/19 | 0/19 |
| H_GO1, only Skylos right : only go deadcode right | 0 : 12 | 3 : 27 |

H_GO1 still does not hold: the gap is beyond chance function by function, but not repository by repository (p = 0.19).

Labels, matching and every other tool's findings are unchanged. `deadcode` v0.54.0 was run again on the six pinned commits: it gave
the same findings as the published raw output on two repositories and `null` with exit code 0 on the other four. That output is
in `results/go_deadcode-raw/`, the first results are in `results/superseded/`, and `groundtruth/renormalize_go_deadcode.py`
rebuilds the corrected run. Tests now cover real `deadcode` output, and an entry the parser cannot read stops the run. Recorded and
raw finding counts were compared for the other tools in rounds 2 and 3 and the three language cohorts. They match,
except for kinds the run leaves out: Knip's unused files and dependencies, the Python `deadcode` tool's commented-out code, and
Skylos's unused exports (see `ts-2026-12/DEVIATIONS.md`, section 7).

## 6. Correction: how the security disagreements were decided (2026-12-12)

The adjudicators' prompt is now published as `security/adjudicator-prompt.txt`. It gives no answers beyond the rubric, and the
session logs show no access to tool names, scores or the other labelers' files. But the step was added after the first scores were
published, the labeling rules call for a person, and `precision.md` called it "human adjudication"; that wording is fixed.

223 of the 287 security items come from the three `Gemini-Config-Checker` copies of section 3. Counting that project once, Skylos is
9/64, Semgrep 7/46 and gosec 0/74.

## 7. Unpinned GitHub Actions: results shown each way (2026-12-12)

The rubric does not say whether `uses: owner/action@v4`, a tag that can be moved instead of a fixed commit, is a real
weakness. Codex called 84 of these 84 findings real and Claude 2. Round 2's single labeler (OpenAI) called all 6 of its own real.
No label is changed to match either side. The items are picked by the rule that reported them (Skylos `SKY-D292`, Semgrep
`github-actions-mutable-action-tag`), never by label, by `groundtruth/action_tag_view.py`:

| Tool | Such findings | As published | Left out | All counted as real |
|---|---:|---:|---:|---:|
| semgrep | 84 | 11/108 | 0/24 | 84/108 |
| skylos | 84 | 13/132 | 2/48 | 86/132 |

The next round's plan has to settle this in the rubric before its draw.

## 8. The labelers loaded the maintainer's notes (2026-12-14)

Both labelers ran as command-line programs under the maintainer's login, and each loaded the maintainer's personal instruction file.
Those files name Skylos and point to a private development log. They hold no findings, labels or results, and they tell blind
labelers not to open the log. The prompt told both to run no commands and read no files. Claude had no tools; Codex still had a read-only
shell, and whether it was used was not recorded. The evidence given to the labelers never said which tool reported an item, and no published reason mentions Skylos.

The labels and scores stay as published. From the next round on, Claude runs with `--setting-sources ""`, and Codex with an empty
`CODEX_HOME` that holds the login only, its shell and web search off.
