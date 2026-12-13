# py-2026-12-r3: deviations from the plan

The plan (`PLAN.md`, release `py-2026-12-r3-plan`) was published before the draw and before any labeling or tool run. Sections 1 to 5 were fixed and published in `py-2026-12-r3-labels` **before any tool ran on the eight repositories**. Sections 6 to 9 came after the tools ran.

## 1. Skylos version updated from local pre-release wheel to released PyPI `5.12.0` (2026-12-12)

`py-2026-12-r3-plan` originally froze a local pre-release wheel (`skylos 5.8.0-local-prerelease`). Before any scanner ran and after all 2,574 two-vendor blind labels were frozen, the maintainer released `skylos 5.12.0` on PyPI (`v5.12.0`, commit `448e521504af333b544cd44241b93599745ef027`, macOS arm64 wheel SHA-256 `34085337dc7d6dbc49c791c17425e4ab9eea250b351b892b069e53724631efb7`, sdist SHA-256 `867bf460e52e0c8a006488a14b1b9c67e11f0a5ddafea2fb4d4502664886a402`).

A fresh contamination scan of `duriantaco/skylos` at `v5.12.0` (`contamination-skylos-v5.12.0.txt`, 478 referenced repositories) confirmed that **0 of the 8 drawn repositories** appear anywhere in the `v5.12.0` source tree. Recorded in `TOOLS-ADDENDUM.json`.

## 2. CodeQL `2.27.6` added before any tool run (2026-12-12)

`py-2026-12-r3-plan` initially omitted CodeQL because it was not yet installed on the local runner. Before any tool ran, the exact same macOS CodeQL bundle used in Rounds 1 and 2 (`codeql-bundle-v2.27.6`, `codeql-bundle-osx64.tar.zst`, SHA-256 `7240fa82b9ec43d0dc6d00a59f457e639b891f7ec5bc11409d77cf6506a6255f`, `codeql/python-queries@1.9.2`) was installed and verified so Round 3 includes every competitor from Round 2 (6 dead-code tools and 7 security tools). Recorded in `TOOLS-ADDENDUM.json`.

## 3. Pure two-vendor AI-unanimous dead-code labels (zero human override)

Both independent AI labelers (`codex` / OpenAI `gpt-6.2-sol` and `claude` / Anthropic `sonnet`) labeled all 2,574 definitions with 0 invalid outputs and 0 evidence-hash mismatches, reaching **98.33% raw agreement** (`2,531 / 2,574` unanimous: `2,487 alive`, `40 dead`, `4 test_only`; binary dead/alive agreement `99.53%`, **Cohen's kappa `κ = 0.8672`**).

To eliminate maintainer adjudication bias on dead-code ground truth, dead-code scoring uses the **pure two-vendor AI-unanimous labels** published in `py-2026-12-r3-labels`: the 43 items where the two vendors disagreed (`7` Codex dead / Claude alive, `5` Codex alive / Claude dead) or marked unsure (`31` Codex unsure / Claude alive) remain unresolved (`null`) and are excluded from precision and recall denominators rather than decided by the Skylos author. Both raw vendor files and `adjudication_queue.jsonl` are published intact so anyone can inspect or adjudicate them independently.

## 4. Sensitivity lists pre-computed before any tool run

Following Round 2's protocol, `groundtruth/sensitivity_lists.py` was run on the 8 pinned commits before any scanner ran, producing `duplicate-imports.json` (37 items) and `documented-names.json` (147 items). Both sensitivity views are reported alongside the full dead-code scores.

## 5. UTF-8 BOM files in `yo-WASSUP/Good-Badminton`

Three `.py` files in `yo-WASSUP/Good-Badminton` (`main.py`, `badminton_analysis/system.py`, `badminton_analysis/detection/shuttlecock.py`) contain a leading UTF-8 BOM (`U+FEFF`) that Python's `ast.parse` rejected during universe extraction (`commitment.json` `unparsed_files`). Their definitions are absent from the packet and therefore excluded uniformly for all tools.

## 6. Blind third-vendor adjudication of the 217 security disagreements (2026-12-12)

**Corrected in section 7.** The text below is kept as first published.

On the 520 security locations, OpenAI Codex (`gpt-6.2-sol`) and Anthropic Claude (`sonnet`) agreed on 303 items (`302` false positives, `1` true positive) and disagreed or marked unsure on 217 items (`κ = 0.053`, mostly 186 missing-caller `unsure` items from Codex and 22 CI/Docker hardening splits). Rather than leaving 42% of security claims unresolved or having the Skylos author decide them, isolated third-vendor (Google Gemini) adjudicators read only the anonymized `adjudication_queue.jsonl` (zero tool names, zero `key.json`), `labeling/LABELING.md`, the evidence files, and the pinned repository checkouts to trace callers and resolve all 217 items (`12` true positives, `205` false positives, `0` unsure). Both `ai_unanimous` (unadjudicated) and `with_adjudication` views plus the full `security/adjudications.jsonl` with `file:line` citations are published together in `py-2026-12-r3-adjudicated`.

## 7. Correction: the security adjudication was not neutral (2026-12-12)

Section 6 says the Gemini adjudicators worked from the queue, the rubric, the evidence and the code. They also worked from a
prompt that fixed some answers in advance. It is now published as `security/adjudicator-prompt.txt`; the four shards got
the same text. Beyond the rubric, it said:

- First-party GitHub Actions on a tag (`actions/checkout@v4`) are `false_positive`. This covers the 11 findings in section 8,
  reported by both Skylos and Semgrep.
- A missing Dockerfile `USER` line is `false_positive`. This covers 2 findings, both reported only by Semgrep.
- `curl | bash` run as root is an example of `true_positive`. This matches `backend/Dockerfile:14` in `elliottdehn/open-jobs`,
  reported only by Skylos, and one of the 2 Skylos findings labeled real.

Three more things section 6 does not say:

- The prompt was written at 01:01 UTC, after the first scores were published at 00:42 UTC, in the session that had produced them.
- The plan sends disagreements to the maintainer, not to a third AI. `precision.md` called this step "human adjudication";
  that wording is fixed.
- The adjudicators read the full repositories. Codex and Claude saw only the evidence files.

The adjudicators' session logs show no access to tool names, scores or the other labelers' files, and no later instructions.

**Status.** The security results of this round, including H3, are under review until the 217 items are decided again
from a neutral prompt. The published labels and numbers stay in place until then. Dead-code results do not use these labels
and are not affected.

## 8. Unpinned GitHub Actions: results shown each way (2026-12-12)

The rubric does not say whether `uses: owner/action@v4`, a tag that can be moved instead of a fixed commit, is a real
weakness. Codex called 11 of these 11 findings real and Claude 0. Round 2's single labeler (OpenAI) called all 6 of its own real.
No label is changed to match either side. The items are picked by the rule that reported them (Skylos `SKY-D292`, Semgrep
`github-actions-mutable-action-tag`), never by label, by `groundtruth/action_tag_view.py`:

| Tool | Such findings | As published | Left out | All counted as real |
|---|---:|---:|---:|---:|
| semgrep | 11 | 6/147 | 6/136 | 17/147 |
| skylos | 11 | 2/127 | 2/116 | 13/127 |

The next round's plan has to settle this in the rubric before its draw.

## 9. Skylos findings marked "Review (not listed, not blocking)" (2026-12-12)

28 of the Skylos findings counted here carry that mark in Skylos's own JSON, inside its security list. The run counts everything
in that list, so they stay counted. 1 was labeled real. Without them Skylos would be 1/99 instead of 2/127.

## 10. The labelers loaded the maintainer's notes (2026-12-14)

Both labelers ran as command-line programs under the maintainer's login, and each loaded the maintainer's personal instruction file.
Those files name Skylos and point to a private development log. They hold no findings, labels or results, and they tell blind
labelers not to open the log. The prompt told both to run no commands and read no files. Claude had no tools; Codex still had a read-only
shell, and whether it was used was not recorded. The evidence given to the labelers never said which tool reported an item, and no published reason mentions Skylos.

The labels and scores stay as published. From the next round on, Claude runs with `--setting-sources ""`, and Codex with an empty
`CODEX_HOME` that holds the login only, its shell and web search off.
