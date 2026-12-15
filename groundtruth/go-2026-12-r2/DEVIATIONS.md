# go-2026-12-r2: deviations from the plan

## 1. The release gets a different number (2026-12-14, before any label was published or any tool ran)

The plan calls the scored release 5.14.0. The maintainer decided not to use that number. The scored tool is the next Skylos release on
PyPI, whatever its number. The code it must match does not change: `groundtruth/frozen_source.py` still compares its files with
[`skylos-source.sha256`](../frozen-5.14.0/skylos-source.sha256), which was published with the plan, and any difference is listed here.

## 2. Skylos changed after the draw, so two versions are scored (2026-12-14, before any tool ran)

The code frozen for this round is commit `348043bc` of `duriantaco/skylos`. The branch that becomes the release got one more commit after
the draw, `06c6356c` (2026-12-13 23:28 UTC). It changes 20 files under `skylos/`, mostly dead-code checks, and names none of the 26
repositories drawn for the four rounds. By then the repository names were public, so the release can no longer be called frozen before
the draw.

Two versions are therefore scored on the same labels and shown side by side:

- **Frozen code:** a wheel built from `348043bc`, whose files match `skylos-source.sha256`. This is the blind result.
- **Release:** the PyPI release. Every file that differs from the frozen list is named here once it is published.

The claims in the plan are tested on the frozen code.

## 3. The Go dead-code tool was run twice (2026-12-14, before security labeling)

Python and Go each have a tool named `deadcode`. In the first run the Python one was found first, so `go_deadcode` failed on all 6
repositories. The whole Go round was run again with the right program (v0.54.0) first on the path. Skylos, Semgrep and gosec used the same
versions and settings in both runs. Only the second run is scored. In it, `go_deadcode` still fails on `arvingarciabtw/ditto`, because the
project does not build with cgo off, the setting used for every Go tool run (`undefined: hook.KeyDown`).

## 4. The security label hashes were locked after the frozen code was scored (2026-12-14)

Both AIs finished labeling the security claims on 2026-12-14. The packet and the hash of the sealed key were already on GitHub by then
(commit `d79955e`), so the claims and the tool behind each one could not change afterwards. The hashes of the label files were not
published before the code frozen at `348043bc` and four other Skylos builds were scored against them on the maintainer's machine. That
order cannot be checked from outside. The hashes are locked in `go-2026-12-r2-security-labeled`, before Skylos 5.12.1 ran on these repositories. 5.12.1 was published on PyPI on 2026-12-15 at 05:34 UTC; the label files never left the maintainer's machine.

## 5. The scored release is Skylos 5.12.1 (2026-12-15)

The next release on PyPI is 5.12.1 (wheel sha256 `731f45a8…`, tag commit `d48fe58a`). Compared with the code frozen before the draw,
43 files of the wheel differ and 2 are new; [`wheel-5.12.1-differences.txt`](../frozen-5.14.0/wheel-5.12.1-differences.txt) names them.
The Go engine ships compiled, so its sources cannot be compared from the wheel. The page shows 5.12.1 as Skylos and the frozen code
(`348043bc`) next to it as the blind result. Every other tool's output is the one from the first run. Claims that only 5.12.1 makes
were labeled by both AIs the same way, after the label hashes of section 4 were locked.
