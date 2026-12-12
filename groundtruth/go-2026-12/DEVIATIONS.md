# go-2026-12: deviations from the plan

All changes below were fixed and published in `go-2026-12-labels` **before any tool ran on the six repositories**.

## 1. Skylos updated to released PyPI `5.12.0` (2026-12-12)

Before any scanner ran and after all 1,742 two-vendor blind labels were frozen, `TOOLS-ADDENDUM.json` pinned the official PyPI `skylos 5.12.0` wheel (`v5.12.0`, commit `448e521504af333b544cd44241b93599745ef027`, SHA-256 `34085337dc7d6dbc49c791c17425e4ab9eea250b351b892b069e53724631efb7`, 0 of 6 drawn repos referenced in source).

## 2. Pure two-vendor AI-unanimous dead-code labels (zero human override)

OpenAI Codex (`gpt-6.2-sol`) and Anthropic Claude (`sonnet`) labeled all 1,742 definitions independently with 0 invalid outputs and 0 evidence-hash mismatches (`99.54%` raw agreement, `100.00%` decided alive/dead agreement, binary Cohen's kappa `κ = 1.0000`; `1,712` unanimous alive, `19` unanimous dead, `1` unanimous test_only, `10` unresolved/excluded).

## 3. Mirror copies in the mechanical draw

Three of the six mechanically drawn Go repositories (`MatinSenPai/Gemini-Config-Checker`, `VisionWormStudio/Gemini-Config-Checker-`, `Violetnyudress/Gemini-Config-Checker-`) were published on GitHub as non-fork mirror copies of the same 279-definition codebase (`fork: false`). To preserve the pre-registered draw without post-hoc replacement, all six repositories are kept in the primary run, and a deduplicated 4-repository sensitivity score is reported alongside it.

## 4. Blind third-vendor adjudication of the 134 security disagreements (2026-12-12)

All 134 unresolved security disagreements between Codex and Claude were resolved blindly by isolated third-vendor (Google Gemini) adjudicators reading only the anonymized `adjudication_queue.jsonl`, `labeling/LABELING.md`, evidence files, and pinned repository checkouts (`11` true positives, `123` false positives, `0` unsure; identical code locations across the three `Gemini-Config-Checker*` mirrors received identical labels). Both `ai_unanimous` and `with_adjudication` views are published together.

