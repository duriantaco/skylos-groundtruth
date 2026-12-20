"""The tabs that add up every language: overview, dead code and security.

Every number is read from the published score, label and key files. Only cohorts scored with the same Skylos version are
added together.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from groundtruth.action_tag_view import action_tag_view, is_action_tag, sampled_by, scoring_scope, view_dir
from groundtruth.score import TOOL_GROUPS
from viz import chart, esc, load, maybe, more, read_jsonl, share, stacked_bars, tiles, versus

SKYLOS = "skylos"
SEMGREP = "semgrep"
GROUPS = (("definition", "functions and classes"), ("import", "imports"))
OUTCOME = [("right", "Right", "right"), ("wrong", "False alarm", "wrong"), ("missed", "Missed", "missed")]
REAL = [("real", "Real", "right"), ("false", "False alarm", "wrong")]
AGREEMENT = [("agreed_real", "Both said real", "right"), ("split", "No agreement", "missed"), ("agreed_false", "Both said false", "wrong")]

# Plain names for the rules behind the most findings. The first match wins, so a location counts once.
KINDS = (
    ("GitHub Action not pinned to a commit", {"SKY-D292"}),
    ("File path built from outside input", {"SKY-D215"}),
    ("Request to a URL held in a variable", {"SKY-D216"}),
    ("Hidden Unicode characters", {"SKY-D260"}),
    ("SQL built from text", {"SKY-D211"}),
    ("Resource never closed (Go)", {"SKY-G260"}),
    ("Weak random numbers", {"SKY-D250"}),
    ("Package install runs scripts", {"SKY-D312"}),
    ("Workflow permissions missing or too wide", {"SKY-D291"}),
    ("Checkout leaves credentials behind", {"SKY-D293"}),
    ("File write that follows symlinks", {"SKY-D324"}),
    ("Unsafe model loading", {"SKY-D265"}),
    ("Hugging Face model not pinned", {"SKY-D345"}),
    ("Code run from text", {"SKY-D202"}),
    ("Hard-coded secret", {"SKY-S101"}),
    ("Go unsafe package", {"SKY-G206"}),
    ("HTML built from input (XSS)", {"SKY-D228", "SKY-D226"}),
)
TOP_REPOS = 8
# A finding is in the language's own code when its file has one of these endings; anything else in the same repositories
# (shell scripts, CI workflows, Dockerfiles, Kubernetes files, other languages) is scripts and config.
CODE_SUFFIXES = {
    "Python": (".py", ".pyi"),
    "TypeScript": (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs"),
    "Go": (".go",),
    "Rust": (".rs",),
}
WHERE = (("code", "Security in the language's own code"), ("other", "Security in scripts and config"))


def dead_counts(scored: dict | None) -> dict[tuple[str, str], Counter]:
    """Right, wrong and missed definitions per (tool, group), for the groups each tool checks."""
    out = {}
    for tool in (scored or {}).get("tools", []):
        for group, _ in GROUPS:
            cell = scored["results"].get(tool, {}).get(group, {}).get("all")
            if cell and group in TOOL_GROUPS.get(tool, ()):
                out[tool, group] = Counter(right=cell["reported_dead"], wrong=cell["reported_alive"],
                                           missed=cell["labeled_dead"] - cell["reported_dead"])
    return out


def tags_left_out(bench: Path) -> bool:
    """Round 4 on: the plan fixed before the draw leaves GitHub-Action tag findings out of every tool's score."""
    return "without action-tag" in str((maybe(bench / "plan.json") or {}).get("scoring", {}).get("security", ""))


def listed_only(bench: Path) -> bool:
    """Round 5 on: the plan counts only the findings a tool lists in its own output; Skylos review items are shown apart."""
    return scoring_scope(maybe(bench / "plan.json")).get("listed_only", False)


def round_security_counts(bench: Path) -> dict[str, Counter]:
    """Real and false findings per tool, the way the round's plan counts them."""
    if listed_only(bench):
        return {tool: Counter(real=row["real"], false=row["false"])
                for tool, row in round_tool_counts(bench).items()}
    if tags_left_out(bench) and (bench / "security" / "action-tags.json").exists():
        rows = load(bench / "security" / "action-tags.json")["tools"]
        counts = {}
        for tool, row in rows.items():
            real, total = row["without_action_tags"]
            counts[tool] = Counter(real=real, false=total - real)
        return counts
    return security_counts(maybe(bench / "security" / "precision.json"))


def round_security_split(bench: Path, suffixes: tuple[str, ...]) -> dict[tuple[str, str], Counter]:
    """Real and false findings per (tool, "code" or "other"), counted like round_security_counts."""
    out: dict[tuple[str, str], Counter] = {}
    for item, final, flags in _round_security_rows(bench):
        label = final.get("label")
        if label not in ("true_positive", "false_positive"):
            continue
        where = "code" if item["file"].lower().endswith(suffixes) else "other"
        verdict = "real" if label == "true_positive" else "false"
        for flag in flags:
            out.setdefault((flag["scanner"], where), Counter())[verdict] += 1
    return out


def _round_security_rows(bench: Path, skip_tags: bool | None = None):
    """Every labeled location as the round's plan counts it. skip_tags overrides the plan on GitHub Action tag findings."""
    security = view_dir(bench / "security")
    packet_path = security / "packet.jsonl"
    final_path = security / "merged" / "final_labels.jsonl"
    if not ((security / "key.json").exists() and packet_path.exists() and final_path.exists()):
        return
    packet = {row["item_id"]: row for row in read_jsonl(packet_path)}
    final = {row["item_id"]: row for row in read_jsonl(final_path)}
    listed = listed_only(bench)
    skip_tags = tags_left_out(bench) if skip_tags is None else skip_tags
    for item_id, item in load(security / "key.json")["items"].items():
        if skip_tags and is_action_tag(item):
            continue
        flags = item["flagged_by"]
        if listed:
            flags = [flag for flag in flags if flag.get("unlisted") is not True and sampled_by(item, flag["scanner"])]
        yield packet[item_id], final.get(item_id, {}), flags


def round_security_items(bench: Path, skip_tags: bool | None = None):
    """(repository, tool, "real" / "false" / "open") for every location a tool flagged that the round's plan counts."""
    for item, final, flags in _round_security_rows(bench, skip_tags):
        verdict = {"true_positive": "real", "false_positive": "false"}.get(final.get("label"), "open")
        for flag in flags:
            yield item["repo"], flag["scanner"], verdict


def round_tool_counts(bench: Path, skip_tags: bool | None = None) -> dict[str, Counter]:
    out: dict[str, Counter] = {}
    for _, tool, verdict in round_security_items(bench, skip_tags):
        out.setdefault(tool, Counter())[verdict] += 1
    return out


def round_repo_counts(bench: Path) -> dict[str, dict[str, Counter]]:
    out: dict[str, dict[str, Counter]] = {}
    for repo, tool, verdict in round_security_items(bench):
        out.setdefault(repo, {}).setdefault(tool, Counter())[verdict] += 1
    return out


def security_counts(precision: dict | None) -> dict[str, Counter]:
    out = {}
    for stratum in (precision or {}).get("strata", []):
        if stratum["category"] == "security":
            view = stratum["views"]["with_adjudication"]
            out[stratum["scanner"]] = Counter(real=view["tp"], false=view["fp"])
    return out


@dataclass
class Language:
    label: str
    anchor: str
    rival: str | None
    benches: list[Path]
    dead_names: dict[str, str]
    repos: int = 0
    definitions: int = 0
    dead: dict[tuple[str, str], Counter] = field(default_factory=dict)
    security: dict[str, Counter] = field(default_factory=dict)
    security_where: dict[tuple[str, str], Counter] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for bench in self.benches:
            run = maybe(bench / "run-manifest.json")
            self.repos += len(run["repo_cases"] if run else load(bench / "manifest.json")["cases"])
            self.definitions += (maybe(bench / "labeling" / "commitment.json") or {}).get("items", 0)
            for key, counts in dead_counts(maybe(bench / "results" / "deadcode-score.json")).items():
                self.dead.setdefault(key, Counter()).update(counts)
            for tool, counts in round_security_counts(bench).items():
                self.security.setdefault(tool, Counter()).update(counts)
            for key, counts in round_security_split(bench, CODE_SUFFIXES.get(self.label, ())).items():
                self.security_where.setdefault(key, Counter()).update(counts)

    def counts(self, tool: str | None, group: str) -> Counter:
        return self.dead.get((tool, group), Counter())


def _sum(counters) -> Counter:
    total: Counter = Counter()
    for counter in counters:
        total.update(counter)
    return total


def _skylos_dead(languages: list[Language]) -> Counter:
    return _sum(lang.counts(SKYLOS, group) for lang in languages for group, _ in GROUPS)


def _security_total(languages: list[Language], tool: str) -> Counter:
    return _sum(lang.security.get(tool, Counter()) for lang in languages)


def _action_totals(languages: list[Language]) -> dict[str, dict[str, Counter]]:
    """Security counts with the unpinned-Action findings as labeled, left out and all real, added over languages."""
    totals: dict[str, dict[str, Counter]] = {}
    for lang in languages:
        for bench in lang.benches:
            security = view_dir(bench / "security")
            if not ((security / "key.json").exists() and (security / "merged" / "final_labels.jsonl").exists()):
                return {}
            for tool, row in action_tag_view(security, listed_only=listed_only(bench))["tools"].items():
                for view in ("published", "without_action_tags", "action_tags_all_real"):
                    real, whole = row[view]
                    totals.setdefault(tool, {}).setdefault(view, Counter()).update(real=real, false=whole - real)
    return totals


def headline(languages: list[Language], secured: list[Language] | None = None, dead_note: str = "", security_note: str = "") -> str:
    """Dead code from languages, security from secured: the newest round that measured each, which can be different rounds."""
    secured = secured or languages
    dead = _skylos_dead(languages)
    reported, existing = dead["right"] + dead["wrong"], dead["right"] + dead["missed"]
    security = _security_total(secured, SKYLOS)
    checked = security["real"] + security["false"]
    views = _action_totals(secured).get(SKYLOS)
    swing = ""
    if views and all(tags_left_out(b) for lang in secured for b in lang.benches):
        swing = '. <a href="#security">GitHub Action tag findings left out</a>, as the plan fixed before the draw'
    elif views:
        low, high = (views[v] for v in ("without_action_tags", "action_tags_all_real"))
        swing = (f'. <a href="#security">{share(low["real"], low.total())} to {share(high["real"], high.total())}</a> '
                 "depending on one open question")
    return tiles([
        ("When Skylos says “unused”, it is right", share(dead["right"], reported), f'{dead["right"]} of {reported} reports{dead_note}'),
        ("Dead code that Skylos finds", share(dead["right"], existing), f'{dead["right"]} of {existing} dead items{dead_note}'),
        ("Skylos security findings that are real", share(security["real"], checked), f'{security["real"]} of {checked} findings{security_note}{swing}'),
    ])


def scorecard(languages: list[Language], note: str = "") -> str:
    rows = []
    for lang in languages:
        sky = lang.counts(SKYLOS, "definition")
        pairs = [("Skylos", sky, True)]
        if lang.rival and (lang.rival, "definition") in lang.dead:
            pairs.append((lang.dead_names[lang.rival].rsplit(" ", 1)[0], lang.counts(lang.rival, "definition"), False))
        right = versus([(n, c["right"], c["right"] + c["wrong"], em) for n, c, em in pairs])
        found = versus([(n, c["right"], c["right"] + c["missed"], em) for n, c, em in pairs])
        rows.append(
            f'<tr><th scope="row"><a href="#{esc(lang.anchor)}">{esc(lang.label)}</a><span class="muted">{lang.repos} repos</span></th>'
            f'<td data-label="“Unused” reports that are right">{right}</td><td data-label="Dead code found">{found}</td></tr>')
    return chart(
        f"Dead code, latest round of each language{note}",
        "Functions, methods and classes: Skylos against the usual tool. Longer is better.",
        '<div class="bar-scroll"><table class="scorecard"><thead><tr><th></th><th>“Unused” reports that are right</th>'
        f'<th>Dead code found</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def security_scorecard(languages: list[Language], note: str = "") -> str:
    rows = []
    for lang in languages:
        security = ""
        for where, title in WHERE:
            sec = [(n, lang.security_where.get((tool, where), Counter()), em) for n, tool, em in (("Skylos", SKYLOS, True), ("Semgrep", SEMGREP, False))]
            cell = versus([(n, c["real"], c.total(), em) for n, c, em in sec]) if lang.security_where else ""
            security += f'<td data-label="{esc(title)}: findings that are real">{cell or "–"}</td>'
        rows.append(
            f'<tr><th scope="row"><a href="#{esc(lang.anchor)}">{esc(lang.label)}</a><span class="muted">{lang.repos} repos</span></th>'
            f'{security}</tr>')
    return chart(
        f"Security, latest round of each language{note}",
        "Findings that are real, Skylos against Semgrep. A language's row holds every file in its repositories, so it is split: the "
        "language's own source files, and the shell scripts, CI, Docker, Kubernetes and other files next to them. Longer is better.",
        '<div class="bar-scroll"><table class="scorecard"><thead><tr><th></th><th>In the language’s own code: real</th><th>In scripts and config: real</th>'
        f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def _with_total(rows: list, total: Counter) -> list:
    return [("", [("All languages", total, True)]), ("", rows)] if len(rows) > 1 else [("", rows)]


def dead_totals(languages: list[Language], note: str = "") -> str:
    rows = [(lang.label, _sum(lang.counts(SKYLOS, g) for g, _ in GROUPS), False) for lang in languages]
    return chart("Skylos dead code, added up", f"Functions, methods, classes and imports. {note}",
                 stacked_bars(OUTCOME, _with_total(rows, _skylos_dead(languages)), first="Language", percent_of="% right"))


def security_totals(languages: list[Language], note: str = "", tool: str = SKYLOS, name: str = "Skylos") -> str:
    rows = [(lang.label, lang.security.get(tool, Counter()), False) for lang in languages]
    return chart(f"{name} security findings, added up", f"Every place it flagged. {note}",
                 stacked_bars(REAL, _with_total(rows, _security_total(languages, tool)), first="Language", percent_of="% real"))


def dead_groups(dead: dict[tuple[str, str], Counter], names: dict[str, str], prefix: str = "") -> list:
    """Bar chart groups, one per kind of definition, best tool first."""
    groups = []
    for group, title in GROUPS:
        rows = [(names.get(tool, tool), counts, tool == SKYLOS) for (tool, counted), counts in dead.items() if counted == group]
        if any(counts.total() for _, counts, _ in rows):
            rows.sort(key=lambda row: (-(row[1]["right"] / max(1, row[1]["right"] + row[1]["wrong"])), -row[1]["right"]))
            groups.append((prefix + title if prefix else title.capitalize(), rows))
    return groups


def dead_code_by_tool(title: str, groups: list) -> str:
    return chart(title,
                 "<strong>Right</strong>: reported and really unused. <strong>False alarm</strong>: reported but used, so deleting it "
                 "breaks something. <strong>Missed</strong>: unused and not reported.",
                 stacked_bars(OUTCOME, groups, first="Tool", percent_of="% right"))


def security_by_tool(rows: list) -> str:
    rows = sorted(rows, key=lambda row: -(row[1]["real"] / max(1, row[1].total())))
    return chart("Every tool", "Every place a tool flagged. Nobody can label every line, so what the tools missed is unknown.",
                 stacked_bars(REAL, [("", rows)], first="Tool", percent_of="% real"))


def dead_code(languages: list[Language], note: str) -> str:
    groups = [group for lang in languages for group in dead_groups(lang.dead, lang.dead_names, f"{lang.label}: ")]
    return dead_totals(languages, note) + dead_code_by_tool("Every tool, every language", groups)


def _skylos_items(languages: list[Language], include_open: bool = False):
    """(language, repository, rule ids, real, how the two labelers voted) for each location Skylos flagged that the score counts.

    Open claims are left out unless include_open is set, and so are GitHub-Action tag claims where the round's plan leaves them out."""
    for lang in languages:
        for bench in lang.benches:
            for item, final, flags in _round_security_rows(bench):
                label = final.get("label")
                if not include_open and label not in ("true_positive", "false_positive"):
                    continue
                rules = {rule for flag in flags if flag["scanner"] == SKYLOS for rule in flag["rule_ids"]}
                if rules:
                    yield lang, item["repo"], rules, label == "true_positive", final.get("provenance") == "unanimous_ai"


def _kind(rules: set[str]) -> str:
    return next((name for name, ids in KINDS if ids & rules), "Everything else")


def _tally(pairs) -> dict[str, Counter]:
    out: dict[str, Counter] = {}
    for key, real in pairs:
        out.setdefault(key, Counter())["real" if real else "false"] += 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1].total()))


def security_by_kind(languages: list[Language]) -> str:
    kinds = _tally((_kind(rules), real) for _, _, rules, real, _ in _skylos_items(languages))
    if not kinds:
        return ""
    rest = kinds.pop("Everything else", None)
    rows = [(name, counts, False) for name, counts in kinds.items()] + ([("Everything else", rest, False)] if rest else [])
    total = _sum(counts for _, counts, _ in rows).total()
    top = rows[:2]
    lead = (f"“{esc(top[0][0])}” and “{esc(top[1][0])}” make up "
            f"{share(sum(c.total() for _, c, _ in top), total)} of it.") if len(top) == 2 else ""
    return chart("What Skylos flagged", lead, stacked_bars(REAL, [("", rows)], first="Kind of finding", percent_of="% real"))


def security_by_repo(languages: list[Language]) -> str:
    repos = _tally(((lang.label, repo), real) for lang, repo, _, real, _ in _skylos_items(languages))
    if not repos:
        return ""
    ranked = list(repos.items())
    rows = [(f"{repo.split('/')[0]}/{repo.split('/')[1]}", counts, False) for (_, repo), counts in ranked[:TOP_REPOS]]
    rest = _sum(counts for _, counts in ranked[TOP_REPOS:])
    others = sum(lang.repos for lang in languages) - len(rows)
    if others:
        rows.append((f"The other {others} repositories", rest, False))
    five = sum(counts.total() for _, counts in ranked[:5])
    return chart("Where they came from",
                 f"Five repositories produced {share(five, sum(c.total() for c in repos.values()))} of Skylos's findings, so one noisy project "
                 "can move the whole score.", stacked_bars(REAL, [("", rows)], first="Repository", percent_of="% real"))


def security_agreement(languages: list[Language]) -> str:
    rows, total = [], Counter()
    for lang in languages:
        counts: Counter = Counter()
        for item_lang, _, _, real, agreed in _skylos_items([lang], include_open=True):
            counts["split" if not agreed else "agreed_real" if real else "agreed_false"] += 1
        if counts:
            rows.append((lang.label, counts, False))
            total.update(counts)
    if not rows:
        return ""
    return chart("How sure are the labels?",
                 f"Two AIs labeled every finding. On {share(total['split'], total.total())} of Skylos's they did not agree, or one was unsure, and "
                 + ("a third AI decided alone." if any((b / "security" / "adjudicator-prompt.txt").exists() for lang in languages for b in lang.benches)
                    else "the finding stays open, not counted, until the maintainer decides."), stacked_bars(AGREEMENT, _with_total(rows, total), first="Language", each_row_full=True))


def security_question(languages: list[Language]) -> str:
    totals = _action_totals(languages)
    if SKYLOS not in totals or SEMGREP not in totals:
        return ""
    settled = all(tags_left_out(b) for lang in languages for b in lang.benches)
    titles = (("without_action_tags", "Leave those findings out"), ("published", "As the AIs labeled them" if settled else "As published"),
              ("action_tags_all_real", "Count them all as real"))
    groups = [(title, [("Skylos", totals[SKYLOS][view], True), ("Semgrep", totals[SEMGREP][view], False)]) for view, title in titles]
    count = totals[SKYLOS]["action_tags_all_real"].total() - totals[SKYLOS]["without_action_tags"].total()
    low, high = totals[SKYLOS]["without_action_tags"], totals[SKYLOS]["action_tags_all_real"]
    if settled:
        mid = totals[SKYLOS]["published"]
        return chart(
            "GitHub Actions used by a tag are left out",
            f"{count} of Skylos's findings say a GitHub Action is used by a tag such as <code>@v4</code> instead of a fixed commit. The plan, "
            f"fixed before the draw, leaves such findings out for every tool. Counted as the AIs labeled them, Skylos would score "
            f"{share(mid['real'], mid.total())}; counted all as real, {share(high['real'], high.total())}.",
            stacked_bars(REAL, [(title, rows) for title, rows in groups], first="Tool", percent_of="% real"))
    return chart(
        "One open question decides the security score",
        f"{count} of Skylos's findings say a GitHub Action is used by a tag such as <code>@v4</code>, which can be moved, instead of a fixed commit. "
        f"The labeling rules never said if that counts, and the AIs disagreed. Skylos scores {share(low['real'], low.total())} or "
        f"{share(high['real'], high.total())} depending on the answer. Semgrep moves the same way.",
        stacked_bars(REAL, groups, first="Tool", percent_of="% real"))


def security(languages: list[Language], caution: str, note: str) -> str:
    return (caution + security_question(languages) + security_totals(languages, note) + security_by_kind(languages)
            + security_by_repo(languages) + security_agreement(languages)
            + more("The same for Semgrep", security_totals(languages, note, SEMGREP, "Semgrep")))


def every_finding_counted(bench: Path) -> dict[str, Counter]:
    """The score of a listed-findings-only round with the findings a tool keeps apart counted as well."""
    rows = (maybe(bench / "security" / "action-tags.json") or {}).get("tools", {}) if listed_only(bench) else {}
    return {tool: Counter(real=row["without_action_tags"][0], false=row["without_action_tags"][1] - row["without_action_tags"][0])
            for tool, row in rows.items() if row.get("unlisted_items")}


def overview(languages: list[Language], takeaways: list[str], note: str) -> str:
    points = f'<ul class="takeaways">{"".join(f"<li>{point}</li>" for point in takeaways)}</ul>' if takeaways else ""
    return headline(languages) + points + scorecard(languages) + dead_totals(languages, note) + security_totals(languages, note)
