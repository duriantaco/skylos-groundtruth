# go-2026-12-r4: plan, fixed before the draw

Blind dead-code evaluation of **Skylos 5.12.2** on **8 fresh Go repositories**. The release `go-2026-12-r4-plan` fixes
everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after seeing them.
[`plan.json`](plan.json) is the machine-readable version and wins if the two disagree.

## Draw

- Population: Go repositories on GitHub with at least 50 stars, created since 2026-06-10, at most
  50 MB, not a fork or archived, with 150 to 400 definitions.
- Excluded: the 492 repositories named in the Skylos 5.12.2 source, and every repository used in earlier rounds or in development.
- If fewer than 8 repositories qualify, the round keeps every one that does. Nobody chooses among them.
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
- The headline covers functions, methods and types.
- A tool that fails on a repository counts as reporting nothing there, and the failure is shown.
- Shown next to the headline: the score with only the definitions on which all three AIs agree, without the judge.

## What changes from the last dead-code round

- **Dead code only.** Security findings are not labeled or scored in this round.
- **Three labelers instead of two, and a judge.** Gemini is new. Definitions the labelers split on are decided by the judge instead of staying open. The maintainer asked for this before the draw.
- **8 repositories instead of 6.** The repository-by-repository test needs more than a few to show anything.
- **At least 50 stars instead of 100.** The earlier rounds used up most Go repositories above the old limit. The other limits stay the same.
- **The scored tool is the frozen tool.** Skylos 5.12.2 was on PyPI before the draw, and the same wheel is scored.

## Tools, all with default settings

- Skylos 5.12.2
- go_deadcode golang.org/x/tools/cmd/deadcode v0.54.0 (go1.27.4)

## Claims tested (two-sided, Holm-corrected, alpha = 0.05)

- **H_GO1:** Skylos makes fewer mistakes than go deadcode on definitions (exact McNemar on items where exactly one tool is right)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.

Nothing here changes after `go-2026-12-r4-plan` is locked; any deviation goes into `DEVIATIONS.md`. The repository is public while the
round runs. The labelers see only the code of the drawn repositories and have no web access. GitHub records when each release
was locked, and a locked release cannot be changed, only deleted.
