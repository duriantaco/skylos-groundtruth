# py-2026-12-r2: deviations from the plan

The plan (`PLAN.md`, release `py-2026-12-r2-plan`) says the labeling rules, labeler and settings are unchanged from
round 1. One change was made during labeling, before any label was published or any tool ran on these repositories.

## 1. Evidence builder: uses inside the item's own test file came last (2026-12-07)

**The bug.** `labeling/build_evidence.py` lists where a definition's name occurs, capped at 60 lines. Lines in the
item's own file are meant to come first. For an item in a test file, they were sorted with every other test-path
line instead, after all non-test lines. When the name was common (`json`, `os`, `Path`), the cap could cut off
the very lines that use the import, so the labeler saw no use.

**How it was found.** A Skylos gap review of round 1 found that 5 of round 1's imports labeled dead in
konlu/story-studio test scripts are used in their own file. Their rebuilt evidence shows the uses. Round 1's labels
are published and stay as they are; the round-1 results carry a note.

**The fix.** Same-file lines come first whatever the file's path (`_occurrence_section`), with a regression test
that fails on the old code. Nothing else in the evidence changed; the evidence format number stays 2, because it is
written into every evidence file.

**Effect on this round.** Rebuilding the evidence for all 1,731 items changed 32 files, all in
MaxHu-xuan/task-state-guard (30 imports, 2 methods). When the fix was made, 1,430 items were labeled; 27 of them
were among the 32. Those 27 labels were set aside unread in `labels-openai.superseded.jsonl` and published next to
the final labels. All 32 items were labeled on the corrected evidence, with the same labeler, rubric and settings.
Every label in `labels-openai.jsonl` records the hash of the evidence it was made from, and that evidence is the
published evidence.

The set-aside labels were not looked at before the change, and the choice of which items to relabel follows from
the evidence hashes alone, so the change could not be steered toward any label.

## 2. Imports that repeat another import of the same name: results shown both ways (2026-12-07)

A mechanical check of every label against the source found no label the code contradicts. It found one case the
rubric does not settle: an import whose bound name another import in the same scope also binds, such as
`import torch` next to `import torch.utils.data`, a local `import json` in a function of a module that already
imports `json`, or the two branches of a fallback import. Removing one of them alone can change nothing even though
the name is used, so either label can be argued. The labeler labeled some of them dead, in this round and in round 1.
Labels are not changed.

Fixed now, before any tool runs: dead-code results for imports are reported with every label as given, and again
with these items left out. The items are listed in `duplicate-imports.json`: 11 in this round and 3 in round 1,
found by a scan of the source that does not read the labels.

## 3. Functions, methods and classes named in the repository's own docs: results shown both ways (2026-12-07)

The maintainer's blind audit drew 15 items the AI labeled dead and 15 it labeled alive. All 15 alive labels were
confirmed. Of the 15 dead labels, 8 were confirmed and 7 were labeled alive by the maintainer:

- 1 is `import torch` in a file that also imports `torch.*`: the case in section 2, already listed there.
- 6 are classes and a method in `Moh4696/cinematic-skill` `skills/cinematic-film/scripts/engine.py`. Nothing in the
  repository calls them, but `references/film.md` lists them in an API table for the `scene.py` scripts users write.

The rubric says a documentation mention is not a use, and gives the public-API exemption only to published
libraries. By that text the AI's labels follow the rules; the maintainer reads the documented table as public API
for code users write, which the rubric's list of signs does not cover. This is a gap in the rubric, not an error
in reading the code. Labels are not changed, and the audit counts these 6 as disagreements.

Fixed now, before any tool runs: dead-code results for functions, methods and classes are reported with every label
as given, and again with every definition whose name appears as code in the repository's own docs left out (an
inline code span or a fenced block in a Markdown or reST file). The rule reads only source and docs, never the
labels, and covers alive and dead labels alike: 163 items, listed in `documented-names.json`.

`groundtruth/sensitivity_lists.py` rebuilds both this list and the list in section 2 from the pinned commits; it
reproduces `duplicate-imports.json` exactly. The rubric gap is for the next round's plan to settle; this round's
rubric stays as frozen.
