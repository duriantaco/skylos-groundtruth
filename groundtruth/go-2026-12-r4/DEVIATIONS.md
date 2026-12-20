# go-2026-12-r4: deviations from the plan

## 1. The tools ran twice, so that go `deadcode` gets a fair result (2026-12-17, after the labels were locked)

In the first run `deadcode` failed on `eust-w/CSNative`. Every Go tool runs with cgo off, because cgo would run a C compiler on unknown code,
and the macOS version of this desktop app does not build without cgo (`undefined: setDockIcon`). That is a limit of our setup, not of the
tool. The benchmark now tries such a module once more as if for Linux, still with cgo off, which works here. The whole round was run again
with the same versions, settings and labels, and only the second run is scored. The first run is kept in `results/superseded/`.

| | First run | Second run |
|---|---|---|
| `deadcode`: reports that are right | 1 of 31 | 2 of 32 |
| `deadcode`: dead definitions found | 1 of 42 | 2 of 42 |
| Skylos: reports that are right | 2 of 3 | 2 of 3 |
| Skylos: dead definitions found | 2 of 42 | 2 of 42 |
| H_GO1, only Skylos right : only `deadcode` right | 31 : 1 | 30 : 1 |

The claim does not hold in either run.
