# ts-2026-12: deviations from the plan

All changes below were fixed and published in `ts-2026-12-labels` **before any tool ran on the six repositories**.

## 1. Skylos updated to released PyPI `5.12.0` and CodeQL `2.27.6` added (2026-12-12)

`ts-2026-12-plan` initially listed a local pre-release wheel and omitted CodeQL. Before any scanner ran and after all 1,863 two-vendor blind labels were frozen, `TOOLS-ADDENDUM.json` pinned the official PyPI `skylos 5.12.0` wheel (`v5.12.0`, commit `448e521504af333b544cd44241b93599745ef027`, SHA-256 `34085337dc7d6dbc49c791c17425e4ab9eea250b351b892b069e53724631efb7`, 0 of 6 drawn repos referenced in source) and added CodeQL `2.27.6` (`codeql/javascript-queries@2.5.2`, bundle SHA-256 `7240fa82b9ec43d0dc6d00a59f457e639b891f7ec5bc11409d77cf6506a6255f`).

## 2. Pure two-vendor AI-unanimous dead-code labels (zero human override)

OpenAI Codex (`gpt-6.2-sol`) and Anthropic Claude (`sonnet`) labeled all 1,863 definitions independently with 0 invalid outputs and 0 evidence-hash mismatches (`99.57%` raw agreement, `99.95%` decided alive/dead agreement, binary Cohen's kappa `κ = 0.8886`; `1,833` unanimous alive, `4` unanimous dead, `2` unanimous test_only, `24` unresolved/excluded).

## 3. Blind third-vendor adjudication of the 27 security disagreements (2026-12-12)

All 27 unresolved security disagreements between Codex and Claude were resolved blindly by an isolated third-vendor (Google Gemini) adjudicator reading only the anonymized `adjudication_queue.jsonl`, `labeling/LABELING.md`, evidence files, and pinned repository checkouts (`5` true positives, `22` false positives, `0` unsure). Both `ai_unanimous` and `with_adjudication` views are published together.

