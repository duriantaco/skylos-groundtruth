# Methodology

This benchmark compares a frozen PyPI release of Skylos with other free tools on code that release could not
have been tuned on. It reports security and dead code separately, and it publishes every input, every raw
scanner output and every score as signed GitHub releases that cannot be edited after publication.

The Skylos author maintains this repository. Everything below is designed so you do not have to trust that.

## What "blind" means

The cutoff is the moment the last file of `skylos==<version>` was uploaded to PyPI. Every case in the two
scored tracks appeared publicly after that moment, so the release cannot have seen it.

| Track | Source | Scanned at | Question it answers |
|---|---|---|---|
| Security CVEs | Reviewed GitHub advisories (pip, npm, Go) published after the cutoff, with an in-scope CWE and a fix commit on GitHub | The parent of the fix commit | Does the tool flag the vulnerable lines, with a rule for that kind of weakness? |
| Dead-code PRs | Merged PRs titled "remove unused", "delete unused", "dead code" or "unused code", merged after the cutoff in repos with 50+ stars | The parent commit of the PR | Does the tool flag the functions, classes, files and imports the maintainers deleted? |
| Sampled repos | A seeded random draw from a recorded GitHub search (repos created in the 180 days before the cutoff, 200+ stars) | Default-branch head at collection time | How many alerts, how fast, how many timeouts, and (with labels) how precise? |

The sampled repos already existed before the release, so that track is **contamination-checked, not provably
blind**. The page says so next to it.

### What is excluded, and why

Every exclusion is written into the batch's `manifest.json` with a reason, so you can audit what was left out.

- **Advisories credited to the Skylos team** (`credited_to_excluded_login`). If we reported it, we knew about it.
- **PRs written by bots** (`bot_authored`) and **PRs whose title or body names a dead-code or lint tool**
  (`tool_assisted`, for example "found by knip" or "ruff F401 cleanup"). Such a PR's ground truth is that
  tool's output, which would hand the named tool a free win.
- **PRs that are not mostly deletions**, touch too many or too few files, or are in forks or archived repos.
- **Sampled repos named anywhere in the Skylos source tree at the release tag.** `contamination.py` lists every
  `github.com/owner/repo` and JSON `"repo"` field in the tagged source. The list is published with each batch.
- For the two post-release tracks, repos in that list are **kept but flagged**, and the page shows a second
  column for "repos Skylos never mentions". Dropping them would quietly remove popular projects, while keeping
  them unflagged would hide a possible advantage.

If the GitHub API rate-limits or fails mid-collection, the batch **aborts** instead of recording the missing
items as exclusions. A batch never silently shrinks.

## Batches and the ledger

Advisories and cleanup PRs arrive over time, so a release is measured in weekly batches. Each batch:

1. downloads and verifies every earlier batch's `manifest.json` for the same release, and refuses to run if any
   fails verification;
2. skips every advisory and PR an earlier batch already judged, so the batches partition the stream;
3. records the SHA-256 of every earlier manifest it built on.

The site merges all verified batches of a release into one ledger. If a batch is missing from the chain (for
example a release was deleted), the page shows a red chain warning instead of the totals quietly changing.

On release day the post-release tracks are empty, and that is expected. They fill up over the following weeks.

## Tools and settings

All tools run with their default or recommended configuration, the same 600 s timeout and the same machine.
Exact commands and versions are in each batch's `run_results.json`.

| Category | Tool | Configuration |
|---|---|---|
| Security | Skylos | `--danger --secrets --no-dead-code` |
| Security | Semgrep | `p/default` and, separately, `p/security-audit` (OSS engine) |
| Security | CodeQL | `security-extended` suites, Python and JS/TS with `--build-mode=none` |
| Security | Bandit | defaults (Python) |
| Security | Ruff | `--select S` (Python) |
| Security | dlint | `flake8 --select=DUO --isolated` (Python; from py-2026-12-r2) |
| Security | gosec | `-no-fail -fmt=json ./...` (Go) |
| Dead code | Skylos | defaults (confidence 60) |
| Dead code | Vulture | `--min-confidence 60` (Python) |
| Dead code | Ruff | F401 and F841 only (Python) |
| Dead code | deadcode | `deadcode . --no-color` (Python; from py-2026-12-r2) |
| Dead code | dead | `dead` over git-tracked files, no imports (Python; from py-2026-12-r2) |
| Dead code | pylint | W0611 unused imports only, empty rcfile, so `__init__.py` imports are skipped (Python; from py-2026-12-r2) |
| Dead code | Knip | defaults (TS/JS) |
| Dead code | deadcode | `golang.org/x/tools/cmd/deadcode -json ./...`, run in every directory with a `go.mod` (Go) |

**CodeQL does not run on Go.** CodeQL's Go extractor needs to build the project, and this harness never builds
or installs untrusted code. GitHub's docs list Go under autobuild and manual build modes only:
[build options for compiled languages](https://docs.github.com/en/code-security/reference/code-scanning/codeql/build-options-for-compiled-languages).

Scanners run with tokens and secrets removed from their environment, no target repository's dependencies are installed (except
`go mod download` for Go module resolution), and git hooks, symlinks and submodules are disabled during clones.

## Scoring

- **Every rate is intention-to-treat.** A timeout or crash counts as a miss. The denominator is every case for
  that language, not just the runs that finished.
- **Every rate carries a 95% Wilson interval.** With small counts the intervals are wide; read them.
- **Security:** a case counts as caught only when a finding lands on the vulnerable lines (within 5 lines) **and** the
  rule maps to the same weakness family as the advisory's CWE. An unrelated rule on the same lines is reported
  in its own column ("any rule at lines") and earns no credit.
- **Dead code:** removed functions, classes and files are scored separately from removed imports, because import
  linters find imports easily and would otherwise dominate.
- **Comparisons are per language.** A tool that does not support a language is left out of that table, never scored as zero.
- **Paired counts:** for each other tool, how many cases both caught, only Skylos caught, only the other tool
  caught, and neither caught.
- **Losses are listed.** The page has a "where another tool beat Skylos" list with links to every such case.

## Precision (blind labels)

Recall without precision rewards noisy tools, so the sampled-repo findings are labeled blind:

1. `labeling/make_packet.py` draws up to 25 distinct findings per (category, language, tool), seeded with the
   batch manifest hash, which was fixed before any scanner ran.
2. Labelers see the code location, the evidence and a neutral claim. They never see which tool flagged it,
   the rule ID or the message. The key mapping items to tools is sealed, and its hash is timestamped in a public
   transparency log before labeling starts.
3. Two AI labelers from different vendors label every item independently, using the rubric in
   `labeling/LABELING.md`.
4. The maintainer decides only the disagreements, and each decision carries a written note. All decisions are
   published.
5. The page shows two precision figures: **AI-unanimous**, which has no human input, and **with adjudication**.

A tool's precision uses only items drawn from its own sample.

A batch can instead be labeled by **one AI labeler**, run outside Actions with the maintainer's API key. Then:

- The sample commitment is committed to `commitments/` before labeling, and the labels and the exact evidence the
  labeler saw are committed to `local-labels/<batch>/` before any human file. The finalize workflow refuses the
  batch if that order is broken, if the labels file ever changed, or if any label's packet or evidence hash does
  not match.
- A human never changes a label the AI gave. The maintainer only decides items the AI marked `unsure` or answered
  invalidly, each with a note.
- The maintainer also labels a seeded audit sample (5 items per category and language) without seeing the AI's
  answer or the tool. The page shows how often the two agree on the items the maintainer could decide, and how many the maintainer marked unsure. Audit labels never replace AI labels.
- The page names this mode in the precision column headers. Two-vendor labeling in Actions remains the stronger
  design; this mode exists so a batch can be labeled with one API key.

## Statistics (ground-truth rounds)

`groundtruth/significance.py` runs after each ground-truth round is scored, and its output is published with the
results. It asks whether each Skylos-versus-tool difference is more than chance.

- **Dead code: exact McNemar.** Both tools are judged on the same labeled definitions. Only the definitions where
  exactly one of the two is right count, and the test asks how likely a split at least that lopsided is if each
  were a coin flip.
- **Security precision: Fisher's exact test** on each tool's true and false positives. It is approximate, because
  several tools can flag the same location.
- **Repo-level check: exact sign-flip test** on the per-repository differences, because definitions in one
  repository are not independent. With k repositories that differ, the smallest possible p is 2 / 2^k.
- **Holm correction.** All p-values are two-sided. Without a plan, every comparison is exploratory and they are
  corrected as one family. With `--plan <round>/plan.json`, the plan's primary claims are their own family and
  everything else is a separate secondary family. A primary claim holds only if both its corrected item-level p and
  its corrected repo-level p are below 0.05. The mapping from claim ids to comparisons is `PRIMARY_COMPARISONS`, and
  the script refuses a plan whose claims do not name the mapped tools.

```bash
python3 groundtruth/significance.py --run-results <round>/results/run_results.json \
  --packet <round>/labeling/packet.jsonl --final <round>/labeling/merged/final_labels.jsonl \
  --security-precision <round>/security/precision.json --security-key <round>/security/key.json \
  --security-final <round>/security/merged/final_labels.jsonl --security-packet <round>/security/packet.jsonl \
  [--plan <round>/plan.json] --out-json <round>/significance.json --out-md <round>/significance.md
```

## Known limits

- Advisory line ranges come from the fix diff. The vulnerable lines are the deleted or modified lines, which
  sometimes include refactoring noise.
- Advisories cluster: one project often publishes several at once (for example four SSRF and path-traversal
  advisories from the same repository in one week). Each advisory is its own case, so intervals are somewhat
  narrower than they would be for independent cases. The per-case list shows the repository of every case.
- One commit sometimes fixes several advisories. Each advisory's vulnerable lines are then the whole commit's
  changes, and the rule must still match that advisory's own weakness. Such cases list each other in
  `shares_fix_commit_with`.
- Cleanup PRs sometimes delete code that was still referenced elsewhere and fix those references in the same
  PR. Such "dead" code was not dead at the parent commit, and every tool misses it equally.
- The sampled-repo population is the top 1,000 search results by stars when GitHub's 1,000-result cap is hit.
  The manifest records the full list and whether it was truncated.
- Competitor versions float to the latest release at run time and are recorded. Skylos is pinned to the frozen
  release.
- Semgrep's registry rules are licensed separately from the engine. This benchmark only runs them; it does not
  redistribute them.
- AI labels can be wrong. The agreement rate and Cohen's kappa are published per language. The labels themselves
  are locked by hash and shared on request.

## Changes to the harness

Every batch records the harness commit it ran with. Changing scoring rules never rewrites old batches: a
re-score is a new release that points at the same raw outputs, and the page shows which harness commits
produced the numbers. Collection rules only change between Skylos releases, with one exception: a bug fix that
applies to every tool equally can land mid-release. It is listed below with the last batch it did not cover, and
those earlier batches stay as published.

| Fixed after | What was wrong | Effect on that batch |
|---|---|---|
| harness `3d2e26d` (`bench-v5.10.1-2026-12-05-47580751583-1`) | Locals declared inside a removed function, and TS/JS `const`/`let`/`var` inside function bodies, counted as separate removed definitions. Now only the outermost removed definition counts. | Larger denominators for every tool, e.g. 10 instead of 6 for jasy-pdf/jasy#155. No tool's hit count changes. |
| harness `3d2e26d` (`bench-v5.10.1-2026-12-05-47580751583-1`) | `deadcode` ran only at the repository root, so it failed on repos whose `go.mod` is in a subdirectory. Now it runs once per Go module and merges the results. | `deadcode` errored on 2 of 5 sampled Go repos. |

## Disputes

If you think a case is mislabeled, a tool was misconfigured, or a number is wrong, open an issue with the
release tag and case ID. Corrections ship as new releases; nothing published is edited in place.
