# Skylos ground-truth benchmark

Every function, method, class and import in three Python repositories is labeled `dead` or `alive` **before any
tool runs on them**. The labels' hashes are published, then Skylos 5.11.0, Vulture and Ruff run on the same commits and
are scored against them. The labels come from Python's parser and a blind labeler, never from a tool's output,
so the benchmark measures both how many of a tool's reports are right (precision) and how much real dead code it
finds (recall). Security findings from every tool are labeled blind afterwards and scored for precision.

**Status page:** https://duriantaco.github.io/skylos-groundtruth/

**The labels are private since 20 December 2026.** Only their hashes are published. See [LABELS.md](LABELS.md)
for how to ask for them and how to check a copy.

| Step | Where |
|---|---|
| Rules: draw, what is labeled, scoring | [`groundtruth/README.md`](groundtruth/README.md), [`METHODOLOGY.md`](METHODOLOGY.md) for tool settings |
| Drawn repos and pinned commits | [`groundtruth/py-2026-12/manifest.json`](groundtruth/py-2026-12/manifest.json) |
| The 986 definitions to label | [`groundtruth/py-2026-12/labeling/packet.jsonl`](groundtruth/py-2026-12/labeling/packet.jsonl) |
| Tool versions and the hash of the AI labels | [`groundtruth/py-2026-12/FROZEN.json`](groundtruth/py-2026-12/FROZEN.json) |

## Nothing can be edited after the fact

Each step is published as a GitHub release with immutable releases turned on: once a release is published, its
files and tag cannot be changed, and GitHub records a signed attestation of them. The next step starts only after
the previous release is out, so the release times show the order.

1. `py-2026-12-committed`: the rules, the draw, the 986 unlabeled definitions, the evidence the labeler saw, the
   frozen tool versions and the SHA-256 of the AI labels.
2. `py-2026-12-labels`: the AI labels (matching that hash), the maintainer's decisions on items the AI marked
   unsure, and the maintainer's blind audit. Published before any tool runs on these repos.
3. `py-2026-12-results`: every tool's raw output, the run log and the scores.

Check a release yourself:

```bash
gh release verify py-2026-12-committed --repo duriantaco/skylos-groundtruth
gh release download py-2026-12-committed --repo duriantaco/skylos-groundtruth --dir committed
gh release verify-asset py-2026-12-committed committed/packet.jsonl --repo duriantaco/skylos-groundtruth
cd committed && shasum -a 256 -c SHA256SUMS.txt
```

## Reproduce

Python 3.11+, no dependencies for the harness. `python3 -m unittest discover -s tests` runs its tests.

```bash
python3 groundtruth/universe.py --manifest groundtruth/py-2026-12/manifest.json --out-dir out   # same packet hash
python3 run_benchmark.py groundtruth/py-2026-12/run-manifest.json --category dead_code --out-dir run
python3 groundtruth/score.py --run-results run/run_results.json --packet groundtruth/py-2026-12/labeling/packet.jsonl \
  --final <final_labels.jsonl from the labels release> --out-json score.json --out-md score.md
```

When a round's plan specifies `listed findings only`, pass its `plan.json` to
`labeling/score_precision.py --plan` so the precision report uses that scope.
The blind packet still contains every sampled claim. The sealed key records
which tools listed each claim.

## Known limits

- One AI labeler (OpenAI), checked by the maintainer on a blind 30-item audit. The labeler and the auditor can
  be wrong; both sets of labels are locked by hash and shared on request.
- The Skylos author maintains this benchmark. The harness commits before the first release are in a private
  repository, so their times cannot be checked from outside; `FROZEN.json` lists them.
- Three repositories are a small sample. Recall rests on the definitions labeled dead, which are few.
