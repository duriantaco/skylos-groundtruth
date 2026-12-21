"""List the merged PRs of one agent app in one 6 hour window, with the repository facts the plan filters on.

Writes one JSONL file per agent and window under WORK/frame. A window with more results than search returns (1000) is split in
four. Resumes: a window whose file exists is read, not listed again. `main` lists every window; the draw lists only the windows
it reaches (study.py draw).
"""
import datetime as dt
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORK = Path.home() / ".local/share/skylos-bench/agents-2026-12/frame"
AGENTS = {"copilot": "copilot-swe-agent", "devin": "devin-ai-integration", "claude": "claude", "jules": "google-labs-jules", "cursor": "cursor"}
START, END = dt.datetime(2026, 9, 1, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 16, tzinfo=dt.timezone.utc)
QUERY = """query($q:String!,$cursor:String){ rateLimit{cost remaining resetAt}
 search(query:$q,type:ISSUE,first:100,after:$cursor){ issueCount pageInfo{hasNextPage endCursor}
  nodes{ ... on PullRequest { url number mergedAt createdAt changedFiles additions deletions author{__typename login}
   baseRefOid headRefOid baseRefName isCrossRepository
   repository{nameWithOwner isFork isArchived isPrivate stargazerCount createdAt primaryLanguage{name}} } } } }"""


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def gql(q, cursor=None):
    args = ["gh", "api", "graphql", "-F", f"q={q}", "-f", f"query={QUERY}"] + (["-F", f"cursor={cursor}"] if cursor else [])
    for attempt in range(8):
        p = subprocess.run(args, capture_output=True, text=True)
        if p.returncode == 0:
            d = json.loads(p.stdout)
            if d.get("data", {}).get("search") is not None:
                rl = d["data"]["rateLimit"]
                if rl["remaining"] < 50:
                    reset = dt.datetime.strptime(rl["resetAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
                    time.sleep(max(5, (reset - dt.datetime.now(dt.timezone.utc)).total_seconds() + 5))
                return d["data"]["search"]
        time.sleep(min(300, 15 * 2 ** attempt))
    raise RuntimeError(f"search failed: {q}: {p.stderr[-300:]}")


def window(agent, lo, hi):
    out = WORK / f"{agent}-{stamp(lo)}.jsonl"
    if out.exists():
        return
    q = f"is:pr is:merged author:app/{AGENTS[agent]} merged:{stamp(lo)}..{stamp(hi - dt.timedelta(seconds=1))}"
    first = gql(q)
    if first["issueCount"] > 1000:
        step = (hi - lo) / 4
        for i in range(4):
            window(agent, lo + step * i, lo + step * (i + 1))
        (WORK / f"{agent}-{stamp(lo)}.split").write_text(f"{first['issueCount']}\n")
        return
    rows, page = [n for n in first["nodes"] if n], first
    while page["pageInfo"]["hasNextPage"]:
        page = gql(q, page["pageInfo"]["endCursor"])
        rows += [n for n in page["nodes"] if n]
    tmp = out.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps({"agent": agent, **r}, sort_keys=True) + "\n" for r in rows))
    (WORK / f"{agent}-{stamp(lo)}.count").write_text(f"{first['issueCount']} {len(rows)}\n")
    tmp.rename(out)


def window_rows(agent, lo, hi):
    """Every listed PR of one window, listing it first if needed; a split window is read from its four parts."""
    out = WORK / f"{agent}-{stamp(lo)}.jsonl"
    if not out.exists() and not (WORK / f"{agent}-{stamp(lo)}.split").exists():
        window(agent, lo, hi)
    if out.exists():
        return [json.loads(x) for x in out.read_text().splitlines() if x.strip()]
    step = (hi - lo) / 4
    return [r for i in range(4) for r in window_rows(agent, lo + step * i, lo + step * (i + 1))]


def windows():
    """The start of every 6 hour window of the study."""
    out, t = [], START
    while t < END:
        out.append(t)
        t += dt.timedelta(hours=6)
    return out


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    jobs, t = [], START
    while t < END:
        jobs += [(a, t, t + dt.timedelta(hours=6)) for a in AGENTS]
        t += dt.timedelta(hours=6)
    with ThreadPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as pool:
        list(pool.map(lambda j: window(*j), jobs))
    print(f"{len(list(WORK.glob('*.jsonl')))} windows done")


if __name__ == "__main__":
    main()
