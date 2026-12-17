"""The newest round of each language as graphs, with the tests that say whether a gap could be luck.

Counts come from overview.Language, intervals from the same Wilson formula as the scores, and every p-value from the
significance.json published with the round. Nothing is tested here.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import overview
from groundtruth.score import _rate
from viz import chart, esc, maybe, more, rate_bars, stacked_bars, table

SHORT = {
    "skylos": "Skylos", "semgrep": "Semgrep", "semgrep_audit": "Semgrep audit rules", "codeql": "CodeQL", "bandit": "Bandit",
    "ruff": "Ruff", "dlint": "dlint", "gosec": "gosec", "vulture": "Vulture", "ruff_dead": "Ruff",
    "deadcode": "deadcode", "dead": "dead", "pylint_dead": "pylint", "knip": "Knip", "go_deadcode": "go deadcode",
}
COUNTED = [*overview.REAL, ("open", "Not settled", "missed")]
VOTES = [("ahead", "Skylos ahead", "accent"), ("tied", "Level", "missed"), ("behind", "The other tool ahead", "other")]
KEY = ('<div class="viz-legend"><span><span class="sw accent"></span>Skylos</span><span><span class="sw other"></span>Other tools</span>'
       '<span><span class="key-ci"></span>95% interval: where the true rate could be</span></div>')
CLUSTER = ("The thin line is the 95% interval. It treats every finding as separate, and findings in one repository often stand or fall "
           "together, so the real doubt is larger.")
HOW_TO_READ = ("<strong>p by finding</strong> is how often a gap this big would turn up if both tools were equally good. "
               "<strong>p by repository</strong> asks the same with one vote per repository, so one project cannot decide it. Both must be "
               'under 0.05, after correcting for several tests, to call a lead proven. <a href="#grading-stats">How the tests work</a>.')


def name(tool: str) -> str:
    return SHORT.get(tool, tool)


def interval(part: int, whole: int) -> tuple[float, float]:
    return tuple(_rate(part, whole)["ci95"])


def _counts(lang: overview.Language) -> dict[str, Counter]:
    out: dict[str, Counter] = {}
    for bench in lang.benches:
        for tool, counts in overview.round_tool_counts(bench).items():
            out.setdefault(tool, Counter()).update(counts)
    return out


def _rate_row(tool: str, c: Counter, label: str = "") -> tuple:
    return label or name(tool), c["real"], c["real"] + c["false"], c["open"], tool == overview.SKYLOS


def _best_first(rows: list[tuple]) -> list[tuple]:
    return sorted(rows, key=lambda row: (not row[2], -(row[1] / max(1, row[2])), not row[4]))


def security_by_tool(languages: list[overview.Language]) -> str:
    total: dict[str, Counter] = {}
    ran: dict[str, list[str]] = {}
    for lang in languages:
        for tool, counts in _counts(lang).items():
            total.setdefault(tool, Counter()).update(counts)
            ran.setdefault(tool, []).append(lang.label)
    rows = [_rate_row(tool, c, name(tool) + ("" if len(ran[tool]) == len(languages) else f" ({', '.join(ran[tool])})"))
            for tool, c in total.items()]
    return chart("Security: how often is each tool right?",
                 "The share of a tool's findings that are real problems. Longer is better. Tools with a language in brackets ran only on that language. "
                 "Open means the two AI labelers could not settle it, so it is not counted.",
                 KEY + rate_bars([("", _best_first(rows))], interval, what="of findings are real") + f'<p class="chart-note">{CLUSTER}</p>')


def security_by_language(languages: list[overview.Language], tools: tuple[str, ...] | None = None) -> str:
    groups = []
    for lang in languages:
        counts = _counts(lang)
        rows = [_rate_row(tool, c) for tool, c in counts.items() if tools is None or tool in tools]
        groups.append((f"{lang.label}, {lang.repos} repositories", sorted(rows, key=lambda r: not r[4]) if tools else _best_first(rows)))
    title = "Security: Skylos against Semgrep, by language" if tools else "Security: every tool, by language"
    return chart(title, "The share of findings that are real. Longer is better.", KEY + rate_bars(groups, interval, what="of findings are real"))


def security_counts(languages: list[overview.Language]) -> str:
    groups = []
    for tool in (overview.SKYLOS, overview.SEMGREP):
        rows = [(lang.label, _counts(lang).get(tool, Counter()), False) for lang in languages]
        total = overview._sum(c for _, c, _ in rows)
        groups.append((name(tool), [("All languages", total, True), *rows] if len(rows) > 1 else rows))
    return chart("Security: how many were real, false or not settled?", "Number of findings. % real leaves out the ones not settled.",
                 stacked_bars(COUNTED, groups, first="", percent_of="% real"))


def dead_rates(languages: list[overview.Language], group: str = "definition", title: str = "Dead code") -> str:
    right, found = [], []
    for lang in languages:
        pairs = [(overview.SKYLOS, "Skylos")] + ([(lang.rival, name(lang.rival))] if lang.rival else [])
        cells = [(label, lang.dead[tool, group], tool == overview.SKYLOS) for tool, label in pairs if (tool, group) in lang.dead]
        right.append((lang.label, [(label, c["right"], c["right"] + c["wrong"], 0, em) for label, c, em in cells]))
        found.append((lang.label, [(label, c["right"], c["right"] + c["missed"], 0, em) for label, c, em in cells]))
    return (chart(f"{title}: when a tool says “unused”, is it right?", "Functions, methods and classes. Longer is better.",
                  KEY + rate_bars(right, interval, what="of reports are right", nothing="no reports"))
            + chart(f"{title}: how much of it does each tool find?", "Every definition was labeled before any tool ran, so misses count. "
                    "Where only a few items are dead, the line is long.",
                    KEY + rate_bars(found, interval, what="of dead code found", nothing="nothing dead")))


def _rows(languages: list[overview.Language], category: str, family: str) -> list[tuple[str, dict]]:
    out = []
    for lang in languages:
        for bench in lang.benches:
            for row in (maybe(Path(bench) / "significance.json") or {}).get("comparisons", []):
                if row["category"] == category and row.get("family") == family:
                    out.append((lang.label, row))
    return out


def _votes(row: dict) -> Counter:
    votes: Counter = Counter()
    for cell in (row.get("per_repo") or {}).values():
        if row["category"] == "security":
            (a, b), (c, d) = cell["skylos"], cell["other"]
            gap = a / b - c / d
        else:
            gap = cell["only_skylos_right"] - cell["only_other_right"]
        votes["ahead" if gap > 0 else "behind" if gap < 0 else "tied"] += 1
    return votes


def _what(label: str, row: dict) -> str:
    group = {"definition": "functions and classes", "import": "imports"}.get(row["group"])
    return f"{label}: Skylos vs {name(row['tool'])}" + (f", {group}" if group else "")


def _test_row(label: str, row: dict) -> str:
    if row["category"] == "security":
        counts = f"{row['skylos'][0]} of {row['skylos'][1]} vs {row['other'][0]} of {row['other'][1]}"
        empty = not (row["skylos"][1] and row["other"][1])
    else:
        counts = f"{row['only_skylos_right']} vs {row['only_other_right']}"
        empty = not (row["only_skylos_right"] or row["only_other_right"])
    better = row.get("better")
    ahead = "–" if better is None or empty else name(better)
    if empty:
        verdict = '<span class="verdict wait">Nothing to compare</span>'
    elif row.get("holds", row["significant"] and row["holds_across_repos"]):
        verdict = '<span class="verdict yes">Proven</span>'
    elif row["significant"]:
        verdict = '<span class="verdict no">Not proven</span><div class="muted small">beyond luck by finding, not by repository</div>'
    else:
        verdict = '<span class="verdict no">Not proven</span><div class="muted small">could be luck</div>'
    p = "–" if empty else f"{row['p_holm']:.4f}" if row["p_holm"] >= 0.0001 else "&lt;0.0001"
    repo_p = "–" if empty or row["p_repo_holm"] is None else f"{row['p_repo_holm']:.2f}"
    return (f'<tr><td class="wrap strong">{esc(_what(label, row))}</td><td>{counts}</td><td>{esc(ahead)}</td>'
            f'<td class="num">{p}</td><td class="num">{repo_p}</td><td class="wrap">{verdict}</td></tr>')


def _test_table(rows: list[tuple[str, dict]], category: str) -> str:
    counts = "Real findings" if category == "security" else "Only one tool right"
    return table(["Planned test" if rows and rows[0][1].get("family") == "primary" else "Comparison", counts, "Ahead", "p by finding"
                  if category == "security" else "p by item", "p by repository", "Result"], [_test_row(*row) for row in rows], {3, 4})


def proof_graph(languages: list[overview.Language], category: str) -> str:
    """The planned tests: who is ahead in each repository, then the p-values."""
    rows = _rows(languages, category, "primary")
    if not rows:
        return ""
    votes = [(_what(label, row), _votes(row), False) for label, row in rows]
    votes = [row for row in votes if row[1].total()]
    which = ("Only repositories where both tools have settled findings can be compared."
             if category == "security" else "Only repositories where exactly one of the two tools was right on something.")
    title = "Security: is the lead proven?" if category == "security" else "Dead code: is the lead proven?"
    graph = (f'<p class="chart-lead">In how many repositories is each tool ahead? <span class="muted">{which}</span></p>'
             + stacked_bars(VOTES, [("", votes)], first="")) if votes else ""
    return chart(title, HOW_TO_READ if category == "security" else HOW_TO_READ.replace("by finding", "by item"), graph + _test_table(rows, category))


def combined_claim(root: Path, result: dict, languages: dict[str, str], link: str) -> str:
    """One claim over several rounds, published before any tool ran on them: who is ahead per repository, then the two p-values."""
    votes, rows = [], []
    for part in result["rounds"]:
        tests = maybe(root / "groundtruth" / part["round"] / "significance.json") or {}
        row = next(r for r in tests["comparisons"]
                   if (r["category"], r.get("group"), r["tool"], r.get("family")) == ("dead_code", "definition", part["tool"], "primary"))
        label = f"{languages[part['round']]}: Skylos vs {name(part['tool'])}"
        votes.append((label, _votes(row), False))
        rows.append(f'<tr><td class="wrap strong">{esc(label)}</td><td>{part["only_skylos_right"]} vs {part["only_other_right"]}</td>'
                    f'<td>–</td><td class="num">–</td><td class="num">–</td><td class="wrap">–</td></tr>')
    total = Counter()
    for _, counts, _ in votes:
        total.update(counts)
    votes.append(("All together", total, True))
    p = f"{result['p']:.4f}" if result["p"] >= 0.0001 else "&lt;0.0001"
    verdict = ('<span class="verdict yes">Proven</span>' if result["holds"] else '<span class="verdict no">Not proven</span>'
               + ('<div class="muted small">beyond luck by item, not by repository</div>' if result["p"] < result["alpha"] else ""))
    rows.append(f'<tr><td class="wrap strong">All together</td><td>{result["only_skylos_right"]} vs {result["only_other_right"]}</td>'
                f'<td>{esc(name(result["ahead"]) if result["ahead"] == "skylos" else "The other tools")}</td><td class="num">{p}</td>'
                f'<td class="num">{result["p_repo"]:.3f}</td><td class="wrap">{verdict}</td></tr>')
    lead = ("Does Skylos make fewer mistakes than the main tool of each language, on functions, methods and classes? A mistake is calling live "
            f'code unused or missing unused code. This one claim over all three languages was <a href="{esc(link)}">published before any tool ran</a>. '
            "It needs both p-values under 0.05.")
    graph = ('<p class="chart-lead">In how many repositories is each tool ahead? <span class="muted">Only repositories where exactly one of the '
             "two tools was right on something.</span></p>" + stacked_bars(VOTES, [("", votes)], first=""))
    return chart("Dead code: all three languages in one test", lead,
                 graph + table(["Comparison", "Only one tool right", "Ahead", "p by item", "p by repository", "Result"], rows, {3, 4}))


def other_tests(languages: list[overview.Language], category: str) -> str:
    rows = _rows(languages, category, "secondary")
    what = "Security" if category == "security" else "Dead code"
    return chart(f"{what}: Skylos against every other tool",
                 "The plan makes no claim about these, so read them as a description, not proof. They are corrected as their own family.",
                 _test_table(rows, category)) if rows else ""


def security_by_place(languages: list[overview.Language]) -> str:
    """Skylos's findings by the kind of file they are in."""
    places = {"own": "The language's own code", "ci": "GitHub workflow files", "other": "Everything else (scripts, Docker, docs, other languages)"}
    found = {key: Counter() for key in places}
    for lang in languages:
        for bench in lang.benches:
            for item, final, flags in overview._round_security_rows(bench):
                if not any(flag["scanner"] == overview.SKYLOS for flag in flags):
                    continue
                path = item["file"].lower()
                place = "ci" if path.startswith(".github/") else "own" if path.endswith(overview.CODE_SUFFIXES[lang.label]) else "other"
                found[place][{"true_positive": "real", "false_positive": "false"}.get(final.get("label"), "open")] += 1
    rows = [(places[key], counts, False) for key, counts in found.items()]
    return chart("Which files do Skylos's findings come from?", "Number of findings. % real leaves out the ones not settled.",
                 stacked_bars(COUNTED, [("", rows)], first="Files", percent_of="% real"))


Round = tuple[str, str, Path]
EARLIER_BUILD = "skylos_frozen"


def _all_security(rounds: list[Round], skip_tags: bool = True) -> list[tuple[str, str, Path, str, str, str]]:
    """(language, Skylos version, round, repository, tool, verdict) for every location of every round, by one counting rule."""
    return [(lang, version, bench, repo, tool, verdict) for lang, version, bench in rounds
            for repo, tool, verdict in overview.round_security_items(bench, skip_tags=skip_tags) if tool != EARLIER_BUILD]


def _add_up(items, key) -> dict:
    out: dict = {}
    for item in items:
        out.setdefault(key(item), Counter())[item[5]] += 1
    return out


def _pair(counts: dict[str, Counter]) -> list[tuple]:
    return [_rate_row(tool, counts.get(tool, Counter())) for tool in (overview.SKYLOS, overview.SEMGREP)]


def _rate_text(c: Counter) -> str:
    return overview.share(c["real"], c["real"] + c["false"])


def all_rounds_security(rounds: list[Round], repos: dict[Path, int], under_review: set[Path]) -> str:
    items = _all_security(rounds)
    by_tool = _add_up(items, lambda i: i[4])
    ran: dict[str, list[str]] = {}
    for lang, _, _, _, tool, _ in items:
        if lang not in ran.setdefault(tool, []):
            ran[tool].append(lang)
    languages = list(dict.fromkeys(lang for lang, _, _ in rounds))
    rows = _best_first([_rate_row(tool, c, name(tool) + ("" if len(ran[tool]) == len(languages) else f" ({', '.join(ran[tool])})"))
                        for tool, c in by_tool.items()])
    real = _add_up([i for i in items if i[5] == "real"], lambda i: (i[4], i[3]))
    top = max((repo for tool, repo in real if tool == overview.SEMGREP), key=lambda repo: real[overview.SEMGREP, repo]["real"])
    without = _add_up([i for i in items if i[3] != top], lambda i: i[4])
    settled = _add_up([i for i in items if i[2] not in under_review], lambda i: i[4])
    sky, sem = by_tool[overview.SKYLOS], by_tool[overview.SEMGREP]
    tagged = _add_up(_all_security(rounds, skip_tags=False), lambda i: i[4])
    total = sum(repos.values())
    note = (f"{top} alone holds {real[overview.SEMGREP, top]['real']} of Semgrep's {sem['real']} real findings and "
            f"{real.get((overview.SKYLOS, top), Counter())['real']} of Skylos's {sky['real']}. "
            + (f"The labels of one Python round are under review; without that round Skylos is at {_rate_text(settled[overview.SKYLOS])} and Semgrep "
               f"at {_rate_text(settled[overview.SEMGREP])}. " if under_review else "")
            + f"With the GitHub Action tag findings counted too, Skylos is at {_rate_text(tagged[overview.SKYLOS])} and Semgrep at "
              f"{_rate_text(tagged[overview.SEMGREP])}. "
            + "No test was planned for this total, so it describes the rounds and proves nothing.")
    first = chart("Security, all rounds added up",
                  "Skylos is a mix of versions here, because each round tested the newest one. GitHub Actions used by a tag are left out of every round, "
                  "so some older rounds differ from their own published score.",
                  KEY + rate_bars([(f"All {total} repositories", rows), (f"Without one project, {top}", _pair(without))], interval,
                                  what="of findings are real") + f'<p class="chart-note">{esc(note)}</p>')
    versions = list(dict.fromkeys(version for _, version, _ in sorted(rounds, key=lambda r: [int(n) for n in r[1].split(".")])))
    count = lambda version: sum(repos[bench] for _, v, bench in rounds if v == version)
    by_version = chart("Security, version by version",
                       "Each version ran on its own fresh repositories, so compare Skylos with Semgrep inside a group. Semgrep hardly changed, yet its score "
                       "swings a lot: that is how much the choice of repositories matters.",
                       KEY + rate_bars([(f"Skylos {v}, {count(v)} repositories", _pair(_add_up([i for i in items if i[1] == v], lambda i: i[4])))
                                        for v in versions], interval, what="of findings are real"))
    by_language = chart("Security, all rounds by language", "The share of findings that are real.",
                        KEY + rate_bars([(f"{lang}, {sum(repos[b] for l, _, b in rounds if l == lang)} repositories",
                                          _pair(_add_up([i for i in items if i[0] == lang], lambda i: i[4]))) for lang in languages],
                                        interval, what="of findings are real"))
    return first + by_version + by_language
