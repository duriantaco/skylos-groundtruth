# py-2026-12-r3: plan, fixed before the draw

This round tests a **frozen pre-release local Skylos wheel** (`skylos 5.8.0` built from local HEAD `182c4ec20e` + working tree before the draw, SHA-256 `43940ef0122c1a63513ce00e12e47c76ec1d0ca45d0cbdeac843325435130654`) on **eight fresh blind Python repositories** with **two independent AI labelers from different vendors** (`codex` / OpenAI and `claude` / Anthropic).

Everything below is fixed by the immutable release `py-2026-12-r3-plan`. The draw seed is the SHA of the commit that release points at, so no repository can be selected after seeing it.

The machine-readable version is [`plan.json`](plan.json). If the two ever disagree, `plan.json` wins.

## What stays the same as rounds 1 and 2

- Same population: GitHub's 1,000 most-starred Python repositories created since `2026-06-10`, at most 50 MB, with **150–600** definitions at the default-branch head.
- Same exclusions (`contamination-skylos-local.txt` scanned from the current local Skylos tree, 688 repos) plus all 6,129 historical/development repos including Round 1's 3 repos and Round 2's 5 repos (`used-repos-r3.txt`, `sha256: dbacabe5e08b36cd1f016d0a71d0929f4ed218c70d6a3b7199151440a357d158`).
- Same extraction (`groundtruth/universe.py`), evidence builder (`labeling/build_evidence.py`), and rubric (`labeling/LABELING.md`, unchanged).
- Same scoring (`groundtruth/score.py`), sensitivity lists (`groundtruth/sensitivity_lists.py`), and significance tests (`groundtruth/significance.py`).

## What changes in round 3

- **Two-vendor blind labeling (Codex + Claude):** Every definition is labeled independently by two blind CLI labelers from different model vendors before any scanner runs:
  - Vendor A (`codex`, vendor `openai`): local `codex` CLI (`gpt-6.2-sol`, effort `medium`), running in an empty read-only temporary directory with `labeling/configs/codex-cli.json`.
  - Vendor B (`claude`, vendor `anthropic`): local `claude` CLI (`sonnet` / Claude Sonnet, effort `medium`), running in an empty temporary directory with `--tools ""` and `--strict-mcp-config`, using `labeling/configs/claude-cli.json`.
  - Neither labeler sees any scanner output, any repo checkout, `key.json`, or the other labeler's output.
  - `labeling/merge_labels.py` produces both the **AI-unanimous view** (zero human input) with inter-rater agreement / Cohen's kappa, and the anonymized disagreement queue (`adjudication_queue.jsonl`) for maintainer review before tools run.
- **8 blind repositories (confirmatory repo-level power):** With 8 non-tied repositories, the smallest two-sided exact sign-flip p-value is `2 / 2^8 = 0.0078`, which clears Holm correction across all 3 primary claims (`3 × 0.0078 = 0.0234 < 0.05`).
- **Pre-release local Skylos wheel frozen before draw:** Unlike rounds 1–2 (PyPI `5.11.0`), this round evaluates the frozen local wheel (`sha256: 43940ef0122c1a63513ce00e12e47c76ec1d0ca45d0cbdeac843325435130654`), built before `py-2026-12-r3-plan` is tagged. CodeQL is not installed on this local runner and is omitted from the security scanner list for this round.

## Pre-registered primary claims (two-sided, Holm-corrected, alpha = 0.05)

- **H1:** Skylos makes fewer mistakes than Vulture on functions, methods and classes (exact McNemar + repo sign-flip).
- **H2:** Skylos makes fewer mistakes than Ruff F401 on imports (exact McNemar + repo sign-flip).
- **H3:** Skylos security precision differs from Semgrep `p/default` (Fisher exact + repo sign-flip).

A primary claim holds only if both its Holm-corrected item-level p and Holm-corrected repo-level p are below `0.05`. All other tool comparisons are secondary and descriptive.

Nothing here changes after `py-2026-12-r3-plan` is published. Any deviation is documented in `DEVIATIONS.md`.
