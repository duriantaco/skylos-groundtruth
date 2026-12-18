# py-2026-12-r8: plan, fixed before the draw

Round 7 of the Skylos ground truth: dead code and security of **the next Skylos release** on **14 fresh Python repositories**.
The release `py-2026-12-r8-plan` fixes everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after
seeing them. [`plan.json`](plan.json) is the machine readable version and wins if the two disagree.

## Draw

- Population: Python repositories on GitHub with at least 200 stars, created since 2026-06-10, at most
  50 MB, not a fork or archived, with 150 to 600 definitions.
- Excluded: the 493 repositories named in the Skylos source at commit 5cc99229, and every repository used in earlier rounds or in
  development. That includes the repositories drawn for the earlier round 7 (py-2026-12-r7, ts-2026-12-r5, go-2026-12-r5 and rs-2026-12-r5), which is not used.
- If fewer than 14 repositories qualify, the round keeps every one that does. Nobody chooses among them.

## Which Skylos is scored

- The scored tool is the next Skylos release on PyPI after 5.13.0. It does not exist yet when this plan is locked. It runs from its PyPI wheel,
  and the wheel's name and sha256 are recorded next to its results.
- So that this release is still built without anyone knowing the repositories, their names, the labels and all tool output stay private
  until the release is frozen. Before every step, the sha256 of each file of that step is locked in a GitHub release. The files themselves
  are published once the release has been scored, and anyone can check them against the hashes locked earlier.
- Skylos main at commit `5cc99229` (5.13.0 plus Terraform rules) was frozen before the draw. It runs with the other tools, so its findings
  are labeled too, and it is shown next to the release as the code frozen before the draw.
- Skylos runs in one process (`SKYLOS_JOBS=1`), because this computer cannot start worker processes until it is restarted. Its findings do
  not change with this setting.

## Dead code labels, before any tool runs

- Claude labels every definition. A second AI labels it too: Codex for about 40% of the definitions and Gemini for the rest, picked by
  the hash of the definition's id. An AI with nothing left to do takes over some of the other's share.
- If both say `alive`, that is final. As soon as one says anything else (`dead`, `test_only`, `unsure` or no valid answer), all three AIs
  label it. If all three give the same label, it is final.
- If they do not agree, a judge decides: a fresh Claude session per definition, with no tools and no notes. It sees the code, the rules and
  the three opinions without names. A definition the judge cannot settle stays open and is not counted.
- Only `dead` and `alive` count. Code that only tests use (`test_only`) is left out for every tool, and its number is published.
- The rules are in `labeling/LABELING.md`. The labelers see only the code of the drawn repositories and have no web access.

## Security labels, after every tool has run

- Every tool runs on the same commits once the hashes of the dead code labels are locked. Every finding of every tool goes into one packet
  without tool names. The sealed key that says who reported what is locked by hash before labeling starts.
- Claude, Codex and Gemini each label every finding on their own, without tool names and without the maintainer's notes. If all three give
  the same label, it is final. If not, the same judge decides. A finding the judge cannot settle stays open, is not counted, and the number
  of open findings is shown next to the score.
- Findings of the scored release that are not in the packet yet are labeled the same way, by the same three AIs and the judge, before
  the release is scored.

## What counts

- **Dead code.** Precision: of the definitions a tool reports as unused, how many are dead. Recall: of the dead ones, how many it reports.
  Functions, methods and classes are one headline and imports are another, because they are different questions.
- **Security.** Headline: findings a tool lists in its own default output, without action-tag findings (GitHub Actions used by tag:
  Skylos `SKY-D292`, Semgrep `github-actions-mutable-action-tag`). Skylos review items are labeled and shown apart. Shown next to it: every
  finding counted, and the action-tag findings. Only places a tool flagged are labeled, so this measures how many findings are real, not
  what tools miss.
- A tool that fails on a repository counts as reporting nothing there, and the failure is shown.
- Shown next to each headline: the score with only the labels on which the AIs agree, without the judge.
- Shown next to the headline: the imports without those that repeat another import of the same name, and the functions, methods and classes without those named in the repository's own docs. Both lists are made from the source code and locked with the labels.

## What changes from the last rounds

- **The earlier round 7 is not used.** It scored Skylos 5.13.0 (py-2026-12-r7, ts-2026-12-r5, go-2026-12-r5 and rs-2026-12-r5). The maintainer dropped 5.13.0 as a scored release. Its
  repositories stay excluded from every later draw, and its files stay as they are.
- **The scored release comes after the draw, and the names stay private until it is frozen.** Earlier rounds froze the scored code before
  the draw and published each step in full.
- **Dead code and security on the same repositories.** The last rounds did one or the other.
- **Security splits go to the judge, with three AIs labeling.** Earlier security rounds had two AIs and left splits to the maintainer.
- **Wider windows.** Python keeps 150 to 600 definitions.

## Tools, all with default settings

- Skylos next release on PyPI, and Skylos main at 5cc99229 frozen before the draw
- vulture 2.16 (dead code)
- ruff_dead ruff 0.17.7 (dead code)
- deadcode 2.7.0 (dead code)
- dead 2.1.0 (dead code)
- pylint_dead pylint 4.2.0 (astroid 4.4.1) (dead code)
- semgrep 1.189.0 p/default (security)
- semgrep_audit 1.189.0 p/security-audit (security)
- bandit 1.9.4 (security)
- ruff 0.17.7 S rules (security)
- dlint 0.17.0 under flake8 7.5.0 (security)
- codeql 2.27.6 (security)

## Claims tested (two sided, Holm corrected, alpha = 0.05)

- **H1:** Skylos makes fewer mistakes than Vulture on functions, methods and classes (exact McNemar on items where exactly one tool is right)
- **H2:** Skylos makes fewer mistakes than Ruff F401 on imports (exact McNemar on items where exactly one tool is right)
- **H3:** Skylos security precision differs from Semgrep p/default (Fisher exact on true/false positives)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.

Nothing here changes after `py-2026-12-r8-plan` is locked. Any deviation goes into `DEVIATIONS.md`. GitHub records when each release was locked, and a
locked release cannot be changed, only deleted.
