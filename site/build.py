#!/usr/bin/env python3
"""Render docs/index.html from site/status.json and the frozen benchmark files of every round."""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from groundtruth.score import TOOL_GROUPS
from groundtruth.significance import better_tool

ROUND_1 = ROOT / "groundtruth" / "py-2026-12"
REPO = "duriantaco/skylos-groundtruth"
STATE_TEXT = {"done": "Done", "in_progress": "In progress", "pending": "Not started"}
BASELINE = "skylos"

TOOL_NAMES = {
    "skylos": "Skylos 5.11.0",
    "vulture": "Vulture 2.16",
    "ruff_dead": "Ruff 0.17.6 (F401)",
    "deadcode": "deadcode 2.7.0",
    "dead": "dead 2.1.0",
    "pylint_dead": "pylint 4.1.5 (W0611)",
    "knip": "Knip",
    "go_deadcode": "go deadcode",
}
SECURITY_NAMES = {
    "skylos": "Skylos 5.11.0",
    "codeql": "CodeQL 2.27.6",
    "semgrep": "Semgrep 1.188.0 (p/default)",
    "semgrep_audit": "Semgrep 1.188.0 (p/security-audit)",
    "bandit": "Bandit 1.9.4",
    "ruff": "Ruff 0.17.6 (S rules)",
    "dlint": "dlint 0.17.0",
    "gosec": "gosec",
}
PLAN_TOOL_TITLES = {
    "vulture": "Vulture", "ruff_dead": "Ruff F401", "deadcode": "deadcode", "dead": "dead", "pylint_dead": "pylint W0611",
    "knip": "Knip", "go_deadcode": "go deadcode",
    "semgrep": "Semgrep", "semgrep_audit": "Semgrep", "codeql": "CodeQL", "bandit": "Bandit", "ruff": "Ruff S rules",
    "dlint": "dlint", "gosec": "gosec",
}
GROUP_TITLES = {"definition": "Functions, methods and classes", "import": "Imports"}
GROUP_SHORT = {"definition": "Definitions", "import": "Imports"}
KIND_LABELS = {
    "function": "Functions",
    "method": "Methods",
    "class": "Classes",
    "type": "Types",
    "export": "Exports",
    "import": "Imports",
}
_VERSION_RE = re.compile(r"\b(v?\d+(?:\.\d+)+)\b")


def _extract_version(spec: str) -> str:
    match = _VERSION_RE.search(spec)
    return match.group(1) if match else spec.strip()


def _format_tool_name(category: str, key: str, spec: str) -> str:
    ver = _extract_version(spec)
    if key == "skylos":
        return f"Skylos {spec.strip()}"
    if category == "dead_code":
        templates = {
            "vulture": f"Vulture {ver}",
            "ruff_dead": f"Ruff {ver} (F401)",
            "deadcode": f"deadcode {ver}",
            "dead": f"dead {ver}",
            "pylint_dead": f"pylint {ver} (W0611)",
            "knip": f"Knip {ver}",
            "go_deadcode": f"go deadcode {ver}",
        }
        return templates.get(key, f"{PLAN_TOOL_TITLES.get(key, key)} {ver}".strip())
    templates = {
        "codeql": f"CodeQL {ver}",
        "semgrep": f"Semgrep {ver} (p/default)",
        "semgrep_audit": f"Semgrep {ver} (p/security-audit)",
        "bandit": f"Bandit {ver}",
        "ruff": f"Ruff {ver} (S rules)",
        "dlint": f"dlint {ver}",
        "gosec": f"gosec {ver}",
    }
    return templates.get(key, f"{PLAN_TOOL_TITLES.get(key, key)} {ver}".strip())


def _round_skylos_version(bench: Path, round_cfg: dict | None = None) -> str:
    addendum = _maybe(bench / "TOOLS-ADDENDUM.json") or {}
    if isinstance(addendum.get("skylos"), dict) and addendum["skylos"].get("version"):
        return str(addendum["skylos"]["version"])
    if round_cfg and round_cfg.get("skylos_version"):
        return str(round_cfg["skylos_version"])
    plan = _maybe(bench / "plan.json")
    if plan and isinstance(plan.get("tools", {}).get("skylos"), dict):
        return str(plan["tools"]["skylos"].get("version", ""))
    frozen = _maybe(bench / "FROZEN.json")
    if frozen and isinstance(frozen.get("skylos"), dict):
        return str(frozen["skylos"].get("version", ""))
    return "5.11.0"


def _round_tool_names(bench: Path, round_cfg: dict | None = None) -> tuple[dict[str, str], dict[str, str]]:
    dead = dict(TOOL_NAMES)
    sec = dict(SECURITY_NAMES)
    sky_ver = _round_skylos_version(bench, round_cfg)
    dead["skylos"] = f"Skylos {sky_ver}"
    sec["skylos"] = f"Skylos {sky_ver}"
    plan = _maybe(bench / "plan.json")
    if plan:
        tools = plan.get("tools") or {}
        for key, spec in (tools.get("dead_code") or {}).items():
            dead[key] = _format_tool_name("dead_code", key, str(spec))
        for key, spec in (tools.get("security") or {}).items():
            sec[key] = _format_tool_name("security", key, str(spec))
    else:
        frozen = _maybe(bench / "FROZEN.json") or {}
        other = frozen.get("other_tools") or {}
        if "vulture" in other:
            dead["vulture"] = _format_tool_name("dead_code", "vulture", str(other["vulture"]))
        if "ruff" in other:
            dead["ruff_dead"] = _format_tool_name("dead_code", "ruff_dead", str(other["ruff"]))
            sec["ruff"] = _format_tool_name("security", "ruff", str(other["ruff"]))
        if "bandit" in other:
            sec["bandit"] = _format_tool_name("security", "bandit", str(other["bandit"]))
        if "semgrep" in other:
            sec["semgrep"] = _format_tool_name("security", "semgrep", str(other["semgrep"]))
            sec["semgrep_audit"] = _format_tool_name("security", "semgrep_audit", str(other["semgrep"]))
    addendum = _maybe(bench / "TOOLS-ADDENDUM.json") or {}
    if isinstance(addendum.get("codeql"), dict) and addendum["codeql"].get("version"):
        sec["codeql"] = _format_tool_name("security", "codeql", str(addendum["codeql"]["version"]))
    for key, spec in (addendum.get("dead_code") or {}).items():
        dead[key] = _format_tool_name("dead_code", key, str(spec))
    for key, spec in (addendum.get("security") or {}).items():
        sec[key] = _format_tool_name("security", key, str(spec))
    return dead, sec


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _maybe(path: Path):
    return _load(path) if path.exists() else None


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _time(value: str) -> str:
    return f"{value[:10]} {value[11:16]} UTC" if value else ""


def _pct(value: float) -> str:
    return f"{value:.0%}"


def _p(value: float) -> str:
    return f"{value:.4f}" if value >= 0.0001 else "<0.0001"


def _release_link(tag: str) -> str:
    return f'<a href="https://github.com/{REPO}/releases/tag/{_e(tag)}"><code>{_e(tag)}</code></a>'


def _steps(steps: list[dict]) -> str:
    rows = []
    for step in steps:
        state = step["state"]
        release = step.get("release")
        extra = ""
        if release and state == "done":
            extra = f'<div class="rel">Release {_release_link(release)}</div>'
        elif release:
            extra = f'<div class="rel muted">Release <code>{_e(release)}</code> (not published yet)</div>'
        rows.append(
            f'<li class="step {state}"><span class="dot" aria-hidden="true"></span>'
            f'<div class="body"><div class="head"><span class="name">{_e(step["name"])}</span>'
            f'<span class="state">{STATE_TEXT[state]}</span>'
            f'<span class="when">{_e(_time(step.get("time", "")))}</span></div>'
            f'<p>{_e(step["detail"])}</p>{extra}</div></li>'
        )
    return '<ol class="steps">' + "".join(rows) + "</ol>"


def _notes(notes: list[str]) -> str:
    return f'<ul class="notes">{"".join(f"<li>{note}</li>" for note in notes)}</ul>' if notes else ""


def _table(head: list[str], rows: list[str], numeric: set[int] = frozenset()) -> str:
    cells = "".join(f"<th{' class=num' if i in numeric else ''}>{h}</th>" for i, h in enumerate(head))
    return f'<div class="scroll"><table><thead><tr>{cells}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def _tip(lines: list[str]) -> str:
    return f'tabindex="0" data-tip="{_e(chr(10).join(lines))}" aria-label="{_e(". ".join(lines))}"'


def _forest_row(name: str, rate: dict, what: str, emphasis: bool) -> str:
    cls = "fp-row em" if emphasis else "fp-row"
    if not rate["total"]:
        return (f'<div class="{cls}"><span class="fp-name">{_e(name)}</span>'
                f'<span class="fp-plot"><span class="fp-none">nothing to score</span></span></div>')
    low, high = rate["ci95"]
    tip = _tip([f"{_pct(rate['rate'])} {what}", name,
                f"{rate['successes']} of {rate['total']} · 95% interval {_pct(low)}–{_pct(high)}"])
    return (
        f'<div class="{cls}" {tip}><span class="fp-name">{_e(name)}</span><span class="fp-plot">'
        f'<span class="fp-ci" style="left:{low * 100:.2f}%;width:{(high - low) * 100:.2f}%"></span>'
        f'<span class="fp-dot" style="left:{rate["rate"] * 100:.2f}%"></span></span></div>'
    )


def _forest(title: str, what: str, rows: list[tuple[str, dict, bool]]) -> str:
    ticks = "".join(f'<span style="left:{t}%">{t}%</span>' for t in (0, 25, 50, 75, 100))
    body = "".join(_forest_row(name, rate, what, emphasis) for name, rate, emphasis in rows)
    return (f'<div class="panel"><div class="panel-title">{_e(title)}</div>{body}'
            f'<div class="fp-axis" aria-hidden="true"><span></span><span class="fp-ticks">{ticks}</span></div></div>')


FOREST_KEY = ('<div class="viz-legend"><span><span class="key-dot"></span>Measured rate: further right is better</span>'
              '<span><span class="key-line"></span>95% interval: longer means fewer reports to judge by, so less '
              "certain, not better or worse. Overlapping lines can be chance</span></div>")


def _figure(caption: str, body: str, legend: str = "") -> str:
    return f'<figure class="viz"><figcaption>{caption}</figcaption>{legend}{body}</figure>'


def _deadcode_rows(scored: dict, group: str, metric: str, tool_names: dict[str, str]) -> list[tuple[str, dict, bool]]:
    rows = []
    for tool in scored["tools"]:
        cell = scored["results"].get(tool, {}).get(group, {}).get("all")
        if cell and group in TOOL_GROUPS.get(tool, ()):
            rows.append((tool_names.get(tool, tool), cell[metric], tool == BASELINE))
    return rows


def _deadcode(bench: Path, notes: list[str], tool_names: dict[str, str] | None = None) -> str:
    score_path = bench / "results" / "deadcode-score.json"
    if not score_path.exists():
        return ('<p class="muted">No tool has run on these repositories yet. The labels are published first, so the '
                "results cannot shape them.</p>")
    names = tool_names or _round_tool_names(bench)[0]
    scored = _load(score_path)
    out = ['<h4>Dead code</h4><p class="muted">Precision: of the definitions a tool reports, the share labeled dead. '
           "Recall: of the definitions labeled dead, the share a tool reports. In the charts the dot is the measured "
           "rate and the line its 95% interval, the range of true rates that fit what was seen; Skylos is in blue. "
           "Hover or focus a row for the counts, which are also in the table under each chart.</p>"]
    for group in ("definition", "import"):
        chart_prec = _deadcode_rows(scored, group, "precision", names)
        chart_rec = _deadcode_rows(scored, group, "recall", names)
        if not chart_prec:
            continue
        panels = _forest("Precision", "precision", chart_prec) + _forest("Recall", "recall", chart_rec)
        out.append(_figure(f'<span class="cap-title">{_e(GROUP_TITLES[group])}</span>',
                           f'<div class="panels">{panels}</div>', FOREST_KEY))
        rows = []
        for tool in scored["tools"]:
            cell = scored["results"].get(tool, {}).get(group, {}).get("all")
            if cell and group in TOOL_GROUPS.get(tool, ()):
                rows.append(f"<tr><td>{_e(names.get(tool, tool))}</td>"
                            f"{_rate_cell(cell['precision'])}{_rate_cell(cell['recall'])}</tr>")
        out.append(_table(["Tool", "Precision", "Recall"], rows, {1, 2}))
        out.append(_sensitivity(bench, group, names))
    return "".join(out) + _notes(notes)


SENSITIVITY = {
    "import": ("without-duplicate-imports", "duplicate-imports.json",
               "imports whose name another import also binds"),
    "definition": ("without-documented-names", "documented-names.json",
                   "definitions named as code in their repository's own docs"),
}


def _sensitivity(bench: Path, group: str, tool_names: dict[str, str] | None = None) -> str:
    suffix, list_file, what = SENSITIVITY[group]
    scored = _maybe(bench / "results" / f"deadcode-score-{suffix}.json")
    listed = _maybe(bench / list_file)
    if scored is None or listed is None:
        return ""
    names = tool_names or _round_tool_names(bench)[0]
    count = sum(len(items) for key, items in listed.items() if key == bench.name)
    rows = []
    for tool in scored["tools"]:
        cell = scored["results"].get(tool, {}).get(group, {}).get("all")
        if cell and group in TOOL_GROUPS.get(tool, ()):
            rows.append(f"<tr><td>{_e(names.get(tool, tool))}</td>"
                        f"{_rate_cell(cell['precision'])}{_rate_cell(cell['recall'])}</tr>")
    link = f"https://github.com/{REPO}/blob/main/groundtruth/{bench.name}/{list_file}"
    return (f'<p class="muted">The same, with the {count} <a href="{_e(link)}">{_e(what)}</a> left out, a list '
            "fixed from the source before any tool ran:</p>" + _table(["Tool", "Precision", "Recall"], rows, {1, 2}))


def _rate_cell(rate: dict) -> str:
    if not rate["total"]:
        return '<td class="num muted">–</td>'
    low, high = rate["ci95"]
    return (f'<td class="num"><span class="strong">{_pct(rate["rate"])}</span> '
            f'<span class="muted">{rate["successes"]}/{rate["total"]} · {_pct(low)}–{_pct(high)}</span></td>')


UNDER_REVIEW = '<span class="verdict wait">Under review</span>'


def _security_under_review(rnd: dict | None) -> bool:
    return bool((rnd or {}).get("security_under_review"))


def _action_tags(bench: Path, names: dict[str, str]) -> str:
    """Precision with the unpinned-GitHub-Action findings as published, left out, and all counted as real."""
    view = _maybe(bench / "security" / "action-tags.json")
    if view is None:
        return ""

    def cell(counts: list[int]) -> str:
        real, total = counts
        return f'<td class="num">{_pct(real / total)} <span class="muted">{real}/{total}</span></td>' if total else '<td class="num">–</td>'

    rows = [
        f'<tr><td>{_e(names.get(tool, tool))}</td><td class="num">{row["action_tag_items"]}</td>'
        + cell(row["published"]) + cell(row["without_action_tags"]) + cell(row["action_tags_all_real"]) + "</tr>"
        for tool, row in view["tools"].items() if row["action_tag_items"]
    ]
    votes = ", ".join(f"{_e(name.capitalize())} called {real} of {total} real" for name, (real, total) in view["labelers"].items())
    return (
        "<h4>The GitHub Action question, shown each way</h4>"
        '<p class="muted">Is <code>uses: owner/action@v4</code>, a tag that can be moved instead of a fixed commit, a '
        f"real weakness? The rubric does not say, and the labelers split: {votes}. Tools without such findings are "
        "not listed, because nothing changes for them.</p>"
        + _table(["Tool", "Such findings", "As published", "Left out", "All counted as real"], rows, {1, 2, 3, 4})
    )


def _security(
    bench: Path,
    waiting: str,
    notes: list[str],
    sec_names: dict[str, str] | None = None,
    caution: str = "",
) -> str:
    path = bench / "security" / "precision.json"
    if not path.exists():
        return f'<h4>Security</h4><p class="muted">{_e(waiting)}</p>'
    names = sec_names or _round_tool_names(bench)[1]
    strata = [s for s in _load(path)["strata"] if s["category"] == "security"]
    strata.sort(key=lambda s: -(s["views"]["with_adjudication"]["precision"] or 0))
    chart, rows = [], []
    for stratum in strata:
        view = stratum["views"]["with_adjudication"]
        total = view["tp"] + view["fp"]
        rate = {"successes": view["tp"], "total": total, "rate": view["precision"] or 0.0,
                "ci95": [view["ci95_low"], view["ci95_high"]]}
        name = names.get(stratum["scanner"], stratum["scanner"])
        chart.append((name, rate, stratum["scanner"] == BASELINE))
        rows.append(f'<tr><td>{_e(name)}</td><td class="num">{stratum["distinct_claims"]}</td>{_rate_cell(rate)}'
                    f'<td class="num">{sum(view["excluded"].values())}</td></tr>')
    return (
        "<h4>Security</h4>" + (f'<p class="notice">{caution}</p>' if caution else "")
        + '<p class="muted">Every location any tool flagged, labeled blind. Precision: the share '
        "labeled a real weakness. Recall cannot be measured: nobody labeled every line for vulnerabilities.</p>"
        + _figure('<span class="cap-title">Security precision</span>',
                  f'<div class="panels one">{_forest("Precision", "precision", chart)}</div>', FOREST_KEY)
        + _table(["Tool", "Locations flagged", "Precision", "Unsure, not counted"], rows, {1, 2, 3})
        + _action_tags(bench, names)
        + _notes(notes)
    )


def _comparison_name(row: dict, tool_names: dict[str, str] | None = None, sec_names: dict[str, str] | None = None) -> str:
    dead = tool_names or TOOL_NAMES
    sec = sec_names or SECURITY_NAMES
    names = {**sec, **dead} if row["category"] == "dead_code" else sec
    return names.get(row["tool"], row["tool"])


def _disagreement_chart(rows: list[dict], tool_names: dict[str, str] | None = None, sec_names: dict[str, str] | None = None) -> str:
    dead = [r for r in rows if r["category"] == "dead_code"]
    if not dead:
        return ""
    scale = max(1, *(max(r["only_skylos_right"], r["only_other_right"]) for r in dead))
    body = []
    for row in dead:
        other = _comparison_name(row, tool_names, sec_names)
        sky, oth = row["only_skylos_right"], row["only_other_right"]
        tag = f'{row["hypothesis"]} · ' if row.get("hypothesis") else ""
        label = f"{tag}{GROUP_SHORT[row['group']]} vs {other}"
        tip = _tip([f"{sky} to {oth}", f"{GROUP_SHORT[row['group']]}: Skylos vs {other}",
                    f"Skylos right, {other} wrong: {sky} · {other} right, Skylos wrong: {oth}",
                    f"p = {_p(row['p'])}, corrected {_p(row['p_holm'])}"])
        left = f'<span class="dv-bar" style="width:calc((100% - 2.6em) * {oth / scale:.4f})"></span>' if oth else ""
        right = f'<span class="dv-bar" style="width:calc((100% - 2.6em) * {sky / scale:.4f})"></span>' if sky else ""
        body.append(
            f'<div class="dv-row" {tip}><span class="dv-name">{_e(label)}</span><span class="dv-plot">'
            f'<span class="dv-half dv-l"><span class="dv-num">{oth}</span>{left}</span>'
            f'<span class="dv-half dv-r">{right}<span class="dv-num">{sky}</span></span></span></div>'
        )
    legend = ('<div class="viz-legend"><span><span class="sw other"></span>The other tool right, Skylos wrong</span>'
              '<span><span class="sw accent"></span>Skylos right, the other tool wrong</span></div>')
    return _figure(
        '<span class="cap-title">Where two tools disagree on a definition, who is right?</span>'
        '<span class="muted"> Definitions both tools get right, or both get wrong, say nothing about which is '
        "better, so the tests use only these.</span>",
        "".join(body), legend)


def _stats_rows(rows: list[dict], tool_names: dict[str, str] | None = None, sec_names: dict[str, str] | None = None) -> list[str]:
    out = []
    for row in rows:
        tool = _e(_comparison_name(row, tool_names, sec_names))
        tag = f'<span class="strong">{_e(row["hypothesis"])}</span> · ' if row.get("hypothesis") else ""
        if row["category"] == "dead_code":
            what = f"{tag}Dead {GROUP_SHORT[row['group']].lower()}: Skylos vs {tool}"
            counts = f"{row['only_skylos_right']} vs {row['only_other_right']}"
        else:
            what = f"{tag}Security precision: Skylos vs {tool}"
            counts = f"{row['skylos'][0]}/{row['skylos'][1]} vs {row['other'][0]}/{row['other'][1]}"
        better = row.get("better", better_tool(row))
        better_text = "–" if better is None else ("Skylos" if better == BASELINE else tool)
        verdict = '<span class="strong">yes</span>' if row["significant"] else '<span class="muted">no</span>'
        across = '<span class="strong">yes</span>' if row.get("holds_across_repos") else '<span class="muted">no</span>'
        repo_p = row.get("p_repo_holm")
        out.append(
            f"<tr><td class=wrap>{what}</td><td>{_e(counts)}</td><td>{better_text}</td><td class=num>{_p(row['p'])}</td>"
            f"<td class=num>{_p(row['p_holm'])}</td><td>{verdict}</td>"
            f"<td class=num>{'–' if repo_p is None else f'{repo_p:.2f}'}</td><td>{across}</td></tr>"
        )
    return out


STATS_HEAD = ["Comparison", "Counts", "Ahead", "p", "p, corrected", "Beyond chance", "Repo-level p", "Across repos"]
COUNTS_NOTE = ("Counts: for dead code, definitions only Skylos gets right vs definitions only the other tool gets right; "
               "for security, each tool's real findings out of its labeled findings.")


def _significance(
    bench: Path,
    notes: list[str],
    tool_names: dict[str, str] | None = None,
    sec_names: dict[str, str] | None = None,
) -> str:
    result = _maybe(bench / "significance.json")
    if result is None:
        return ""
    dead, sec = (tool_names, sec_names) if (tool_names and sec_names) else _round_tool_names(bench)
    rows = result["comparisons"]
    chart = _disagreement_chart(rows, dead, sec)
    if "plan_round" not in result:
        return (
            "<h4>Is the difference more than chance?</h4>"
            '<p class="muted">Exploratory: these tests were chosen after the results were seen, so treat them as a '
            "guide, not proof. p is the chance of a gap at least this large if the two tools were equally good. "
            f"Corrected p-values account for running {len(rows)} comparisons at once (Holm). The repo-level check asks "
            "whether Skylos wins repository by repository, not just in one. "
            '<a href="#grading-stats">How the tests work</a>.</p>'
            + chart + _table(STATS_HEAD, _stats_rows(rows, dead, sec), {3, 4, 6})
            + f'<p class="muted small">{COUNTS_NOTE}</p>' + _notes(notes)
        )
    primary = [r for r in rows if r.get("family") == "primary"]
    secondary = [r for r in rows if r.get("family") == "secondary"]
    out = [
        "<h4>The tests fixed before the draw</h4>",
        f'<p class="muted">Decision rule: {_e(result["decision_rule"])} '
        '<a href="#grading-stats">How the tests work</a>.</p>',
        chart,
        _table(STATS_HEAD, _stats_rows(primary, dead, sec), {3, 4, 6}),
        f'<p class="muted small">{COUNTS_NOTE}</p>',
    ]
    if secondary:
        out += [
            "<h4>Secondary comparisons</h4>",
            '<p class="muted">Every other Skylos-versus-tool comparison, corrected as a separate family. Descriptive: '
            "the plan does not make claims about these.</p>",
            _table(STATS_HEAD, _stats_rows(secondary, dead, sec), {3, 4, 6}),
        ]
    return "".join(out) + _notes(notes)


def _claims(
    plan: dict,
    bench: Path,
    tool_names: dict[str, str] | None = None,
    sec_names: dict[str, str] | None = None,
    security_under_review: bool = False,
) -> str:
    primaries = plan.get("hypotheses", {}).get("primary") or []
    if not primaries:
        return ""
    dead, sec = (tool_names, sec_names) if (tool_names and sec_names) else _round_tool_names(bench)
    result = _maybe(bench / "significance.json")
    by_id = {r["hypothesis"]: r for r in (result or {}).get("comparisons", []) if r.get("hypothesis")}
    rows = []
    for hypothesis in primaries:
        row = by_id.get(hypothesis["id"])
        if result is None:
            outcome = '<span class="muted">Waiting for results</span>'
        elif row is None:
            outcome = '<span class="muted">Not tested: no data for this comparison</span>'
        elif security_under_review and row["category"] == "security":
            outcome = UNDER_REVIEW
        else:
            better = row["better"]
            ahead = "no difference" if better is None else ("Skylos ahead" if better == BASELINE else f"{_e(_comparison_name(row, dead, sec))} ahead")
            verdict = '<span class="strong">Holds</span>' if row["holds"] else "Does not hold"
            repo_p = "–" if row["p_repo_holm"] is None else f"{row['p_repo_holm']:.2f}"
            outcome = f"{verdict}<div class=\"muted\">{ahead}; p corrected {_p(row['p_holm'])}, repo-level {repo_p}</div>"
        rows.append(f'<tr><td class="strong">{_e(hypothesis["id"])}</td><td class="wrap">{_e(hypothesis["claim"])}</td>'
                    f'<td class="wrap">{_e(hypothesis["test"])}</td><td class="wrap">{outcome}</td></tr>')
    n_claims = len(primaries)
    claim_word = "this claim" if n_claims == 1 else f"these {n_claims}"
    return (
        "<h3>Claims under test</h3>"
        f'<p class="muted">Fixed in the plan before the draw. Two-sided, α = 0.05, Holm-corrected over {claim_word}. '
        "A claim holds only if it is beyond chance both definition by definition and repository by repository.</p>"
        + _table(["", "Claim", "Test", "Result"], rows)
    )


def _repos(bench: Path) -> str:
    manifest = _load(bench / "manifest.json")
    kinds = {r["repo"]: r["by_kind"] for r in _load(bench / "labeling" / "commitment.json")["repos"]}
    present = {k for by_kind in kinds.values() for k in by_kind}
    lang = str(manifest.get("parameters", {}).get("language") or "python").lower()
    if lang == "python":
        kind_cols = ("function", "method", "class", "import")
    else:
        ordered = ("function", "method", "class", "type", "export", "import")
        kind_cols = tuple(k for k in ordered if k in present) or ("function", "method", "class", "import")
    rows = []
    for case in manifest["cases"]:
        by_kind = kinds[case["repo"]]
        commit = case["commit_sha"]
        rows.append(
            "<tr>"
            f'<td><a href="https://github.com/{_e(case["repo"])}">{_e(case["repo"])}</a></td>'
            f'<td><a href="https://github.com/{_e(case["repo"])}/tree/{_e(commit)}"><code>{_e(commit[:10])}</code></a></td>'
            f'<td class="num">{case["stars"]:,}</td>'
            + "".join(f'<td class="num">{by_kind.get(k, 0)}</td>' for k in kind_cols)
            + f'<td class="num strong">{sum(by_kind.values())}</td></tr>'
        )
    head = ["Repository", "Pinned commit", "Stars at draw", *(KIND_LABELS.get(k, k.title()) for k in kind_cols), "Total"]
    numeric = set(range(2, len(head)))
    return _table(head, rows, numeric)


def _tools_round_1(frozen: dict) -> str:
    sky = frozen["skylos"]
    rows = [
        f'<tr><td>Skylos</td><td>{_e(sky["version"])}</td><td class="wrap">wheel <code title="{_e(sky["scanned_wheel_sha256"])}">'
        f'sha256 {_e(sky["scanned_wheel_sha256"][:16])}…</code>, tag <code>{_e(sky["tag_commit"][:10])}</code></td></tr>'
    ]
    other = dict(frozen["other_tools"])
    addendum_path = ROUND_1 / "TOOLS-ADDENDUM.json"
    if addendum_path.exists():
        other["codeql"] = _load(addendum_path)["codeql"]["version"] + " (fixed in py-2026-12-labels)"
    for name, version in other.items():
        rows.append(f"<tr><td>{_e(name.capitalize() if name != 'codeql' else 'CodeQL')}</td><td class=wrap>{_e(version)}</td><td></td></tr>")
    return _table(["Tool", "Version", "Pin"], rows)


def _short_hashes(text: str) -> str:
    return re.sub(r"\b([0-9a-f]{16})[0-9a-f]{48}\b", r"\1…", text)


def _tools_plan(plan: dict, bench: Path, round_cfg: dict | None = None) -> str:
    tools = plan["tools"]
    addendum = _maybe(bench / "TOOLS-ADDENDUM.json") or {}
    sky = addendum.get("skylos") if isinstance(addendum.get("skylos"), dict) else tools["skylos"]
    sky_version = str(sky.get("version") or (round_cfg or {}).get("skylos_version") or "")
    sha = str(sky.get("wheel_sha256") or sky.get("scanned_wheel_sha256") or "")
    pin_parts = []
    if sha:
        pin_parts.append(f'wheel <code title="{_e(sha)}">sha256 {_e(sha[:16])}…</code>')
    if sky.get("tag_commit"):
        pin_parts.append(f'tag <code>{_e(str(sky["tag_commit"])[:10])}</code>')
    if addendum.get("skylos"):
        pin_parts.append("(fixed before any tool ran)")
    elif round_cfg and round_cfg.get("skylos_pending_note"):
        sky_version = f"{round_cfg['skylos_version']} ({round_cfg['skylos_pending_note']})"
        pin_parts = ["wheel sha256 recorded in TOOLS-ADDENDUM.json before any tool runs"]
    rows = [f'<tr><td>Skylos</td><td class="wrap">{_e(sky_version)}</td><td class="wrap">{", ".join(pin_parts)}</td></tr>']

    merged_dead = dict(tools.get("dead_code") or {})
    merged_dead.update(addendum.get("dead_code") or {})
    merged_sec = dict(tools.get("security") or {})
    merged_sec.update(addendum.get("security") or {})
    if isinstance(addendum.get("codeql"), dict) and "codeql" not in merged_sec:
        cql = addendum["codeql"]
        parts = [str(cql.get("version", ""))]
        for qkey in ("python_queries", "javascript_queries"):
            if cql.get(qkey):
                parts.append(str(cql[qkey]))
        if cql.get("bundle_sha256"):
            parts.append(f"bundle sha256 {cql['bundle_sha256']}")
        merged_sec["codeql"] = ", ".join(p for p in parts if p)
    elif round_cfg and round_cfg.get("codeql_pending_note") and "codeql" not in merged_sec:
        merged_sec["codeql"] = str(round_cfg["codeql_pending_note"])

    for category, label, items in (("dead_code", "dead code", merged_dead), ("security", "security", merged_sec)):
        for name, version in items.items():
            pin = str(version).split(", ", 1)
            rows.append(f'<tr><td>{_e(PLAN_TOOL_TITLES.get(name, name))} <span class="muted">({label})</span></td>'
                        f'<td class="wrap">{_e(pin[0])}</td><td class="wrap">{_e(_short_hashes(pin[1])) if len(pin) > 1 else ""}</td></tr>')
    settings = tools.get("settings") or ""
    note = f'<p class="muted">{_e(settings.capitalize())}.</p>' if settings else ""
    if addendum.get("note"):
        note += f'<p class="muted">{_e(addendum["note"])}</p>'
    return _table(["Tool", "Version", "Pin"], rows) + note


def _planned_rounds(status: dict) -> list[dict]:
    rounds: list[dict] = []
    if status.get("next_round"):
        r2 = dict(status["next_round"])
        r2.setdefault("number", 2)
        r2.setdefault("anchor", "round-2")
        rounds.append(r2)
    for item in status.get("additional_rounds") or []:
        rounds.append(dict(item))
    return rounds


def _standing(status: dict) -> str:
    lines = ['<li><a href="#round-1">Round 1</a>: 3 repositories (Skylos 5.11.0), done. Its tests were chosen after the results, so '
             "they are a guide, not proof.</li>"]
    for rnd in _planned_rounds(status):
        bench = ROOT / "groundtruth" / rnd["name"]
        repos = len(_load(bench / "run-manifest.json")["repo_cases"]) if (bench / "run-manifest.json").exists() else 0
        ver = _round_skylos_version(bench, rnd)
        current = next((s for s in rnd["steps"] if s["state"] != "done"), None)
        where = f"in progress: {current['name'][0].lower()}{current['name'][1:]}" if current else "done"
        label = rnd.get("label") or f"Round {rnd['number']}"
        lines.append(f'<li><a href="#{_e(rnd["anchor"])}">{_e(label)}</a>: {repos} repositories (Skylos {_e(ver)}), '
                     f"claims fixed before the draw; {_e(where)}.</li>")
    lines.append("<li>Proving a claim takes a win repository by repository; with three claims corrected together "
                 "that needs at least 7 repositories all pointing the same way (8 gives p = 0.0078, Holm-corrected 0.023).</li>")
    return f'<div class="standing"><div class="standing-title">Where the rounds are</div><ul>{"".join(lines)}</ul></div>'


def _planned_round_body(rnd: dict) -> str:
    bench = ROOT / "groundtruth" / rnd["name"]
    plan = _load(bench / "plan.json")
    dead_names, sec_names = _round_tool_names(bench, rnd)
    results = ""
    if (bench / "results" / "deadcode-score.json").exists():
        results = (
            "<h3>Results</h3>"
            + _deadcode(bench, rnd.get("result_notes", []), dead_names)
            + _security(bench, rnd.get("security_status", "The security findings are being labeled."), rnd.get("security_notes", []), sec_names,
                        rnd.get("security_caution", ""))
            + _significance(bench, rnd.get("significance_notes", []), dead_names, sec_names)
        )
    deviations = ""
    if (bench / "DEVIATIONS.md").exists():
        deviations = f' · <a href="https://github.com/{REPO}/blob/main/groundtruth/{_e(rnd["name"])}/DEVIATIONS.md">Deviations</a>'
    repos_section = ("<h3>Repositories</h3>" + _repos(bench)) if (bench / "manifest.json").exists() else ""
    return (
        f'<p class="muted">{_e(rnd["summary"])} '
        f'<a href="https://github.com/{REPO}/blob/main/groundtruth/{_e(rnd["name"])}/PLAN.md">The plan</a>{deviations}.</p>'
        + _claims(plan, bench, dead_names, sec_names, _security_under_review(rnd))
        + "<h3>Progress</h3>" + _steps(rnd["steps"])
        + results
        + repos_section
        + "<h3>Frozen tools</h3>" + _tools_plan(plan, bench, rnd)
    )


def _round_1(status: dict) -> str:
    steps = status["steps"]
    done = all(s["state"] == "done" for s in steps)
    summary = (f"All {len(steps)} steps done, {_time(steps[0]['time'])} to {_time(steps[-1]['time'])}"
               if done else "Progress")
    dead_names, sec_names = _round_tool_names(ROUND_1)
    return (
        '<p class="muted">Three repositories. The first round: its statistics were chosen after the results, so they '
        "are exploratory.</p>"
        f'<details class="progress"{"" if done else " open"}><summary>{_e(summary)}</summary>{_steps(steps)}</details>'
        "<h3>Results</h3>"
        + _deadcode(ROUND_1, status.get("result_notes", []), dead_names)
        + _security(ROUND_1, status.get("security_status", ""), status.get("security_notes", []), sec_names)
        + _significance(ROUND_1, status.get("significance_notes", []), dead_names, sec_names)
        + '<h3>Repositories</h3><p class="muted">Drawn at random from GitHub\'s 1,000 most-starred Python '
        "repositories created since June 2026, skipping any used before in Skylos development or named in its "
        "source. Definitions per repository:</p>"
        + _repos(ROUND_1)
        + "<h3>Frozen tools</h3>" + _tools_round_1(_load(ROUND_1 / "FROZEN.json"))
    )


GRADING = """
<ol class="grading">
<li><span class="strong">Repositories nobody tuned on.</span> The rules, and for later rounds the plan, are committed
first, and that commit's SHA is the random seed. Repositories are ranked by a hash of the seed and their name, from
GitHub's most-starred Python repositories created since June 2026, and the first ones with 150 to 600 definitions
are taken. Anything named in Skylos's source, used before in its development or owned by its author is skipped. The
commit is pinned at the draw.</li>
<li><span class="strong">Every definition, not just what tools report.</span> Python's own parser lists every
function, method, class and imported name, tests included. Because the list does not come from any tool, a dead
definition every tool misses still counts against them. That is what makes recall measurable.</li>
<li><span class="strong">Labeled before any tool runs.</span> Rounds 1 and 2 used a single AI labeler (OpenAI
gpt-6.2-astra, effort high); from round 3 on, two independent AI labelers from different vendors (OpenAI Codex CLI and
Anthropic Claude CLI) each read every definition with its evidence: the code around it, every place its name appears and
the packaging hints. They label it dead, alive, test-only or unsure, by a <a href="https://github.com/""" + REPO + """/blob/main/labeling/LABELING.md#rubric">fixed rubric</a>.
Neither labeler is ever told whether any tool reports it or what the other labeler chose. The hashes of their labels are
published before anyone else sees them.
<ul>
<li>In rounds 1 and 2, the maintainer decided only items the AI marked unsure and blind-audited a random sample. From
round 3 on, items where both vendors agree stand with zero human override, Cohen's kappa measures inter-vendor
agreement, and only disagreements or unsure items go to an anonymized adjudication queue. For dead code that queue was
left undecided and excluded; for security a third AI (Google Gemini) decided it.</li>
<li>The final labels are published in an immutable release before any tool runs on the repositories.</li>
</ul></li>
<li><span class="strong">Tools run as shipped.</span> Pinned versions with their default settings. Skylos is the
released wheel, with its hash recorded. A timeout or crash counts as finding nothing.</li>
<li><span class="strong">Matching a report to a definition.</span> A report matches a labeled definition in the same
file and the same group (imports, or functions, methods and classes) with the same name within 2 lines, 10 for
imports. Each definition counts once per tool. A tool is graded only on the groups it checks: Ruff F401 and pylint
W0611 only on imports, <code>dead</code> only on functions, methods and classes. Reports of other kinds, such as variables or
attributes, are counted but not graded.</li>
<li><span class="strong">Precision and recall.</span> Precision is the share of a tool's reports labeled dead: low
precision means deleting what it reports would break working code. Recall is the share of dead definitions it
reports. Test-only and unsure items are left out of both and counted. Each rate comes with a 95% Wilson interval, the
range of true rates consistent with what was seen. With small counts it is wide: 7 of 13 fits anything from 29% to
77%.</li>
<li><span class="strong">Security.</span> Nobody can label every line for vulnerabilities, so security gets precision
only. Every location any tool flags goes into one packet without the tool's name, rule or message. The same labeler
decides whether a real weakness of the claimed kind is at that line, with the same unsure and audit steps. A location
several tools flag is labeled once and counts for each of them.</li>
</ol>
<h3 id="grading-stats">Is a difference more than luck?</h3>
<ul class="grading">
<li><span class="strong">Dead code: an exact McNemar test.</span> Both tools are graded on the same definitions.
Definitions where both are right, or both wrong, say nothing about which is better; only the ones where exactly one is
right do. If the tools were equally good, each of those would be a coin flip. The test gives the chance of a split at
least as lopsided as the one seen: 13 to 0 has p = 0.0002, 4 to 1 has p = 0.38.</li>
<li><span class="strong">Security: Fisher's exact test</span> on each tool's real and false alarms. It is approximate
here, because several tools can flag the same location.</li>
<li><span class="strong">Many comparisons, one correction.</span> Run enough comparisons and some look significant by
luck. The Holm correction raises each p-value to allow for how many were run. A difference counts as beyond chance only
if its corrected p is below 0.05.</li>
<li><span class="strong">The repo-level check.</span> Definitions in one repository are not independent, and one
repository can produce most of a gap. So each repository also gets one vote, and an exact sign-flip test asks whether
Skylos wins repository by repository. With k repositories the smallest possible p is 2 / 2<sup>k</sup>: 0.25 for 3,
0.0625 for 5, 0.016 for 7.</li>
<li><span class="strong">Fixed in advance.</span> Round 1's tests were picked after its results were seen, so they
only guide. From round 2 on, the claims, tests and decision rule are published before the draw: a claim holds only if
both its corrected p and its corrected repo-level p are below 0.05.</li>
</ul>
<h3>What the numbers do not show</h3>
<ul class="grading">
<li>Only repositories like these: popular, recent and small to medium.</li>
<li>The labels are an AI's. In rounds 1 and 2 a maintainer audit checked them: round 1's sampled only alive labels,
round 2's dead labels too. Round 3 and the other languages had no human audit.</li>
<li>Other tools run with their defaults. A project that configures Ruff to skip <code>__init__.py</code> re-exports
would see fewer false alarms from it.</li>
<li>The maintainer of this benchmark is the Skylos author. That is why every step is published before the next one
starts, and why everything needed to rerun it is public.</li>
</ul>
"""

TIP_SCRIPT = """
<script>
(() => {
  const tip = document.createElement("div");
  tip.className = "viz-tip";
  tip.setAttribute("aria-hidden", "true");
  document.body.appendChild(tip);
  const place = (x, y) => {
    const w = tip.offsetWidth, h = tip.offsetHeight;
    tip.style.left = Math.max(8, Math.min(x + 14, window.innerWidth - w - 8)) + "px";
    tip.style.top = (y + 14 + h > window.innerHeight ? y - h - 10 : y + 14) + "px";
  };
  const show = (el, x, y) => {
    tip.replaceChildren();
    el.dataset.tip.split("\\n").forEach((line, i) => {
      const node = document.createElement(i === 0 ? "strong" : "div");
      node.textContent = line;
      tip.appendChild(node);
    });
    tip.style.display = "block";
    place(x, y);
  };
  const hide = () => { tip.style.display = "none"; };
  document.querySelectorAll("[data-tip]").forEach((el) => {
    el.addEventListener("pointermove", (e) => show(el, e.clientX, e.clientY));
    el.addEventListener("pointerleave", hide);
    el.addEventListener("focus", () => { const r = el.getBoundingClientRect(); show(el, r.left + r.width / 2, r.bottom); });
    el.addEventListener("blur", hide);
  });
  const reveal = () => {
    const target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!target) return;
    for (let d = target.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
    target.scrollIntoView();
  };
  window.addEventListener("hashchange", reveal);
  reveal();
})();
</script>
"""

CSS = """
:root{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6a66;--line:#e4e2dd;--card:#ffffff;--accent:#2f5d8a;--done:#2f7a4f;--prog:#a46a1f;
--viz-accent:#257de0;--viz-other:#8a8a8a;--axis:#c2c2c2}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe7;--muted:#a3a19b;--line:#33322f;--card:#1e1e1c;--accent:#8db6e0;--done:#6fbf8d;--prog:#e0a85a;
--viz-accent:#338ced;--viz-other:#7d7d7d;--axis:#474747}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:880px;margin:0 auto;padding:48px 20px 80px}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}
h2{font-size:21px;margin:52px 0 12px;padding-top:12px;border-top:1px solid var(--line)}
h3{font-size:17px;margin:30px 0 8px}
h4{font-size:15px;margin:22px 0 6px}
.notes{padding-left:20px;font-size:15px;color:var(--muted)}
.notes li{margin:6px 0}
p{margin:8px 0}
a{color:var(--accent)}
code{font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace}
.lede{color:var(--muted);max-width:680px}
.muted{color:var(--muted)}
.toc{font-size:14px;color:var(--muted);margin:14px 0 0}
.toc a{margin-right:14px}
.standing{margin:22px 0 0;padding:14px 18px;border:1px solid var(--line);border-radius:8px;background:var(--card)}
.standing-title{font-weight:600;margin-bottom:4px}
.standing ul{margin:0;padding-left:20px}
.standing li{margin:4px 0}
.steps{list-style:none;padding:0;margin:0;border-left:2px solid var(--line);margin-left:7px}
.step{position:relative;padding:0 0 22px 24px}
.step .dot{position:absolute;left:-9px;top:5px;width:16px;height:16px;border-radius:50%;background:var(--bg);border:2px solid var(--line)}
.step.done .dot{background:var(--done);border-color:var(--done)}
.step.in_progress .dot{border-color:var(--prog);background:var(--bg);box-shadow:inset 0 0 0 3px var(--bg),inset 0 0 0 8px var(--prog)}
.head{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline}
.name{font-weight:600}
.state{font-size:13px;color:var(--muted)}
.step.done .state{color:var(--done)}
.step.in_progress .state{color:var(--prog)}
.when{font-size:13px;color:var(--muted);margin-left:auto}
.step p{margin:4px 0 0;color:var(--muted);font-size:15px}
.rel{font-size:14px;margin-top:4px}
details.progress{margin:10px 0}
details.progress summary{cursor:pointer;color:var(--muted);font-size:15px;margin-bottom:12px}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card);margin:8px 0}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:9px 10px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap;vertical-align:top}
td.wrap{white-space:normal;min-width:140px}
th{font-weight:600;color:var(--muted);font-size:13px}
tbody tr:last-child td{border-bottom:none}
.num{text-align:right;font-variant-numeric:tabular-nums}
.strong{font-weight:600}
pre{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;overflow-x:auto;margin:8px 0}
.grading{padding-left:22px}
.grading li{margin:10px 0}
.grading ul{padding-left:20px}
.grading ul li{margin:4px 0}
footer{margin-top:56px;font-size:14px;color:var(--muted)}
.viz{margin:14px 0 8px;padding:14px 16px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card)}
.viz figcaption{font-size:14px;margin-bottom:10px}
.cap-title{font-weight:600}
.viz-legend{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:13px;color:var(--muted);margin:0 0 8px}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:6px;vertical-align:-1px}
.sw.accent{background:var(--viz-accent)}
.sw.other{background:var(--viz-other)}
.key-dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--viz-other);margin-right:6px;vertical-align:-1px}
.key-line{display:inline-block;width:22px;height:2px;background:var(--viz-other);margin-right:6px;vertical-align:3px}
.panels{display:grid;grid-template-columns:1fr 1fr;gap:10px 28px}
.panels.one{grid-template-columns:1fr}
@media (max-width:680px){.panels{grid-template-columns:1fr}}
.panel-title{font-size:13px;color:var(--muted);margin-bottom:2px}
.fp-row,.fp-axis,.dv-row{display:grid;grid-template-columns:minmax(92px,40%) 1fr;align-items:center;column-gap:10px}
.dv-row{grid-template-columns:minmax(110px,30%) 1fr}
.small{font-size:14px}
.panels.one .fp-row,.panels.one .fp-axis{grid-template-columns:minmax(120px,30%) 1fr}
.fp-row,.dv-row{min-height:30px;border-radius:4px;cursor:default}
.fp-row:focus-visible,.dv-row:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.fp-name,.dv-name{font-size:13px;line-height:1.25}
.fp-row.em .fp-name{font-weight:600}
.fp-plot{position:relative;height:30px;margin:0 6px;background-image:linear-gradient(to right,var(--line) 1px,transparent 1px);background-size:25% 100%;box-shadow:inset -1px 0 0 var(--line)}
.fp-ci{position:absolute;top:50%;height:2px;margin-top:-1px;border-radius:1px;background:var(--viz-other)}
.fp-dot{position:absolute;top:50%;width:10px;height:10px;margin:-5px 0 0 -5px;border-radius:50%;background:var(--viz-other);box-shadow:0 0 0 2px var(--card);transition:transform .12s}
.fp-row.em .fp-ci,.fp-row.em .fp-dot{background:var(--viz-accent)}
.fp-row:hover .fp-dot,.fp-row:focus-visible .fp-dot{transform:scale(1.35)}
.fp-row:hover .fp-ci,.fp-row:focus-visible .fp-ci{height:3px}
.fp-none{position:absolute;left:8px;top:50%;transform:translateY(-50%);font-size:12px;color:var(--muted);background:var(--card);padding:0 4px}
.fp-ticks{position:relative;height:18px;margin:0 6px;font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
.fp-ticks span{position:absolute;top:0;transform:translateX(-50%)}
.dv-plot{display:grid;grid-template-columns:1fr 1fr;height:30px}
.dv-half{display:flex;align-items:center;height:100%}
.dv-l{justify-content:flex-end;box-shadow:inset -1px 0 0 var(--axis)}
.dv-bar{height:12px;transition:filter .12s}
.dv-l .dv-bar{background:var(--viz-other);border-radius:4px 0 0 4px}
.dv-r .dv-bar{background:var(--viz-accent);border-radius:0 4px 4px 0}
.dv-row:hover .dv-bar,.dv-row:focus-visible .dv-bar{filter:brightness(1.12)}
.dv-num{font-size:12px;color:var(--muted);padding:0 6px;min-width:2.6em;font-variant-numeric:tabular-nums}
.dv-l .dv-num{text-align:right}
.viz-tip{position:fixed;z-index:10;display:none;pointer-events:none;max-width:300px;padding:8px 10px;border-radius:6px;background:var(--card);color:var(--fg);border:1px solid var(--line);box-shadow:0 4px 18px rgba(0,0,0,.14);font-size:13px;line-height:1.4}
.viz-tip strong{display:block;font-size:15px}
.viz-tip div{color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:26px 0 10px}
@media (max-width:820px){.cards{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 18px 14px;display:flex;flex-direction:column}
.card-title{font-weight:700;font-size:16px;white-space:nowrap}
.card-what{font-size:13px;color:var(--muted);margin:2px 0 12px}
.cmp{display:grid;grid-template-columns:64px 1fr 44px;align-items:center;gap:8px;margin:6px 0;font-size:15px;color:var(--muted)}
.cmp.em{color:var(--fg);font-weight:600}
.cmp .bar{width:100%;height:10px;border-radius:5px;margin:0}
.cmp-pct{text-align:right;font-variant-numeric:tabular-nums}
.cmp.em .cmp-pct{font-size:20px;color:var(--viz-accent)}
.card-detail{font-size:13px;color:var(--muted);margin:10px 0 12px}
.card-detail strong{color:var(--fg)}
.card-foot{margin-top:auto;display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px;font-size:12px;color:var(--muted)}
.badge-why{font-size:12px}
.card-repos{margin-left:auto}
.cards-note{font-size:14px;color:var(--muted);margin:4px 0 30px}
h1{font-size:30px}
.lede{font-size:17px}
.summary{margin:26px 0 0;padding:22px 24px 18px;border:2px solid var(--accent);border-radius:12px;background:var(--card)}
h2.summary-title{margin:0 0 6px;padding:0;border:0;font-size:23px}
.headline{padding-left:20px;font-size:17px;line-height:1.55;margin:6px 0 4px}
.headline li{margin:10px 0}
.summary h3{margin:26px 0 6px}
.summary .standing{margin:22px 0 0;padding:14px 0 0;border:0;border-top:1px solid var(--line);border-radius:0;background:none;font-size:15px}
tr.em td{font-weight:600}
td.share{min-width:190px}
.bar{display:inline-block;width:72px;height:8px;border-radius:4px;background:var(--line);margin-right:8px;vertical-align:1px;overflow:hidden}
.bar-fill{display:block;height:100%;background:var(--viz-other);border-radius:4px}
.bar-fill.em{background:var(--viz-accent)}
.verdict{display:inline-block;font-weight:600;font-size:13px;padding:1px 9px;border-radius:10px;margin:0 6px 2px 0}
.verdict.yes{background:color-mix(in srgb,var(--done) 18%,transparent);color:var(--done)}
.verdict.no{background:color-mix(in srgb,var(--prog) 16%,transparent);color:var(--prog)}
.verdict.wait{background:var(--line);color:var(--muted)}
.notice{border-left:3px solid var(--prog);background:color-mix(in srgb,var(--prog) 10%,transparent);padding:10px 14px;border-radius:0 8px 8px 0;font-size:15px}
h2.details-title{margin-top:48px}
details.fold{border:1px solid var(--line);border-radius:10px;background:var(--card);margin:12px 0}
details.fold>summary{cursor:pointer;padding:14px 18px;list-style:none;display:flex;flex-wrap:wrap;gap:2px 12px;align-items:baseline}
details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary::before{content:"\\25B8";color:var(--muted);display:inline-block;transition:transform .15s}
details.fold[open]>summary::before{transform:rotate(90deg)}
details.fold>summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:10px}
.fold-title{font-weight:600;font-size:18px}
details.fold>summary::before{font-size:18px;width:14px}
.summary p.how{margin:10px 0 2px}
.fold-sub{font-size:14px;color:var(--muted)}
.fold-body{padding:0 18px 18px}
.fold-body>h3:first-child{margin-top:8px}
"""


def _all_python_benches(status: dict) -> list[tuple[str, Path, dict | None]]:
    benches: list[tuple[str, Path, dict | None]] = [("Round 1", ROUND_1, None)]
    for rnd in _planned_rounds(status):
        label = rnd.get("label") or f"Round {rnd['number']}"
        benches.append((label, ROOT / "groundtruth" / rnd["name"], rnd))
    return benches


def _headline_benches(status: dict, *, require_security: bool = False) -> tuple[str, list[tuple[str, Path, dict | None]]]:
    """Select the latest Skylos version group that has scored results, never blending versions."""
    by_version: dict[str, list[tuple[str, Path, dict | None]]] = {}
    version_order: list[str] = []
    for label, bench, cfg in _all_python_benches(status):
        has_dead = (bench / "results" / "deadcode-score.json").exists()
        has_sec = (bench / "security" / "precision.json").exists()
        if not has_dead or (require_security and not has_sec):
            continue
        ver = _round_skylos_version(bench, cfg)
        if ver not in by_version:
            version_order.append(ver)
            by_version[ver] = []
        by_version[ver].append((label, bench, cfg))
    if not version_order:
        return "5.11.0", [("Round 1", ROUND_1, None)]
    latest = version_order[-1]
    return latest, by_version[latest]


def _bar(rate: float, emphasis: bool) -> str:
    return (f'<span class="bar"><span class="bar-fill{" em" if emphasis else ""}" '
            f'style="width:{max(rate, 0.0) * 100:.1f}%"></span></span>')


def _scored(benches: list[tuple[str, Path, dict | None]]) -> list[tuple[str, Path, dict | None, dict]]:
    out = []
    for label, bench, cfg in benches:
        scored = _maybe(bench / "results" / "deadcode-score.json")
        if scored is not None:
            out.append((label, bench, cfg, scored))
    return out


def _combined_deadcode(
    benches: list[tuple[str, Path, dict | None]],
    group: str,
) -> tuple[list[str], dict[str, list[str]]]:
    totals: dict[str, dict] = {}
    scored_rounds = _scored(benches)
    names = _round_tool_names(scored_rounds[-1][1], scored_rounds[-1][2])[0] if scored_rounds else TOOL_NAMES
    for label, _, _, scored in scored_rounds:
        for tool in scored["tools"]:
            cell = scored["results"].get(tool, {}).get(group, {}).get("all")
            if not cell or group not in TOOL_GROUPS.get(tool, ()):
                continue
            entry = totals.setdefault(tool, {"alarms": 0, "found": 0, "dead": 0, "repos": 0, "rounds": []})
            entry["alarms"] += cell["reported_alive"]
            entry["found"] += cell["reported_dead"]
            entry["dead"] += cell["labeled_dead"]
            entry["repos"] += len(scored["runs"].get(tool, []))
            entry["rounds"].append(label)
    partial = {tool: entry["rounds"] for tool, entry in totals.items() if len(entry["rounds"]) != len(scored_rounds)}

    def right_share(entry: dict) -> float:
        reported = entry["found"] + entry["alarms"]
        return entry["found"] / reported if reported else -1.0

    rows = []
    for tool, entry in sorted(totals.items(), key=lambda kv: (-right_share(kv[1]), kv[1]["alarms"])):
        reported = entry["found"] + entry["alarms"]
        em = tool == BASELINE
        name = names.get(tool, tool) + ("*" if tool in partial else "")
        share = (f'{_bar(right_share(entry), em)}<span class="strong">{_pct(right_share(entry))}</span> '
                 f'<span class="muted">{entry["found"]} of {reported}</span>') if reported else '<span class="muted">no reports</span>'
        rows.append(f'<tr{" class=em" if em else ""}><td>{_e(name)}</td><td class="num">{entry["repos"]}</td>'
                    f'<td class="share">{share}</td><td class="num">{entry["alarms"]}</td>'
                    f'<td class="num">{entry["found"]} of {entry["dead"]}</td></tr>')
    return rows, partial


def _combined_security(benches: list[tuple[str, Path, dict | None]]) -> tuple[list[str], list[str]]:
    totals: dict[str, dict] = {}
    rounds = []
    last_bench: tuple[Path, dict | None] | None = None
    for label, bench, cfg in benches:
        result = _maybe(bench / "security" / "precision.json")
        if result is None:
            continue
        rounds.append(label)
        last_bench = (bench, cfg)
        for stratum in result["strata"]:
            if stratum["category"] != "security":
                continue
            view = stratum["views"]["with_adjudication"]
            entry = totals.setdefault(stratum["scanner"], {"tp": 0, "fp": 0})
            entry["tp"] += view["tp"]
            entry["fp"] += view["fp"]
    names = _round_tool_names(*last_bench)[1] if last_bench else SECURITY_NAMES

    def share(entry: dict) -> float:
        checked = entry["tp"] + entry["fp"]
        return entry["tp"] / checked if checked else 0.0

    rows = []
    for tool, entry in sorted(totals.items(), key=lambda kv: (-share(kv[1]), -kv[1]["tp"])):
        em = tool == BASELINE
        rows.append(f'<tr{" class=em" if em else ""}><td>{_e(names.get(tool, tool))}</td>'
                    f'<td class="share">{_bar(share(entry), em)}<span class="strong">{_pct(share(entry))}</span> '
                    f'<span class="muted">{entry["tp"]} of {entry["tp"] + entry["fp"]}</span></td>'
                    f'<td class="num">{entry["fp"]}</td></tr>')
    return rows, rounds


def _verdict(row: dict) -> str:
    if row.get("holds", row["significant"] and row.get("holds_across_repos")):
        return '<span class="verdict yes">Yes</span> beyond chance, finding by finding and repository by repository'
    if row["significant"]:
        return '<span class="verdict no">Not proven</span> beyond chance overall, but not repository by repository'
    return '<span class="verdict no">Not proven</span> the gap could be chance'


def _luck_counts(row: dict, tool_names: dict[str, str] | None = None, sec_names: dict[str, str] | None = None) -> str:
    other = _comparison_name(row, tool_names, sec_names)
    if row["category"] == "dead_code":
        return f"Skylos right where {other} was wrong {row['only_skylos_right']} times, the reverse {row['only_other_right']}"
    return f"real findings: Skylos {row['skylos'][0]} of {row['skylos'][1]}, {other} {row['other'][0]} of {row['other'][1]}"


def _luck(status: dict) -> str:
    rows = []
    for rnd in reversed(_planned_rounds(status)):
        bench = ROOT / "groundtruth" / rnd["name"]
        plan = _load(bench / "plan.json")
        dead_names, sec_names = _round_tool_names(bench, rnd)
        result = _maybe(bench / "significance.json")
        by_id = {r["hypothesis"]: r for r in (result or {}).get("comparisons", []) if r.get("hypothesis")}
        label = rnd.get("label") or f"Round {rnd['number']}"
        ver = _round_skylos_version(bench, rnd)
        for hypothesis in plan["hypotheses"]["primary"]:
            row = by_id.get(hypothesis["id"])
            if result is None:
                outcome, counts = f'<span class="verdict wait">Waiting</span> tested once {_e(label.lower())} is fully scored', ""
            elif row is None:
                outcome, counts = '<span class="verdict wait">Not tested</span> no data for this comparison', ""
            elif _security_under_review(rnd) and row["category"] == "security":
                outcome, counts = UNDER_REVIEW + " some labels were decided from a prompt that fixed the answer", ""
            else:
                outcome, counts = _verdict(row), _luck_counts(row, dead_names, sec_names)
            rows.append(f'<tr><td class="wrap"><span class="strong">{_e(hypothesis["claim"])}</span>'
                        f'<div class="muted small">{_e(label)} (Skylos {_e(ver)}), fixed before the draw'
                        f'{"; " + _e(counts) if counts else ""}</div></td><td class="wrap">{outcome}</td></tr>')
    r1 = _maybe(ROUND_1 / "significance.json")
    if r1:
        r1_dead, r1_sec = _round_tool_names(ROUND_1)
        comparisons = r1["comparisons"]
        beyond = [r for r in comparisons if r["significant"]]
        named = "; ".join(f"Skylos vs {_comparison_name(r, r1_dead, r1_sec)} on {GROUP_SHORT.get(r['group'], 'security').lower()} "
                          f"({_luck_counts(r, r1_dead, r1_sec)})" for r in beyond)
        held = [r for r in comparisons if r["significant"] and r["holds_across_repos"]]
        outcome = (_verdict(held[0]) if held else
                   '<span class="verdict no">Not proven</span> '
                   + (f"{len(beyond)} of {len(comparisons)} gaps beyond chance overall, none repository by repository"
                      if beyond else "no gap beyond chance"))
        rows.append(f'<tr><td class="wrap"><span class="strong">Round 1: every Skylos-versus-tool comparison '
                    f'({len(comparisons)})</span><div class="muted small">Exploratory (Skylos 5.11.0), chosen after the results'
                    f'{"; beyond chance: " + _e(named) if named else ""}</div></td><td class="wrap">{outcome}</td></tr>')
    return _table(["Claim", "Proven?"], rows)


def _scoreboard(status: dict) -> str:
    sky_ver, benches = _headline_benches(status, require_security=False)
    scored_rounds = _scored(benches)
    repos = sum(len(_load(bench / "run-manifest.json")["repo_cases"]) for _, bench, _, _ in scored_rounds)
    round_list = " and ".join(label for label, _, _, _ in scored_rounds)
    scope = f"{round_list} combined" if len(scored_rounds) > 1 else round_list
    out = [f'<p class="muted small">{_e(scope)} (Skylos {_e(sky_ver)}), '
           f"{repos} repositories. <strong>Right when it says “dead”</strong>: of the code a tool reports as "
           "unused, the share that really is. <strong>False alarms</strong>: code a tool calls unused that is in "
           "fact used, so deleting it would break something. <strong>Dead code found</strong>: of the code that "
           "really is unused, how much the tool caught.</p>"]
    head = ["Tool", "Repos", "Right when it says “dead”", "False alarms", "Dead code found"]
    for group in ("definition", "import"):
        rows, partial = _combined_deadcode(benches, group)
        out.append(f"<h3>Dead code: {_e(GROUP_TITLES[group].lower())}</h3>")
        out.append(_table(head, rows, {1, 3, 4}))
        notes = []
        if partial:
            only = sorted({label for rounds in partial.values() for label in rounds})
            notes.append(f"* Measured in {_e(' and '.join(only))} only.")
        if sky_ver == "5.11.0":
            notes += status.get("summary_notes", {}).get(group, [])
        if notes:
            out.append(f'<p class="muted small">{" ".join(notes)}</p>')
    rows, rounds = _combined_security(benches)
    out.append("<h3>Security findings</h3>")
    if rows:
        out += [f'<p class="notice">{cfg["security_caution"]}</p>' for _, _, cfg in benches if _security_under_review(cfg)]
        pending = [label for label, _, _ in benches if label not in rounds]
        out.append(_table(["Tool", "Findings that were real problems", "False alarms"], rows, {2}))
        out.append(f'<p class="muted small">{_e(" and ".join(rounds))} (Skylos {_e(sky_ver)}): every finding of every tool, labeled '
                   "without knowing which tool reported it."
                   + (f" {_e(' and '.join(pending))} is still being labeled." if pending else "") + "</p>")
    else:
        out.append(f'<p class="muted small">Security findings for {_e(round_list)} (Skylos {_e(sky_ver)}) are still being labeled blind.</p>')
    if sky_ver != "5.11.0":
        out.append('<p class="muted small">Earlier <a href="#round-2">Round 2</a> and <a href="#round-1">Round 1</a> '
                   "tested Skylos 5.11.0 on 8 earlier repositories and are kept separate so versions are never mixed.</p>")
    out.append("<h3>Is it more than luck?</h3>")
    out.append('<p class="muted small">A gap counts as proven only if a claim fixed in advance wins finding by '
               "finding and repository by repository, after correcting for testing several claims at once. "
               '<a href="#grading-stats">How the tests work</a>.</p>')
    out.append(_luck(status))
    out.append(_standing(status))
    return "".join(out)


CARDS = (
    ("H1", "Unused functions & classes", "definition", "vulture", "Vulture"),
    ("H2", "Unused imports", "import", "ruff_dead", "Ruff"),
    ("H3", "Security findings", "security", "semgrep", "Semgrep"),
)


def _card_numbers(benches: list[tuple[str, Path, dict | None]], group: str, tool: str) -> dict | None:
    found = alarms = dead = repos = 0
    for _, bench, _ in benches:
        if group == "security":
            result = _maybe(bench / "security" / "precision.json")
            if result is None:
                continue
            repos += len(_load(bench / "run-manifest.json")["repo_cases"])
            for stratum in result["strata"]:
                if stratum["category"] == "security" and stratum["scanner"] == tool:
                    found += stratum["views"]["with_adjudication"]["tp"]
                    alarms += stratum["views"]["with_adjudication"]["fp"]
            continue
        scored = _maybe(bench / "results" / "deadcode-score.json")
        cell = (scored or {}).get("results", {}).get(tool, {}).get(group, {}).get("all")
        if not cell:
            continue
        repos += len(scored["runs"].get(tool, []))
        found += cell["reported_dead"]
        alarms += cell["reported_alive"]
        dead += cell["labeled_dead"]
    if not repos:
        return None
    reported = found + alarms
    return {"found": found, "alarms": alarms, "dead": dead, "repos": repos,
            "share": found / reported if reported else 0.0}


def _card_badge(benches: list[tuple[str, Path, dict | None]], hypothesis: str) -> str:
    _, latest_bench, latest_cfg = benches[-1]
    result = _maybe(latest_bench / "significance.json")
    row = next((r for r in (result or {}).get("comparisons", []) if r.get("hypothesis") == hypothesis), None)
    if row is not None and row["category"] == "security" and _security_under_review(latest_cfg):
        return UNDER_REVIEW + '<span class="badge-why">these numbers may change</span>'
    if row is not None and row.get("holds"):
        return '<span class="verdict yes">Proven</span>'
    if row is not None:
        return '<span class="verdict no">Not proven</span><span class="badge-why">could still be luck</span>'
    return '<span class="verdict wait">Not proven yet</span><span class="badge-why">too few repos so far</span>'


def _cards(status: dict) -> str:
    sky_ver, benches = _headline_benches(status, require_security=True)
    cards = []
    for hypothesis, title, group, rival, rival_name in CARDS:
        sky = _card_numbers(benches, group, BASELINE)
        other = _card_numbers(benches, group, rival)
        if sky is None or other is None:
            continue
        what = "of its findings are real" if group == "security" else "of its “unused” calls are right"
        bars = "".join(
            f'<div class="cmp{" em" if em else ""}"><span class="cmp-name">{name}</span>{_bar(n["share"], em)}'
            f'<span class="cmp-pct">{_pct(n["share"])}</span></div>'
            for name, n, em in (("Skylos", sky, True), (rival_name, other, False)))
        detail = f'<div>False alarms: <strong>{sky["alarms"]}</strong> vs {other["alarms"]}</div>'
        if group != "security":
            detail += f'<div>Dead ones found: <strong>{sky["found"]}</strong> vs {other["found"]} of {sky["dead"]}</div>'
        cards.append(
            f'<div class="card"><div class="card-title">{_e(title)}</div>'
            f'<div class="card-what">{what}</div>{bars}<div class="card-detail">{detail}</div>'
            f'<div class="card-foot">{_card_badge(benches, hypothesis)}<span class="card-repos">Skylos {_e(sky_ver)} · {sky["repos"]} repos'
            f"</span></div></div>")
    planned = _planned_rounds(status)
    latest = planned[-1] if planned else {}
    current = next((st for st in latest.get("steps", []) if st["state"] != "done"), None)
    if current:
        label = latest.get("label") or f"Round {latest['number']}"
        latest_ver = _round_skylos_version(ROOT / "groundtruth" / latest["name"], latest)
        now = f"{label} (Skylos {latest_ver}) is in progress ({current['name'][0].lower()}{current['name'][1:]}); these cards update once it is scored."
    else:
        now = ""
    return (f'<div class="cards">{"".join(cards)}</div>'
            f'<p class="cards-note">Dead-code labels were made <strong>before</strong> any tool ran; security findings were labeled afterwards, without tool names. '
            f'{_e(now)} <a href="#scoreboard">Every tool and number</a> · <a href="#grading">How we grade</a></p>')


def _round_state(rnd: dict) -> str:
    bench = ROOT / "groundtruth" / rnd["name"]
    steps = rnd.get("steps", [])
    current = next((step for step in steps if step["state"] != "done"), None)
    repos = len(_load(bench / "run-manifest.json")["repo_cases"]) if (bench / "run-manifest.json").exists() else 0
    ver = _round_skylos_version(bench, rnd)
    where = f"in progress: {current['name'][0].lower()}{current['name'][1:]}" if current else "done"
    if _security_under_review(rnd):
        where += ", security under review"
    return f"{repos} repositories · Skylos {ver} · claims fixed in advance · {where}"


VERIFY = """<pre><code>{verify}</code></pre>
<p class="muted">Every round's releases verify the same way. Rules, data and code:
<a href="https://github.com/{repo}">github.com/{repo}</a>. How the draw, labeling and scoring work:
<a href="https://github.com/{repo}/blob/main/groundtruth/README.md">groundtruth/README.md</a>.</p>"""


def _fold(anchor: str, title: str, subtitle: str, body: str) -> str:
    return (f'<details class="fold" id="{anchor}"><summary><span class="fold-title">{title}</span>'
            f'<span class="fold-sub">{_e(subtitle)}</span></summary><div class="fold-body">{body}</div></details>')


def render() -> str:
    status = _load(ROOT / "site" / "status.json")
    planned = _planned_rounds(status)
    round_folds = []
    for rnd in reversed(planned):
        label = rnd.get("label") or f"Round {rnd['number']}"
        round_folds.append(
            _fold(
                rnd["anchor"],
                f'{_e(label)}: <code>{_e(rnd["name"])}</code>',
                _round_state(rnd),
                _planned_round_body(rnd),
            )
        )
    lang_folds = [
        _fold(
            rnd["anchor"],
            f'{_e(rnd["label"])}: <code>{_e(rnd["name"])}</code>',
            _round_state(rnd),
            _planned_round_body(rnd),
        )
        for rnd in (status.get("other_languages") or [])
    ]
    lang_section = (
        '<h2 id="other-languages">Other languages (Skylos 5.12.0)</h2>'
        '<p class="muted">Blind six-repository cohorts in TypeScript/JavaScript, Go and Rust using the same '
        "two-vendor labeling and scoring pipeline.</p>"
        + "".join(lang_folds)
        if lang_folds else ""
    )
    toc_links = ['<a href="#round-3">Python Round 3</a>'] if any(r.get("anchor") == "round-3" for r in planned) else []
    for rnd in (status.get("other_languages") or []):
        toc_links.append(f'<a href="#{_e(rnd["anchor"])}">{_e(rnd["label"])}</a>')
    toc = f'<nav class="toc" aria-label="Benchmarks">{"".join(toc_links)}</nav>' if len(toc_links) > 1 else ""
    total_rounds = 1 + len(planned)
    scoreboard_sub = (
        f"all tools, all {total_rounds} rounds, and whether the gaps are more than luck"
        if total_rounds > 2 else
        "all tools, both rounds, and whether the gaps are more than luck"
    )
    verify = (
        f"gh release verify py-2026-12-committed --repo {REPO}\n"
        f"gh release download py-2026-12-committed --repo {REPO} --dir committed\n"
        "cd committed && shasum -a 256 -c SHA256SUMS.txt"
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Skylos ground-truth benchmark</title>
<meta name="description" content="Every definition in randomly drawn GitHub repositories labeled before any tool runs, then Skylos and other tools scored against the labels, with exact significance tests.">
<style>{CSS}</style>
</head>
<body>
<main>
<h1>Skylos vs other static analysis tools</h1>
<p class="lede">How often is each tool right? Scored on random GitHub repositories whose code was labeled before any
tool ran on it.</p>
{toc}
{_cards(status)}
{_fold("scoreboard", "Every tool and number", scoreboard_sub, _scoreboard(status))}
{"".join(round_folds)}
{_fold("round-1", "Round 1: <code>py-2026-12</code>", "3 repositories · Skylos 5.11.0 · done · exploratory", _round_1(status))}
{lang_section}
{_fold("grading", "How we grade", "the draw, the labels, the scoring and the statistics", GRADING)}
{_fold("verify", "Check it yourself", "every release is immutable and verifiable", VERIFY.format(verify=_e(verify), repo=REPO))}

<footer>Maintained by the Skylos author. Last updated {_e(_time(status.get("updated_utc", "")))}.</footer>
</main>
{TIP_SCRIPT}
</body>
</html>
"""


def main() -> int:
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
