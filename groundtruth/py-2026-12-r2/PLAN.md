# py-2026-12-r2: plan, fixed before the draw

Round 1 (`py-2026-12`) had three repositories, too few to tell a real difference from luck. This round adds
five more repositories as a **pilot**. Its results size the confirmatory round, which gets its own plan before
its own draw. Everything below is fixed by the release `py-2026-12-r2-plan`. The seed of the draw is the SHA of
the commit that release points at, so the repositories cannot be picked after seeing them.

The machine-readable version is [`plan.json`](plan.json). If the two ever disagree, `plan.json` wins.

## What stays the same as round 1

- Same population: GitHub's 1,000 most-starred Python repositories created since 2026-06-10, at most 50 MB,
  with 150–600 definitions.
- Same exclusions, plus round 1's three repositories.
- The same labeling rules, AI labeler and settings. Every function, method, class and import is labeled before any
  tool runs.
- Skylos 5.11.0, the same wheel, even if a newer release appears meanwhile.

## What changes

- **More competitors.**
  - Dead code: `deadcode`, `dead` and pylint W0611 are added to Vulture and Ruff F401.
  - Security: dlint is added to Semgrep, CodeQL, Bandit and Ruff.
  - Every tool runs with its defaults.
- **The audit checks dead labels too.** Up to 15 items the AI labeled dead and 15 it labeled alive. Round 1's
  audit drew only alive labels.
- **Tests fixed in advance.** Three primary claims, two-sided, Holm-corrected:
  - **H1:** on functions, methods and classes, Skylos makes fewer mistakes than Vulture.
  - **H2:** on imports, Skylos makes fewer mistakes than Ruff F401.
  - **H3:** Skylos's security precision differs from Semgrep `p/default`'s.

  Dead code uses an exact McNemar test on the definitions where exactly one tool is right. Security uses Fisher's
  exact test. All other comparisons are secondary and descriptive.
- **A repo-level check.** A claim holds only if it also wins repository by repository: an exact sign-flip test on
  the per-repository differences.

## What this round can and cannot show

- **It cannot confirm a claim.** With five repositories, the smallest possible repo-level p is 0.0625, above 0.05.
- **It can contradict a claim.**
- **It sizes the confirmatory round:** how many repositories are needed for each claim, based on the differences
  seen here.

Nothing here changes after the plan is published. Any deviation will be listed in `DEVIATIONS.md` next to the
results.
