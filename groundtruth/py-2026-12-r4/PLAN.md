# py-2026-12-r4: plan, fixed before the draw

Blind evaluation of **Skylos 5.14.0** on **8 fresh Python repositories**. The release `py-2026-12-r4-plan` fixes
everything below. The draw seed is the SHA of the commit it points at, so nobody can pick repositories after seeing them.
[`plan.json`](plan.json) is the machine-readable version and wins if the two disagree.

## Draw and labels

- Population: Python repositories on GitHub with at least 200 stars, created since 2026-06-10, at most 50 MB, not a fork
  or archived, with 150 to 600 definitions in `.py`, `.pyi` files.
- Excluded: the 491 repositories named in the Skylos source, and every repository used in earlier rounds or in development.
- Every definition is labeled `dead` or `alive` by OpenAI Codex and Anthropic Claude, each on its own, before any tool runs.
- The Skylos code was frozen before the draw ([`skylos-source.sha256`](../frozen-5.14.0/skylos-source.sha256) lists every file).
  The scored tool is the released PyPI 5.14.0, compared with that list by `groundtruth/frozen_source.py`.

## What changes from the last round

- **The labelers no longer see the maintainer's notes.** In earlier rounds both command-line labelers loaded the maintainer's global instruction file, which names Skylos (no findings, no labels). Claude now runs with `--setting-sources ""`; Codex runs with an empty `CODEX_HOME` that holds the login only, with its shell and web search off.
- **Unpinned GitHub Actions are settled before the draw.** Findings that an action is used by tag instead of commit (Skylos `SKY-D292`, Semgrep `github-actions-mutable-action-tag`) are left out of the headline security precision of every tool. `action_tag_view.py` publishes the numbers with them as labeled, and with all of them counted as real.
- **"Unused export" findings count for every tool.** They were scored for Knip and left out for Skylos. Skylos's `SKY-E004` findings are now scored the same way.
- **A copy of a drawn repository is skipped.** A repository that shares at least 90% of its definitions (file, kind and name) with one already drawn is passed over, with the reason in `manifest.json`.
- **Security evidence shows more code.** It adds the start of the file and the code around up to 6 callers of the enclosing function. In the last round Codex answered `unsure` for most open items because callers were missing.
- **A person decides the open items, not a third AI.** Items on which the two labelers differ or are unsure go to the maintainer in `adjudication_queue.jsonl`, with no tool names. Items the maintainer leaves open stay unresolved and are not counted. The AI-only view is always published next to it.

## Tools, all with default settings

- **Dead code:** Skylos 5.14.0; vulture 2.16; ruff_dead ruff 0.17.7; deadcode 2.7.0; dead 2.1.0; pylint_dead pylint 4.2.0 (astroid 4.4.1)
- **Security:** Skylos 5.14.0; semgrep 1.189.0 p/default; semgrep_audit 1.189.0 p/security-audit; bandit 1.9.4; ruff 0.17.7 S rules; dlint 0.17.0 under flake8 7.5.0; codeql 2.27.6

## Claims tested (two-sided, Holm-corrected, alpha = 0.05)

- **H1:** Skylos makes fewer mistakes than Vulture on functions, methods and classes (exact McNemar on items where exactly one tool is right)
- **H2:** Skylos makes fewer mistakes than Ruff F401 on imports (exact McNemar on items where exactly one tool is right)
- **H3:** Skylos security precision differs from Semgrep p/default (Fisher exact on true/false positives)

A claim holds only if it passes both finding by finding and repository by repository. All other comparisons are descriptive.
Nothing here changes after `py-2026-12-r4-plan` is published; any deviation goes into `DEVIATIONS.md`.
