# py-2026-12-r6: plan, fixed before the draw

Blind dead-code evaluation of **Skylos 5.12.2** on **24 fresh Python repositories**. The release `py-2026-12-r6-plan` fixes
everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after seeing them.
[`plan.json`](plan.json) is the machine-readable version and wins if the two disagree.

## Draw

- Population: Python repositories on GitHub with at least 200 stars, created since 2026-06-10, at most
  50 MB, not a fork or archived, with 150 to 600 definitions.
- Excluded: the 492 repositories named in the Skylos 5.12.2 source, and every repository used in earlier rounds or in development.
- If fewer than 24 repositories qualify, the round keeps every one that does. Nobody chooses among them.
- Skylos 5.12.2 was frozen before the draw: wheel `skylos-5.12.2-py3-none-macosx_12_0_arm64.whl`, sha256 `4dd82290a53a7b312a2e3f60c06aeee224d454888e71406f7e7e05452ba3e1e0`.

## Labels

- Every definition is labeled by three AIs from three companies: Anthropic Claude, OpenAI Codex and Google Gemini. Each works on its own,
  before any tool runs, and none sees the others' answers or the maintainer's notes. The rules are in `labeling/LABELING.md`.
- If all three give the same label, it is final.
- If they do not, a judge decides: a fresh Claude session per definition, with no tools and no notes. It sees the code, the rules and the three
  opinions without names. A definition the judge cannot settle stays open and is not counted.
- Only `dead` and `alive` count. Code that only tests use (`test_only`) is left out for every tool, and its number is published.
- All labels, opinions and the judge's reasons are locked in a GitHub release before any tool runs on these repositories.

## What counts

- **Precision:** of the definitions a tool reports as unused, how many are dead. **Recall:** of the dead ones, how many it reports.
- Functions, methods and classes are one headline and imports are another, because they are different questions.
- A tool that fails on a repository counts as reporting nothing there, and the failure is shown.
- Shown next to the headline: the score with only the definitions on which all three AIs agree, without the judge.
- Shown next to the headline: the imports without those that repeat another import of the same name, and the functions, methods and
  classes without those named in the repository's own docs. Both lists are made from the source code and locked with the labels.

## What changes from the last dead-code round

- **Dead code only.** Security findings are not labeled or scored in this round.
- **Three labelers instead of two, and a judge.** Gemini is new. Definitions the labelers split on are decided by the judge instead of staying open. The maintainer asked for this before the draw.
- **24 repositories instead of 8.** The repository-by-repository test needs more than a few to show anything.
- **The scored tool is the frozen tool.** Skylos 5.12.2 was on PyPI before the draw, and the same wheel is scored.

## Tools, all with default settings

- Skylos 5.12.2
- vulture 2.16
- ruff_dead ruff 0.17.7
- deadcode 2.7.0
- dead 2.1.0
- pylint_dead pylint 4.2.0 (astroid 4.4.1)

## Claims tested (two-sided, Holm-corrected, alpha = 0.05)

- **H1:** Skylos makes fewer mistakes than Vulture on functions, methods and classes (exact McNemar on items where exactly one tool is right)
- **H2:** Skylos makes fewer mistakes than Ruff F401 on imports (exact McNemar on items where exactly one tool is right)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.

Nothing here changes after `py-2026-12-r6-plan` is locked; any deviation goes into `DEVIATIONS.md`. The repository is public while the
round runs. The labelers see only the code of the drawn repositories and have no web access. GitHub records when each release
was locked, and a locked release cannot be changed, only deleted.
