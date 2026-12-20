# ts-2026-12-r4: deviations from the plan

## 1. One repository could not be copied (2026-12-17, before any label or tool run)

`evaldock-account/dsh-top100` came up in the draw, but GitHub has disabled it and refuses to hand out its code (error 403, tried again
by hand with the same answer). Whether it would have met the size limits is unknown. The draw went on to the next repository in the
fixed order, so the round still has 24.

## 2. Two "alive" votes are final (2026-12-17, while labeling, before any tool run)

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

## 3. The first 12 repositories instead of 24 (2026-12-17, while labeling, before any tool run)

The maintainer cut the round to finish it the same day. It keeps the first 12 repositories in the order of the draw, 3,061 definitions, and
leaves out the other 12 (3,153 definitions). `manifest.json` still lists all 24 with their draw rank, and `run-manifest.json` names
the 12 the tools run on. No tool had run and nobody had looked at a label. Some definitions of the other 12 were already labeled; those labels
stay in the label files and are not used. If the other 12 are ever scored, that will be a separate result and will not be added to this one.
With fewer repositories it is harder for a claim to hold repository by repository.
