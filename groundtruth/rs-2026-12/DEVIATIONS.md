# rs-2026-12: deviations from the plan

All changes below were fixed and published in `rs-2026-12-labels` **before any tool ran on the six repositories**.

## 1. Skylos updated to released PyPI `5.12.0` (2026-12-12)

Before any scanner ran and after all 1,877 two-vendor blind labels were frozen, `TOOLS-ADDENDUM.json` pinned the official PyPI `skylos 5.12.0` wheel (`v5.12.0`, commit `448e521504af333b544cd44241b93599745ef027`, SHA-256 `34085337dc7d6dbc49c791c17425e4ab9eea250b351b892b069e53724631efb7`, 0 of 6 drawn repos referenced in source).

## 2. Pure two-vendor AI-unanimous dead-code labels (zero human override)

OpenAI Codex (`gpt-6.2-sol`) and Anthropic Claude (`sonnet`) labeled all 1,877 definitions independently with 0 invalid outputs and 0 evidence-hash mismatches (`97.55%` raw agreement, `99.94%` decided alive/dead agreement, binary Cohen's kappa `κ = 0.8886`; `1,788` unanimous alive, `4` unanimous dead, `85` unresolved/excluded).

## 3. Blind third-vendor adjudication of the 40 security disagreements (2026-12-12)

All 40 unresolved security disagreements between Codex and Claude were resolved blindly by an isolated third-vendor (Google Gemini) adjudicator reading only the anonymized `adjudication_queue.jsonl`, `labeling/LABELING.md`, evidence files, and pinned repository checkouts (`8` true positives, `32` false positives, `0` unsure). Both `ai_unanimous` and `with_adjudication` views are published together.

