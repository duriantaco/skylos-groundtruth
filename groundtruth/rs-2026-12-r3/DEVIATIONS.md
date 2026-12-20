# rs-2026-12-r3: deviations from the plan

## 1. Fewer than 10 repositories qualify, so the round takes every one that does (2026-12-16, before any tool ran on them)

The plan asks for 10 repositories. The draw went through every Rust repository in its population and stopped with "only 6 of 10
repositories qualified". The number 10 was set without checking how many Rust repositories fit the size limits and had not been used before.

The round keeps every repository that qualifies. Nobody chooses any of them, and none of the plan's limits (stars, age, size, definitions)
was loosened, because picking new limits at this point would be a choice. The first draw wrote no list, so the draw runs again with the
same seed and limits. It now clones several repositories at a time and tries a failed clone three times, because a failed clone had cost
the Python round a repository. The order still comes from the seed alone.

When this was decided, the Go and TypeScript rounds had been scored. No tool had run on any Rust repository of this round.
With few repositories, the test repository by repository can hardly reach significance, so the plan's claim is unlikely to be settled here.

## 2. The repository went public before this round was finished (2026-12-16)

The plan says the repository stays private while the round runs. The maintainer wanted the page online earlier, with the Go and TypeScript
results, and updated as the other two languages finish. The repositories were still being drawn. The labelers see the packet and the code around each finding, with no web
access, so they cannot read the page. The locked releases are unaffected.
