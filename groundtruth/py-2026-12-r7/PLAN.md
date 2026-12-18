# py-2026-12-r7: plan, fixed before the draw

Blind dead-code evaluation of **Skylos 5.13.0** on **12 fresh Python repositories**. The release `py-2026-12-r7-plan` fixes
everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after seeing them.
[`plan.json`](plan.json) is the machine-readable version and wins if the two disagree.

## Draw

- Population: Python repositories on GitHub with at least 200 stars, created since 2026-06-10, at most
  50 MB, not a fork or archived, with 150 to 600 definitions.
- Excluded: the 493 repositories named in the Skylos 5.13.0 source, and every repository used in earlier rounds or in development.
- If fewer than 12 repositories qualify, the round keeps every one that does. Nobody chooses among them.
- Skylos 5.13.0 was frozen before the draw: wheel `skylos-5.13.0-py3-none-macosx_12_0_arm64.whl`, sha256 `91df1e3e2a3bd9cd4690a43e26549cf6efe5f59cd27c44ed3e4e14b9dc69c340`.

## Labels

- Three AIs from three companies label the definitions: Anthropic Claude, OpenAI Codex and Google Gemini. Each works on its own, before
  any tool runs, and none sees the others' answers or the maintainer's notes. The rules are in `labeling/LABELING.md`.
- Claude labels every definition, and one more AI labels it too: Codex for about 40% of the definitions and Gemini for the rest, picked by
  the hash of the definition's id. An AI with nothing left to do takes over some of the other's share.
- If both say `alive`, that is final. As soon as one says anything else (`dead`, `test_only`, `unsure` or no valid answer), all three AIs
  label it. If all three give the same label, it is final. A `dead` label always needs all three AIs or the judge.
- If the three do not agree, a judge decides: a fresh Claude session per definition, with no tools and no notes. It sees the code, the rules and the three
  opinions without names. A definition the judge cannot settle stays open and is not counted.
- Only `dead` and `alive` count. Code that only tests use (`test_only`) is left out for every tool, and its number is published.
- All labels, opinions and the judge's reasons are locked in a GitHub release before any tool runs on these repositories.

## What counts

- **Precision:** of the definitions a tool reports as unused, how many are dead. **Recall:** of the dead ones, how many it reports.
- Functions, methods and classes are one headline and imports are another, because they are different questions.
- A tool that fails on a repository counts as reporting nothing there, and the failure is shown.
- Shown next to the headline: the score with only the definitions the AIs settled themselves, without the judge.
- Shown next to the headline: the imports without those that repeat another import of the same name, and the functions, methods and
  classes without those named in the repository's own docs. Both lists are made from the source code and locked with the labels.

## What changes from the last dead-code round

- **Skylos 5.13.0 instead of 5.12.2.** It was on PyPI before the draw, and the same wheel is scored.
- **12 repositories, planned from the start.** The last round drew 24 and kept the first 12 while labeling (its DEVIATIONS.md, entry 2).
- **Two "alive" votes are final from the start.** The last round moved to this rule while labeling (its DEVIATIONS.md, entry 1). The price is that a few dead definitions per thousand may stay labeled `alive`,
  which is the same for every tool.
- **The search for uses of a name also looks in folders named `build`, `dist`, `target` and `coverage`.** Such folders can hold real code,
  such as a Go package named `build`, and until now a use there was hidden from the labelers. Those lines are marked `[out]` and come after
  all others, so the rest of the evidence stays as it was. Definitions inside these folders are still not labeled.
- **Skylos runs in one process (`SKYLOS_JOBS=1`).** This computer cannot start worker processes until it is restarted. The last rounds
  ran the same way after a first run failed (`py-2026-12-r6`, DEVIATIONS.md entry 3), and Skylos gave the same findings with and without
  the setting.

## Tools, all with default settings

- Skylos 5.13.0
- vulture 2.16
- ruff_dead ruff 0.17.7
- deadcode 2.7.0
- dead 2.1.0
- pylint_dead pylint 4.2.0 (astroid 4.4.1)

## Claims tested (two-sided, Holm-corrected, alpha = 0.05)

- **H1:** Skylos makes fewer mistakes than Vulture on functions, methods and classes (exact McNemar on items where exactly one tool is right)
- **H2:** Skylos makes fewer mistakes than Ruff F401 on imports (exact McNemar on items where exactly one tool is right)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.

Nothing here changes after `py-2026-12-r7-plan` is locked; any deviation goes into `DEVIATIONS.md`. The repository is public while the
round runs. The labelers see only the code of the drawn repositories and have no web access. GitHub records when each release
was locked, and a locked release cannot be changed, only deleted.
