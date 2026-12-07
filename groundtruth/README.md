# Whole-repository Python ground truth (`py-2026-12`)

Every function, method, class and imported name in three Python repositories is labeled `dead` or `alive`
**before any scanner runs on them**. The labels are then frozen, and Skylos 5.11.0 and the other tools are scored
against them. The labels come from the Python parser and the labeler, never from a tool's output, so they measure
both how many real dead definitions a tool finds (recall) and how many of its reports are right (precision).

Everything below was fixed in the commit that added this file, before the draw ran. That commit's SHA is the
draw seed.

## Draw

- Population: `groundtruth/draw.py` records the GitHub search
  `language:python stars:>=200 created:>=2026-06-10 size:<=50000 fork:false archived:false`.
- Ranked by `sha256(<seed>:python:<owner/repo>)`. In rank order, the first 3 repositories that are not excluded
  and have **150 to 600** definitions at the default-branch head are taken. The commit is pinned at that moment.
- Excluded, each with its reason in `manifest.json`:
  - repositories named anywhere in the Skylos source at `c9ddadb1` (`contamination-skylos-c9ddadb1.txt`, from
    `contamination.py`), the code 5.11.0 is built from;
  - every repository used in an earlier batch, a dry run or Skylos development (`used-repos.txt`: the git
    remotes of every development clone and every `github.com/owner/repo` in the development notes and earlier
    benchmark results);
  - the Skylos author's own repositories, forks and archived repositories;
  - repositories whose definition count is outside the window, or that fail to clone or parse.

## What is labeled

`groundtruth/universe.py` lists, from Python's own parser, every `def`, `async def`, `class` and imported name
(nested ones included; `from __future__` and `*` imports left out) in the `.py` and `.pyi` files that the evidence
builder indexes (environment, build and dependency folders are skipped). Test files are included. Each definition
is one packet item with the neutral claim that it is never used and can be removed. The packet and its hash are
committed before labeling.

## Labeling

The single-AI procedure in `labeling/LABELING.md`, unchanged: `build_evidence.py`, then `ai_labeler.py` with
`labeling/configs/openai.example.json` and the same rubric. The labels and the exact evidence are committed before
any human file. The maintainer then:

- decides every item the AI marked `unsure` or answered invalidly, with a note;
- blind-labels a seeded audit sample of **30** items without seeing the AI label (`--audit-per-group 30`).

A human never changes a label the AI gave. The final labels are committed before Skylos 5.11.0 or any other tool
is run on these repositories. The scored Skylos is the released 5.11.0 wheel, and its hash is recorded. If the
5.11.0 tag is not `c9ddadb1`, the contamination check is rerun on the tag and any newly named repository is
flagged in the results.

## Scoring (fixed now, applied later)

Tools and settings as in `METHODOLOGY.md`: Skylos 5.11.0 defaults (confidence 60), Vulture `--min-confidence 60`,
Ruff F401 for imports.

- A tool finding matches a labeled item when the file is the same, the kind is in the same group (import, or
  function/method/class), the last dotted part of the symbol is the same, and the line is within 2 lines (10 for
  imports, whose statements can span lines). Failing that, it matches the only item of that group on exactly the
  same line, so an aliased import named by its original name still matches. Each item counts once per tool.
  `groundtruth/score.py` implements this.
- Tools run with `run_benchmark.py` on `run-manifest.json`: the drawn cases as `repo_cases` at their pinned
  commits.
- **Precision** per tool and kind group: matched findings labeled `dead` / matched findings labeled `dead` or
  `alive`. **Recall**: labeled-`dead` items the tool matched / all labeled-`dead` items. Both with 95% Wilson
  intervals, per repository and pooled.
- `test_only` and `unsure` items are left out of both and counted. A timeout or crash counts as finding nothing.
- Findings of other kinds (variables, parameters, attributes, files) and findings that match no item are
  counted and listed, not scored.

Security findings cannot be labeled exhaustively. After all tools run, every security finding any tool reports
on these three repositories (not a sample) goes through the blind packet procedure in `labeling/LABELING.md`,
with the same labeler, and is scored for precision only.
