# py-2026-12-r6: deviations from the plan

## 1. Two "alive" votes are final (2026-12-17, while labeling, before any tool run)

The plan asks three AIs to label every definition. OpenAI limits how fast the Codex labeler may work, so the three rounds would have taken
until the next morning. The rule from now on:

- Two AIs that both say `alive` settle a definition. No third AI is asked.
- As soon as one AI says anything else (`dead`, `test_only`, `unsure` or no valid answer), all three label it, and the judge decides when
  they do not agree, as planned. A `dead` label still needs all three AIs or the judge.
- Claude usually reads first. The second reader is Codex for about 40% of the definitions and Gemini for the rest, picked by the hash of the
  definition's id. An AI with nothing left to do takes over some of the other's share.

The choice rests on `go-2026-12-r4`, which keeps the original rule. When this was decided, 1,844 of its definitions had all three labels.
Claude and Gemini both said `alive` on 1,785; Codex agreed on 1,782 of them and was unsure on 3. Claude and Codex both said `alive` on 1,784;
Gemini agreed on 1,782, was unsure on 1 and said `dead` on 1. Only these counts were looked at, no single label. The price is that a few dead
definitions per thousand may stay labeled `alive`, which is the same for every tool.

No tool had run on any of these repositories, and the drawn repositories, the claims and the tests did not change.

## 2. The first 12 repositories instead of 24 (2026-12-17, while labeling, before any tool run)

The maintainer cut the round to finish it the same day. It keeps the first 12 repositories in the order of the draw, 4,867 definitions, and
leaves out the other 12 (3,534 definitions). `manifest.json` still lists all 24 with their draw rank, and `run-manifest.json` names
the 12 the tools run on. No tool had run and nobody had looked at a label. Some definitions of the other 12 were already labeled; those labels
stay in the label files and are not used. If the other 12 are ever scored, that will be a separate result and will not be added to this one.
With fewer repositories it is harder for a claim to hold repository by repository.

## 3. The tools ran twice, because Skylos could not start on this computer (2026-12-17, after the labels were locked)

In the first run Skylos stopped on all 12 repositories with `[Errno 28] No space left on device`. The disk had room. The computer had run out
of POSIX semaphores (a system-wide limit on macOS, `kern.posix.sem.max`), which Python needs to start several processes, and Skylos 5.12.2
stops when it cannot have them. That is a fault of this setup, so the whole round ran again with `SKYLOS_JOBS=1`, a setting of Skylos that
keeps the work in one process. It changes the speed and not the findings:

- On `py-2026-12-r4`, Skylos 5.12.1 gives the same 160 findings with `SKYLOS_JOBS=1` as in the published run with several processes.
- Skylos 5.12.2 gives the same findings with and without it on `go-2026-12-r4`, `ts-2026-12-r4` and `rs-2026-12-r4`.

Same wheel, commits, labels and scoring in both runs, and every other tool has the same score in both. Only the second run is scored. The
first is kept in `results/superseded/`. There Skylos counts as finding nothing (0 of 94 dead functions, methods and classes, 0 of 28 dead
imports), and neither claim holds. Neither claim holds in the second run either.
