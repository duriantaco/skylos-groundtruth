# tf-2026-12-r1: plan, fixed before the draw

Round 7 of the Skylos ground truth, cloud part: security findings in Terraform of **the next Skylos release** on **12 fresh Terraform
repositories**. The release `tf-2026-12-r1-plan` fixes everything below. The draw seed is the SHA of the commit it points at, so nobody can
pick repositories after seeing them. [`plan.json`](plan.json) is the machine readable version and wins if the two disagree.

## Draw

- Population: repositories GitHub marks as HCL with at least 5 stars, created since 2026-06-10, at most 50 MB, not a fork or
  archived, with 30 to 800 top level Terraform blocks in their `.tf` files. Few Terraform repositories this young have many stars,
  which is why the star limit is low.
- Excluded: the 493 repositories named in the Skylos source at commit `5cc99229`, every repository used in earlier rounds or in
  development, and the Terraform repositories used to build and test this part of the harness.
- If fewer than 12 repositories qualify, the round keeps every one that does. Nobody chooses among them.

## Which Skylos is scored

- The scored tool is the next Skylos release on PyPI after 5.13.0, the same release as the code rounds of round 7. It runs from its
  PyPI wheel, and the wheel's name and sha256 are recorded next to its results.
- Repository names, labels and all tool output stay private until that release is frozen, so the release is built without knowing
  them. Before every step, the sha256 of each file of that step is locked in a GitHub release. The files are published once the
  release has been scored, and anyone can check them against the hashes locked earlier.
- Skylos main at commit `5cc99229` was frozen before the draw. It runs with the other tools, so its findings are labeled too, and it is
  shown next to the release as the code frozen before the draw.

## Labels

- Only findings in Terraform files count: `.tf`, `.tf.json`, `.tfvars`, `.tfvars.json`. Findings any tool makes in other files of these repositories (scripts,
  workflows, Dockerfiles) are dropped for every tool before the packet is made, and their number is recorded per tool.
- Every finding of every tool goes into one packet without tool names. A claim is about the Terraform block that holds the reported
  line, because tools print different lines of the same block for the same weakness. The kind of weakness comes from the first
  sentence of the finding's message, read by the same word rules for every tool, never from a rule id.
- The packet and the hash of the sealed key, which says who reported what, are locked before labeling starts.
- Claude, Codex and Gemini each label every claim on their own, without tool names and without the maintainer's notes. If all three
  give the same label, it is final. If not, a judge decides: a fresh Claude session per claim, with no tools and no notes, that sees
  the configuration, the rules and the three opinions without names. A claim the judge cannot settle stays open, is not counted, and
  the number of open claims is shown next to the score.
- The rules are in `labeling/LABELING-cloud.md`. A claim is judged on what this repository would deploy: values written in the
  block, provider defaults, values the repository gives its variables, and other blocks that change the same resource. Test, example
  and fixture configuration counts as a false alarm, like test code in the code rounds, except for real secrets.

## What counts

- **Headline:** findings a tool lists in its own default output, labeled real or false alarm, without the hardening families
  (customer managed keys, backups and versioning, tags and housekeeping) and without supply chain findings (modules or images
  referenced by a version range or movable tag). Those are labeled too and shown next to the headline, like the GitHub Actions tag
  findings of the code rounds.
- Also shown next to the headline: the score with only the labels on which the three AIs agree, without the judge.
- A tool that fails on a repository counts as reporting nothing there, and the failure is shown.
- Only places that a tool flagged are labeled. This measures how many findings are real. It does not measure what tools miss.

## What changes from the last rounds

- **This is the first cloud round.** Earlier rounds only covered code in Python, TypeScript, Go and Rust.
- **Checkov and Trivy are new tools.** Trivy runs without network and with an empty cache, so it reads only the checked out files,
  like every other tool, and uses the checks built into its binary.
- **The judge settles splits.** Earlier security rounds had two AIs and left splits to the maintainer.

## Tools, all with default settings

- Skylos next release on PyPI, and Skylos main at `5cc99229` frozen before the draw (`--danger --secrets --no-dead-code`)
- Checkov 3.4.15
- Trivy 0.77.0, checks built into the binary
- Semgrep 1.189.0 p/default
- Semgrep 1.189.0 p/security-audit

## Claims tested (two sided, Holm corrected, alpha = 0.05)

- **H_TF1:** Skylos security precision differs from Checkov (Fisher exact on true and false positives)
- **H_TF2:** Skylos security precision differs from Trivy (Fisher exact on true and false positives)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.

Nothing here changes after `tf-2026-12-r1-plan` is locked. Any deviation goes into `DEVIATIONS.md`. GitHub records when each release was locked,
and a locked release cannot be changed, only deleted.
