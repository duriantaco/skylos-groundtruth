# py-2026-12-r5: deviations from the plan

## 1. One fitting repository was skipped because its clone failed (2026-12-16, before any label or score)

The draw skipped `Covex-Code/covex-neuron` and `JCarterJohnson/vibecoded-design-tells` with the reason `clone_or_parse_failed`.
Both cloned without trouble shortly afterwards. The first has 10,849 definitions and would not have fit. The second has 262, fits, and
came before the last drawn repository, so without the failure it would have been in the round and the last one would not. Two
languages were being drawn at the same time to save time, which may have caused the failure.

The draw was kept as the script produced it. The tools were already running when this was found, and drawing again at that point would
have put a human decision into the sample. No tool output had been looked at for this round.

## 2. The repository went public before this round was finished (2026-12-16)

The plan says the repository stays private while the round runs. The maintainer wanted the page online earlier, with the Go and TypeScript
results, and updated as the other two languages finish. The findings to label and the hash of the answer key were locked, and one of the two AIs had finished. Nothing was scored. The labelers see the packet and the code around each finding, with no web
access, so they cannot read the page. The locked releases are unaffected.
