# rs-2026-12-r4: deviations from the plan

## 1. The draw was started five times, always with the same seed (2026-12-17, before any label or tool run)

Four attempts stopped without writing a list:

1. GitHub's search returned one repository twice, and the helper script could not handle the second copy.
2. One request to GitHub failed, and the script did not try it again.
3. The computer ran short of memory and the attempt was stopped.
4. The computer had run out of system semaphores, which the script's process pool needs.

The script now keeps its answer for a repository listed twice, tries a failed request three times, and works without a process pool. On a
repository of `go-2026-12-r4` the changed script finds the same number of definitions as the draw of that round. The seed, the limits and
the order in which repositories are looked at never changed. The error messages of attempts 1 and 2 named one repository each; neither is
in the round, because both are outside the size limits.

## 2. Four repositories instead of eight

Only four of the 1,000 candidates met the limits: 969 were outside the size limits and 27 had been used before. The plan says to keep
every repository that qualifies when there are fewer than eight. This round therefore says less than the others.

## 3. Two "alive" votes are final (2026-12-17, while labeling, before any tool run)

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

## 4. How to read this result (2026-12-17, after the run; nothing was changed)

- Skylos 5.12.2 reports nothing here because it does not list Rust dead code by default. It calls that analysis experimental and shows it with
  `--confidence 40`. Every tool is run with its default settings, so this round has no reports to grade.
- All 40 definitions labeled `dead` are in one repository, `PowderworksCode/headstart`. 165 of its 169 definitions are in two small projects
  under `tests/`. The three AIs agreed on 2 of the 40; the judge decided the other 38, and on other definitions there with the
  same three opinions it also decided `alive`. The 40 are therefore a weak basis for any statement about missed dead code.
