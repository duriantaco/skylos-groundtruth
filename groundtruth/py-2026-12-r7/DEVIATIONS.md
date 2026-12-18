# py-2026-12-r7: deviations from the plan

## 1. A block by Claude's safety filter counts as no valid answer (2026-12-18, while labeling, before any tool run)

On some Python definitions the Claude command line returned an error saying the provider's safeguards had flagged the message, instead of
an answer. The labeler stopped at the first one and kept retrying it. From now on it records such a block like any other refusal: Claude
gave no valid answer for that definition. The plan already says that a definition without a valid answer goes to all three AIs and then to
the judge, so the labeling rules did not change, only the program that applies them. The change is in `labeling/ai_labeler.py`, with a
test. Nobody had looked at a label and no tool had run on these repositories.
