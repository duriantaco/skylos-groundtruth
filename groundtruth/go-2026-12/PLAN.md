# go-2026-12: Go ground-truth plan (fixed before the draw)

Whole-repository blind dead-code and security precision benchmark on **6 fresh Go repositories** against the same frozen pre-release local Skylos wheel (`skylos-5.8.0-py3-none-any.whl`, `sha256: 43940ef0122c1a63513ce00e12e47c76ec1d0ca45d0cbdeac843325435130654`), with **two-vendor blind AI labeling (Codex + Claude)** before any scanner runs.

The draw seed is the commit SHA tagged by immutable release `go-2026-12-plan`.

- **Population:** `language:go stars:>=100 created:>=2026-06-10 size:<=50000 fork:false archived:false`, 6 repositories with **150–400** definitions (`.go`) extracted by independent `tree-sitter-go` (not Skylos).
- **Exclusions:** all 688 repos referenced in local Skylos (`contamination-skylos-local.txt`) + all 6,129 historical/dev repos (`used-repos-r3.txt`).
- **Tools:** Dead code: `skylos` (frozen local wheel) vs `go_deadcode` (`golang.org/x/tools/cmd/deadcode v0.54.0`). Security: `skylos` vs `gosec v2.30.0` and `semgrep 1.189.0` (`p/default`, `p/security-audit`).
- **Primary claims (two-sided, Holm-corrected, alpha = 0.05):**
  - **H_GO1:** Skylos makes fewer mistakes than go deadcode on definitions (exact McNemar + repo sign-flip).
  - **H_GO2:** Skylos security precision differs from gosec (Fisher exact + repo sign-flip).
  - **H3:** Skylos security precision differs from Semgrep `p/default` (Fisher exact + repo sign-flip).
