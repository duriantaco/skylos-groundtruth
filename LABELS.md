# The labels are private

Since 20 December 2026 every label of this benchmark is private. Only the labels' hashes are published.

## What stays private

Any file that holds a verdict per definition or claim:

- `labels-*.jsonl`: each AI labeler's labels
- everything under `merged/`: the merged labels and the queue of claims the labelers split on
- `adjudications.jsonl`, `judge-log.jsonl`, `judge-retried.jsonl`: the decisions of a judge or a third AI
- `audits.jsonl`: the maintainer's blind audit

## What stays public

The plans, the drawn repositories and their commits, every definition and claim that was labeled, the evidence the
labelers saw, every tool's output, the answer keys, the scores, the significance tests and the labels' hashes.

## How to get the labels

Open an issue in this repository and name the rounds you want. The maintainer shares them on request.

## How to check a copy

Every label file has a published sha256. It is in the round's `WITHHELD*.json` files, and for the releases made before
20 December 2026 in [`site/releases.json`](site/releases.json), which lists every file of every release with its hash.

```bash
shasum -a 256 labels-codex.jsonl     # must equal the published hash
```

A copy that matches is exactly the file that was locked before any score was made.

## What changed on 20 December 2026

- The repository that held the labels, with its full history and its 108 locked releases, is private now. This
  repository starts a new history with the same files, without the labels.
- The releases made before that date can no longer be checked from outside. Their tags, times and file hashes stay in
  `site/releases.json`, and the page marks them private. Copies made before that date still exist.
- Eight notes on the page and two passages in `DEVIATIONS.md` named single labeled findings. They now give the counts
  only. No number changed. The passages are in `py-2026-12-r2` (section 3) and `py-2026-12-r3` (the adjudicator prompt).
- Six rounds were in progress: `py-2026-12-r8`, `ts-2026-12-r6`, `js-2026-12-r1`, `go-2026-12-r6`, `rs-2026-12-r6`
  and `tf-2026-12-r1`. Their published `WITHHELD` files say the files will be published once the release has been
  scored. Everything but the labels will be. The labels keep the hashes already published.
