# rs-2026-12-r2: deviations from the plan

## 1. The release gets a different number (2026-12-14, before any label was published or any tool ran)

The plan calls the scored release 5.14.0. The maintainer decided not to use that number. The scored tool is the next Skylos release on
PyPI, whatever its number. The code it must match does not change: `groundtruth/frozen_source.py` still compares its files with
[`skylos-source.sha256`](../frozen-5.14.0/skylos-source.sha256), which was published with the plan, and any difference is listed here.
