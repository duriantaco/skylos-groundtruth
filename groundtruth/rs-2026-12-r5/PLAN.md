# rs-2026-12-r5: plan, fixed before the draw

Blind dead-code evaluation of **Skylos 5.13.0** on **4 fresh Rust repositories**. The release `rs-2026-12-r5-plan` fixes
everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after seeing them.
[`plan.json`](plan.json) is the machine-readable version and wins if the two disagree.

## Draw

- Population: Rust repositories on GitHub with at least 30 stars, created since 2026-09-01, at most
  50 MB, not a fork or archived, with 150 to 400 definitions.
- Excluded: the 493 repositories named in the Skylos 5.13.0 source, and every repository used in earlier rounds or in development.
- If fewer than 4 repositories qualify, the round keeps every one that does. Nobody chooses among them.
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
- The headline covers functions, methods, types and exports. Imports are shown apart.
- A tool that fails on a repository counts as reporting nothing there, and the failure is shown.
- Shown next to the headline: the score with only the definitions the AIs settled themselves, without the judge.

## What changes from the last dead-code round

- **Skylos 5.13.0 instead of 5.12.2.** It was on PyPI before the draw, and the same wheel is scored.
- **Created since 2026-09-01 and at least 30 stars, instead of since 2026-06-10 and at least 100 stars.** GitHub's search returns at most
  1,000 repositories, sorted by stars. The last draw checked all 1,000 and only 4 had 150 to 400 definitions, so the old limits would show
  the same repositories again. The new limits give a population with repositories the last draw never saw. A repository it checked and
  rejected is rejected again by the same definition limits, and used ones stay excluded. If fewer than 4 qualify, the round keeps every one
  that does.
- **4 repositories, as many as the last round had.** The last round planned 8, but only 4 qualified.
- **Two "alive" votes are final from the start.** The last round moved to this rule while labeling (its DEVIATIONS.md, entry 3). The price is that a few dead definitions per thousand may stay labeled `alive`,
  which is the same for every tool.
- **The search for uses of a name also looks in folders named `build`, `dist`, `target` and `coverage`.** Such folders can hold real code,
  such as a Go package named `build`, and until now a use there was hidden from the labelers. Those lines are marked `[out]` and come after
  all others, so the rest of the evidence stays as it was. Definitions inside these folders are still not labeled.
- **Skylos runs in one process (`SKYLOS_JOBS=1`).** This computer cannot start worker processes until it is restarted. The last rounds
  ran the same way after a first run failed (`py-2026-12-r6`, DEVIATIONS.md entry 3), and Skylos gave the same findings with and without
  the setting.

## Tools, all with default settings

- Skylos 5.13.0
- No other tool: `cargo clippy` would run the build code of the drawn repositories, and this benchmark never runs their code.

## Claims tested (two-sided, Holm-corrected, alpha = 0.05)

None. No other tool in this benchmark finds unused Rust code, so the round only describes Skylos.

Nothing here changes after `rs-2026-12-r5-plan` is locked; any deviation goes into `DEVIATIONS.md`. The repository is public while the
round runs. The labelers see only the code of the drawn repositories and have no web access. GitHub records when each release
was locked, and a locked release cannot be changed, only deleted.
