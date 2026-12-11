# rs-2026-12: Rust ground-truth plan (fixed before the draw)

Whole-repository blind dead-code and security precision benchmark on **6 fresh Rust repositories** against the same frozen pre-release local Skylos wheel (`skylos-5.8.0-py3-none-any.whl`, `sha256: 43940ef0122c1a63513ce00e12e47c76ec1d0ca45d0cbdeac843325435130654`), with **two-vendor blind AI labeling (Codex + Claude)** before any scanner runs.

The draw seed is the commit SHA tagged by immutable release `rs-2026-12-plan`.

- **Population:** `language:rust stars:>=200 created:>=2026-06-10 size:<=50000 fork:false archived:false`, 6 repositories with **150–400** definitions (`.rs`) extracted by independent `tree-sitter-rust` (not Skylos).
- **Exclusions:** all 688 repos referenced in local Skylos (`contamination-skylos-local.txt`) + all 6,129 historical/dev repos (`used-repos-r3.txt`).
- **Tools:** Dead code: `skylos` (frozen local wheel, standalone precision/recall against blind ground truth; `cargo clippy` is not run because the harness never builds or runs `build.rs`/proc-macros of untrusted target repositories). Security: `skylos` vs `semgrep 1.189.0` (`p/default` and `p/security-audit`).
- **Primary claim (two-sided, alpha = 0.05):**
  - **H3:** Skylos security precision differs from Semgrep `p/default` (Fisher exact + repo sign-flip).
