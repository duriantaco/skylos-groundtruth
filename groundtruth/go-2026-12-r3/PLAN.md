# go-2026-12-r3: plan, fixed before the draw

Blind security evaluation of **Skylos 5.12.2** on **10 fresh Go repositories**. The release `go-2026-12-r3-plan` fixes
everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after seeing them.
[`plan.json`](plan.json) is the machine-readable version and wins if the two disagree.

## Draw

- Population: Go repositories on GitHub with at least 100 stars, created since 2026-06-10, at most
  50 MB, not a fork or archived, with 150 to 400 definitions.
- Excluded: the 492 repositories named in the Skylos 5.12.2 source, and every repository used in earlier rounds or in development.
- Skylos 5.12.2 was frozen before the draw: wheel `skylos-5.12.2-py3-none-macosx_12_0_arm64.whl`, sha256 `4dd82290a53a7b312a2e3f60c06aeee224d454888e71406f7e7e05452ba3e1e0`.

## Labels

- Every finding of every tool goes into one packet without tool names. The packet and the hash of the sealed key, which says
  who reported what, are locked in a GitHub release before labeling starts.
- OpenAI Codex and Anthropic Claude label each finding on their own. Neither sees tool names or the maintainer's notes.
- The hashes of both label files are locked in a GitHub release before anything is scored.
- A finding on which the two differ or are unsure goes to the maintainer, without tool names. Until it is decided it is not
  counted, and the number of open findings is shown next to the score.

## What counts

- **Headline: listed findings only, without action-tag findings.** A finding counts when the tool lists it in its own default
  output. Skylos keeps some findings apart as review items; those are labeled too, but they are not in the headline.
- The score with every finding counted, review items included, is shown next to the headline, and so are the scores with
  the action-tag findings (GitHub Actions used by tag: Skylos `SKY-D292`, Semgrep `github-actions-mutable-action-tag`).
- Only places that a tool flagged are labeled. This measures how many findings are real. It does not measure what tools miss.

## What changes from the last round

- **Security only.** Dead code is not labeled or scored in this round.
- **Listed findings only.** Earlier rounds also counted the Skylos review items in the headline.
- **10 repositories instead of 6.** More repositories make the repository-by-repository test meaningful and leave less weight
  on any single project.
- **The scored tool is the frozen tool.** Skylos 5.12.2 was on PyPI before the draw, and the same wheel is scored.

## Tools, all with default settings

- Skylos 5.12.2
- gosec v2.30.0
- semgrep 1.189.0 p/default
- semgrep_audit 1.189.0 p/security-audit

## Claims tested (two-sided, Holm-corrected, alpha = 0.05)

- **H_GO2:** Skylos security precision differs from gosec (Fisher exact on true/false positives)
- **H3:** Skylos security precision differs from Semgrep p/default (Fisher exact on true/false positives)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.
Nothing here changes after `go-2026-12-r3-plan` is locked; any deviation goes into `DEVIATIONS.md`. The repository is private while
the round runs. GitHub records when each release was locked, and a locked release cannot be changed, only deleted.
