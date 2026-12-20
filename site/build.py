#!/usr/bin/env python3
"""Render docs/index.html from site/status.json and the frozen benchmark files of every round."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in (ROOT, ROOT / "site"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import latest as newest_round
import overview
from groundtruth.score import TOOL_GROUPS
from groundtruth.significance import better_tool
from viz import esc as _e, figure as _figure, load as _load, maybe as _maybe, more as _more, pct as _pct, table as _table, tabs as _tabs, tip as _tip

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
    if key == "skylos_frozen":
        return f"Skylos code frozen before the draw ({spec.strip()})"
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


def _time(value: str) -> str:
    return f"{value[:10]} {value[11:16]} UTC" if value else ""


def _p(value: float) -> str:
    return f"{value:.4f}" if value >= 0.0001 else "<0.0001"


LABEL_LOGS = {"adjudications.jsonl", "judge-log.jsonl", "judge-retried.jsonl", "audits.jsonl"}


def _is_label(rel: str) -> bool:
    """A file holding a verdict per definition or claim. These stay private: only their hashes are published."""
    parts = Path(rel).parts
    return parts[-1] in LABEL_LOGS or "merged" in parts or (parts[-1].startswith("labels-") and parts[-1].endswith(".jsonl"))


def _release_link(tag: str) -> str:
    if any(r["tag"] == tag and r.get("private") for r in _releases()):
        return f'<code>{_e(tag)}</code> <span class="muted small">private</span>'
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
    body = f'<ul class="notes">{"".join(f"<li>{note}</li>" for note in notes)}</ul>' if notes else ""
    return _more(f"Notes ({len(notes)})", body)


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
    heading = f'<div class="panel-title">{_e(title)}</div>' if title else ""
    return (f'<div class="panel">{heading}{body}'
            f'<div class="fp-axis" aria-hidden="true"><span></span><span class="fp-ticks">{ticks}</span></div></div>')


CERTAINTY = "How certain are these rates?"
FOREST_KEY = ('<div class="viz-legend"><span><span class="key-dot"></span>Measured rate</span><span><span class="key-line"></span>'
              "95% interval. Long lines mean few reports; overlapping lines can be chance.</span></div>")


def _deadcode_rows(scored: dict, group: str, metric: str, tool_names: dict[str, str]) -> list[tuple[str, dict, bool]]:
    rows = []
    for tool in scored["tools"]:
        cell = scored["results"].get(tool, {}).get(group, {}).get("all")
        if cell and group in TOOL_GROUPS.get(tool, ()):
            rows.append((tool_names.get(tool, tool), cell[metric], tool == BASELINE))
    return rows


def _deadcode(bench: Path, notes: list[str], tool_names: dict[str, str] | None = None, correction: str = "") -> str:
    score_path = bench / "results" / "deadcode-score.json"
    if not score_path.exists():
        return ('<p class="muted">No tool has run on these repositories yet. The labels are published first, so the '
                "results cannot shape them.</p>")
    names = tool_names or _round_tool_names(bench)[0]
    scored = _load(score_path)
    certainty = []
    for group in ("definition", "import"):
        chart_prec = _deadcode_rows(scored, group, "precision", names)
        chart_rec = _deadcode_rows(scored, group, "recall", names)
        if not any(rate["total"] for _, rate, _ in chart_prec + chart_rec):
            continue
        panels = (_forest("“Unused” reports that are right", "right", chart_prec)
                  + _forest("Dead code found", "found", chart_rec))
        certainty.append(_figure(f'<span class="cap-title">{_e(GROUP_TITLES[group])}</span>',
                                 f'<div class="panels">{panels}</div>', FOREST_KEY))
        rows = []
        for tool in scored["tools"]:
            cell = scored["results"].get(tool, {}).get(group, {}).get("all")
            if cell and group in TOOL_GROUPS.get(tool, ()):
                rows.append(f"<tr><td>{_e(names.get(tool, tool))}</td>"
                            f"{_rate_cell(cell['precision'])}{_rate_cell(cell['recall'])}</tr>")
        certainty.append(_table(["Tool", "Right", "Found"], rows, {1, 2}) + _side_views(bench, group, names) + _sensitivity(bench, group, names))
    out = ["<h3>Dead code</h3>", f'<p class="notice">{correction}</p>' if correction else "",
           overview.dead_code_by_tool("Every tool", overview.dead_groups(overview.dead_counts(scored), names)),
           f"<h4>{CERTAINTY}</h4>" + "".join(certainty) if certainty else ""]
    return "".join(out) + _notes(notes)


SENSITIVITY = {
    "import": ("without-duplicate-imports", "duplicate-imports.json",
               "imports whose name another import also binds"),
    "definition": ("without-documented-names", "documented-names.json",
                   "definitions named as code in their repository's own docs"),
}


SIDE_VIEWS = (
    ("all-agree", "The same, with only the definitions on which all three AIs agree and without the judge's decisions:"),
    ("without-exports", "The same, without “unneeded export” findings (Skylos SKY-E004, Knip's unused exports). They say that the "
                        "<code>export</code> keyword is not needed, not that the code is dead:"),
)


def _side_views(bench: Path, group: str, names: dict[str, str]) -> str:
    out = []
    for suffix, text in SIDE_VIEWS:
        scored = _maybe(bench / "results" / f"deadcode-score-{suffix}.json")
        if scored is None:
            continue
        rows = [f"<tr><td>{_e(names.get(tool, tool))}</td>{_rate_cell(cell['precision'])}{_rate_cell(cell['recall'])}</tr>"
                for tool in scored["tools"] if group in TOOL_GROUPS.get(tool, ())
                and (cell := scored["results"].get(tool, {}).get(group, {}).get("all"))]
        if rows:
            out.append(f'<p class="muted">{text}</p>' + _table(["Tool", "Precision", "Recall"], rows, {1, 2}))
    return "".join(out)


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
    question = ("The plan, fixed before the draw, leaves these findings out of every tool's score; here they are each way. "
                if overview.tags_left_out(bench) else "The rubric does not say, and ")
    return _more(
        "The GitHub Action question, shown each way",
        '<p class="muted">Is <code>uses: owner/action@v4</code>, a tag that can be moved instead of a fixed commit, a '
        f"real weakness? {question}{'The labelers' if overview.tags_left_out(bench) else 'the labelers'} split: {votes}. Tools without such findings are "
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
        return f'<h3>Security</h3><p class="muted">{_e(waiting)}</p>'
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
        "<h3>Security</h3>" + (f'<p class="notice">{caution}</p>' if caution else "")
        + overview.security_by_tool(
            [(names.get(tool, tool), counts, tool == BASELINE) for tool, counts in overview.round_security_counts(bench).items()])
        + f"<h4>{CERTAINTY}</h4>" + _figure('<span class="cap-title">Security findings that are real</span>',
                                             f'<div class="panels one">{_forest("", "real", chart)}</div>', FOREST_KEY)
        + _table(["Tool", "Locations flagged", "Real", "Unsure, not counted"], rows, {1, 2, 3})
        + _unlisted(bench, names)
        + _action_tags(bench, names)
        + _notes(notes)
    )


def _unlisted(bench: Path, names: dict[str, str]) -> str:
    """For a round that counts listed findings only: the score with everything counted, right below the headline."""
    listed, every = overview.round_security_counts(bench), overview.every_finding_counted(bench)
    parts = []
    for tool, c in every.items():
        own = listed.get(tool) or {"real": 0, "false": 0}
        listed_all, all_all = own["real"] + own["false"], c["real"] + c["false"]
        parts.append(f'{_e(names.get(tool, tool))}: {own["real"]} of the {listed_all} findings it lists are real ({overview.share(own["real"], listed_all)}); '
                     f'with its review items counted too, {c["real"]} of {all_all} ({overview.share(c["real"], all_all)}).')
    if not parts:
        return ""
    return ('<p class="muted">The plan counts the findings a tool lists in its own output. Skylos keeps some findings apart as review items; '
            f'they were labeled as well. {" ".join(parts)}</p>')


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
    ran = {case["repo"] for case in (_maybe(bench / "run-manifest.json") or {}).get("repo_cases") or []}
    if ran:   # a round can be cut to its first repositories before any tool runs
        manifest = {**manifest, "cases": [case for case in manifest["cases"] if case["repo"] in ran]}
    labeling = _maybe(bench / "labeling" / "commitment.json")
    if labeling is None:
        rows = [f'<tr><td><a href="https://github.com/{_e(c["repo"])}">{_e(c["repo"])}</a></td>'
                f'<td><a href="https://github.com/{_e(c["repo"])}/tree/{_e(c["commit_sha"])}"><code>{_e(c["commit_sha"][:10])}</code></a></td>'
                f'<td class="num">{c["stars"]:,}</td></tr>' for c in manifest["cases"]]
        return _table(["Repository", "Pinned commit", "Stars at draw"], rows, {2})
    kinds = {r["repo"]: r["by_kind"] for r in labeling["repos"]}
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


def _repo_count(bench: Path) -> int:
    """Repositories of a round: those the tools ran on, or those drawn while the tools have not run."""
    run = _maybe(bench / "run-manifest.json")
    if run:
        return len(run["repo_cases"])
    return len((_maybe(bench / "manifest.json") or {}).get("cases") or [])


def _standing(status: dict) -> str:
    lines = ['<li><a href="#round-1">Round 1</a>: 3 repositories (Skylos 5.11.0), done. Its tests were chosen after the results, so '
             "they are a guide, not proof.</li>"]
    for rnd in _planned_rounds(status):
        bench = ROOT / "groundtruth" / rnd["name"]
        repos = _repo_count(bench)
        ver = _round_skylos_version(bench, rnd)
        current = next((s for s in rnd["steps"] if s["state"] != "done"), None)
        where = f"in progress: {current['name'][0].lower()}{current['name'][1:]}" if current else "done"
        label = rnd.get("label") or f"Round {rnd['number']}"
        lines.append(f'<li><a href="#{_e(rnd["anchor"])}">{_e(label)}</a>: {repos} repositories (Skylos {_e(ver)}), '
                     f"claims fixed before the draw; {_e(where)}.</li>")
    lines.append("<li>Proving a claim takes a win repository by repository; with three claims corrected together "
                 "that needs at least 7 repositories all pointing the same way (8 gives p = 0.0078, Holm-corrected 0.023).</li>")
    return f'<div class="standing"><div class="standing-title">Where the rounds are</div><ul>{"".join(lines)}</ul></div>'


def _covers(bench: Path) -> list[str]:
    """The parts the round's plan covers; plans that name none cover both."""
    return (_maybe(bench / "plan.json") or {}).get("parts") or ["dead_code", "security"]


def _planned_round_body(rnd: dict) -> str:
    bench = ROOT / "groundtruth" / rnd["name"]
    plan = _load(bench / "plan.json")
    dead_names, sec_names = _round_tool_names(bench, rnd)
    results = tests = ""
    has_dead = (bench / "results" / "deadcode-score.json").exists()
    if has_dead or (bench / "security" / "precision.json").exists():
        results = (
            (_deadcode(bench, rnd.get("result_notes", []), dead_names, rnd.get("correction", "")) if has_dead
             else '<p class="muted">This round measured security only.</p>')
            + ('<p class="muted">This round measured dead code only.</p>' if _covers(bench) == ["dead_code"]
               else _security(bench, rnd.get("security_status", "The security findings are being labeled."), rnd.get("security_notes", []), sec_names,
                              rnd.get("security_caution", "")))
        )
        tests = _significance(bench, rnd.get("significance_notes", []), dead_names, sec_names)
    current = next((s for s in rnd["steps"] if s["state"] != "done"), None)
    progress = _steps(rnd["steps"])
    plan_url = f"https://github.com/{REPO}/blob/main/groundtruth/{_e(rnd['name'])}"
    links = f'<a href="{plan_url}/PLAN.md">Plan</a>'
    if (bench / "DEVIATIONS.md").exists():
        links += f' · <a href="{plan_url}/DEVIATIONS.md">Deviations and corrections</a>'
    repos = _repos(bench) if (bench / "manifest.json").exists() else ""
    return (
        f'<p class="round-state">{_e(_round_state(rnd))}. {links}</p>'
        + (f'<p class="notice">{rnd["labeler_note"]}</p>' if rnd.get("labeler_note") else "")
        + (f"<h3>Progress</h3>{progress}" if current else "")
        + results
        + "<h3>Details</h3>"
        + _more("Are the gaps proven?", _claims(plan, bench, dead_names, sec_names, _security_under_review(rnd)) + tests)
        + ("" if current else _more("How this round was run", f'<p class="muted">{_e(rnd["summary"])}</p>{progress}'))
        + _more("Repositories", repos)
        + _more("Tools and versions", _tools_plan(plan, bench, rnd))
    )


def _round_1(status: dict) -> str:
    dead_names, sec_names = _round_tool_names(ROUND_1)
    return (
        '<p class="round-state">3 repositories · Skylos 5.11.0 · exploratory: its tests were chosen after the results.</p>'
        + _deadcode(ROUND_1, status.get("result_notes", []), dead_names)
        + _security(ROUND_1, status.get("security_status", ""), status.get("security_notes", []), sec_names)
        + "<h3>Details</h3>"
        + _more("Are the gaps proven?", _significance(ROUND_1, status.get("significance_notes", []), dead_names, sec_names))
        + _more("How this round was run", _steps(status["steps"]))
        + _more("Repositories", '<p class="muted">Drawn at random from GitHub\'s 1,000 most-starred Python repositories created '
                "since June 2026, skipping any used before in Skylos development or named in its source.</p>" + _repos(ROUND_1))
        + _more("Tools and versions", _tools_round_1(_load(ROUND_1 / "FROZEN.json")))
    )


METHOD = """
<h2>How it works</h2>
<ol class="grading">
<li><span class="strong">Draw.</span> Repositories are picked at random from popular new ones that Skylos was never developed on.</li>
<li><span class="strong">Label.</span> AIs mark every function, class and import as used or unused before any tool runs. They are never
told what a tool said.</li>
<li><span class="strong">Run.</span> Every tool runs at a pinned version with its default settings.</li>
<li><span class="strong">Score.</span> Reports are matched to the labels. Security findings are labeled afterwards, without the tool's name.</li>
</ol>
<p class="muted">The Skylos author runs this benchmark. That is why the plan and the dead-code labels are published in locked
releases before any tool runs.</p>
"""

GRADING = """
<ol class="grading">
<li><span class="strong">Repositories nobody tuned on.</span> The rules, and for later rounds the plan, are committed
first, and that commit's SHA is the random seed. Repositories are ranked by a hash of the seed and their name, from
GitHub's most-starred repositories in that language created since June 2026, and the first ones with 150 to 600 definitions
are taken. Anything named in Skylos's source, used before in its development or owned by its author is skipped. The
commit is pinned at the draw.</li>
<li><span class="strong">Every definition, not just what tools report.</span> A parser, not a tool under test, lists
every function, method, class and imported name, tests included. Because the list does not come from any tool, a dead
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
<li>The dead-code rounds of 17 December 2026 use three labelers from three companies: Claude, Codex and Google Gemini. What all three
agree on is final. In the Python, TypeScript and Rust rounds two votes for "alive" are also final: on 1,844 Go definitions with all three
labels, a third vote changed almost nothing, and the rule was published that day, after labeling had started and before any tool ran.
A fresh Claude session decides each of the others. It sees the code and the three opinions without names, and its reasons
are published. The score without those decisions is always shown next to it.</li>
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
only. Every location any tool flags goes into one packet without the tool's name, rule or message. The labelers decide
whether a real weakness of the claimed kind is at that line. A location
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
round 2's dead labels too. Python round 3 and the first TypeScript, Go and Rust rounds had no human audit.</li>
<li>In Python round 3 and the first TypeScript, Go and Rust rounds, both labelers' programs also loaded the maintainer's
personal instruction files, which name Skylos. They held no findings or labels. Later rounds run without them.</li>
<li>Other tools run with their defaults. A project that configures Ruff to skip <code>__init__.py</code> re-exports
would see fewer false alarms from it.</li>
<li>The maintainer of this benchmark is the Skylos author. That is why the plan and the dead-code labels are
published before any tool runs, and why everything needed to rerun it is public.</li>
</ul>
"""

PAGE_SCRIPT = """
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
  const select = (panel) => {
    for (const other of panel.parentElement.children) {
      const on = other === panel, tab = document.getElementById("tab-" + other.id);
      other.classList.toggle("on", on);
      tab.setAttribute("aria-selected", on);
      tab.tabIndex = on ? 0 : -1;
      if (on) tab.parentElement.scrollLeft = tab.offsetLeft - tab.parentElement.offsetLeft - 60;
    }
  };
  const reveal = () => {
    const target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!target) return;
    for (let n = target; n; n = n.parentElement) {
      if (n.matches(".tabpanel")) select(n);
      if (n.matches("details")) n.open = true;
    }
    if (!target.matches(".tabpanel")) return target.scrollIntoView();
    const bar = document.querySelector(".tabs.main"), top = bar.parentElement.querySelector(".tabpanels").offsetTop - bar.offsetHeight;
    if (window.scrollY > top) window.scrollTo(0, top);
  };
  document.querySelectorAll(".tabpanels").forEach((panels) => select(panels.firstElementChild));
  document.querySelectorAll("[role=tablist]").forEach((list) => list.addEventListener("keydown", (e) => {
    const all = [...list.children], at = all.indexOf(document.activeElement);
    const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 }[e.key];
    if (at < 0 || to === undefined) return;
    e.preventDefault();
    const next = all[(to + all.length) % all.length];
    next.focus();
    next.click();
  }));
  window.addEventListener("hashchange", reveal);
  reveal();
})();
</script>
"""

CSS = """
:root{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6a66;--line:#e4e2dd;--card:#ffffff;--accent:#2f5d8a;--done:#2f7a4f;--prog:#a46a1f;
--viz-accent:#257de0;--viz-other:#8a8a8a;--axis:#c2c2c2;--right:#00b894;--wrong:#f47230;--missed:#cbc9c3}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe7;--muted:#a3a19b;--line:#33322f;--card:#1e1e1c;--accent:#8db6e0;--done:#6fbf8d;--prog:#e0a85a;
--viz-accent:#338ced;--viz-other:#7d7d7d;--axis:#474747;--right:#00a888;--wrong:#e76624;--missed:#5b5a56}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:1040px;margin:0 auto;padding:40px 20px 80px}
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
h1{font-size:30px}
.lede{font-size:17px}
.verdict{display:inline-block;font-weight:600;font-size:13px;padding:1px 9px;border-radius:10px;margin:0 6px 2px 0}
.verdict.yes{background:color-mix(in srgb,var(--done) 18%,transparent);color:var(--done)}
.verdict.no{background:color-mix(in srgb,var(--prog) 16%,transparent);color:var(--prog)}
.verdict.wait{background:var(--line);color:var(--muted)}
.notice{border-left:3px solid var(--prog);background:color-mix(in srgb,var(--prog) 10%,transparent);padding:10px 14px;border-radius:0 8px 8px 0;font-size:15px}
.js .tabpanel{display:none}
.js .tabpanel.on{display:block}
.tabs{margin:22px 0 24px;border-bottom:1px solid var(--line)}
.tabs.main{position:sticky;top:0;z-index:5;background:var(--bg)}
.tabs>div{display:flex;gap:2px;overflow-x:auto;scrollbar-width:none}
.tabs a{padding:11px 14px 9px;border-bottom:3px solid transparent;color:var(--muted);text-decoration:none;font-size:15px;font-weight:600;white-space:nowrap}
.tabs a:hover{color:var(--fg)}
.tabs a:focus-visible{outline:2px solid var(--accent);outline-offset:-3px;border-radius:6px}
.tabs a[aria-selected=true]{color:var(--fg);border-color:var(--viz-accent)}
.tabs.sub{border:0;margin:0 0 14px}
.tabs.sub>div{gap:6px}
.tabs.sub a{padding:5px 14px;border:1px solid var(--line);border-radius:16px;font-size:14px}
.tabs.sub a[aria-selected=true]{background:var(--fg);color:var(--bg);border-color:var(--fg)}
.tabpanel [id]{scroll-margin-top:64px}
.tabpanel,.tabpanel .tabpanel{scroll-margin-top:100vh}
.tabpanel h2:first-child{margin-top:8px;border:0;padding:0}
.round-state{font-size:14px;color:var(--muted);margin:0 0 4px}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:0 0 20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.tile-label{font-size:14px;color:var(--muted)}
.tile-value{font-size:40px;font-weight:650;line-height:1.15;margin:4px 0}
.tile-detail{font-size:13px;color:var(--muted)}
.takeaways{margin:0 0 24px;padding-left:20px}
.takeaways li{margin:6px 0}
.viz{margin:0 0 20px;padding:18px 20px 14px;border-radius:10px}
.viz figcaption{margin-bottom:12px}
.viz .cap-title{display:block;font-size:17px}
.cap-sub{display:block;color:var(--muted);font-size:14px;max-width:760px}
.bar-scroll{overflow-x:auto}
.bars th,.bars td,.scorecard th,.scorecard td{border:0;padding:5px 10px 5px 0}
.bars thead th{color:var(--muted);font-weight:500;padding-bottom:8px}
.bars th[scope=row]{color:var(--fg);font-weight:400;font-size:14px;width:1%}
.bars td.num{width:1%;padding-left:8px}
.bars .em th[scope=row],.bars .em td{font-weight:650}
.bars .bar-cell{width:99%;min-width:160px;vertical-align:middle}
.bars tbody th,.bars tbody td{vertical-align:middle}
.bar-group th{color:var(--fg);font-weight:650;padding:16px 0 4px}
tbody tr.bar-group:first-child th{padding-top:4px}
.stack{display:flex;gap:2px;height:16px}
.seg{min-width:2px;border-radius:0}
.seg:last-child{border-radius:0 4px 4px 0}
.seg:hover{filter:brightness(1.1)}
.seg.right,.sw.right{background:var(--right)}
.seg.wrong,.sw.wrong{background:var(--wrong)}
.seg.missed,.sw.missed{background:var(--missed)}
.scorecard td,.scorecard th{white-space:normal;vertical-align:top;padding:12px 18px 12px 0}
.scorecard tbody tr{border-top:1px solid var(--line)}
.scorecard td{width:43%;min-width:170px}
.scorecard th[scope=row] a{display:block;font-size:15px;font-weight:650}
.scorecard th[scope=row] span{font-weight:400}
.vs{display:grid;grid-template-columns:82px 1fr 84px;align-items:center;gap:8px;min-height:24px;font-size:13px;color:var(--muted)}
.vs.em{color:var(--fg);font-weight:650}
.vs-track{height:8px;border-radius:4px;background:var(--line);overflow:hidden}
.vs-fill{display:block;height:100%;background:var(--viz-other);border-radius:0 4px 4px 0}
.vs.em .vs-fill{background:var(--viz-accent)}
.vs-value{font-variant-numeric:tabular-nums;white-space:nowrap}
.vs-n{font-weight:400;color:var(--muted);font-size:12px}
details.more{border:1px solid var(--line);border-radius:8px;background:var(--card);margin:0 0 6px}
details.more>summary{cursor:pointer;padding:10px 14px;font-size:14px;font-weight:600}
details.more>summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:8px}
.more-body{padding:0 14px 12px}
table.rounds{font-size:14px}
table.rounds th,table.rounds td{text-align:left;vertical-align:top;padding:9px 12px 9px 0;border-top:1px solid var(--line);white-space:nowrap}
table.rounds td.wrap{white-space:normal;min-width:220px}
table.rounds thead th{white-space:normal;vertical-align:bottom;font-weight:600;color:var(--muted);font-size:13px}
table.rounds tbody th[scope=row]{white-space:normal;min-width:80px}
table.rounds tbody th[scope=row] .flag{display:inline-block;margin-top:3px}
table.rounds td:last-child,table.rounds th:last-child{padding-right:0}
table.rounds th,table.rounds td{border-bottom:0}
table.rounds tr.group th{padding-top:20px;font-size:15px;border-top:0}
table.rounds tr.group th a{font-weight:650}
.vsline .who{display:inline-block;min-width:86px;color:var(--muted)}
.mini{display:inline-block;width:42px;height:8px;margin-right:6px;background:var(--line);border-radius:0 4px 4px 0;overflow:hidden;vertical-align:1px}
.mini>span{display:block;height:100%;background:var(--viz-other);border-radius:0 4px 4px 0}
.mini.em>span{background:var(--viz-accent)}
h2.part{margin:44px 0 14px;padding-top:22px;border-top:2px solid var(--fg)}
h2.part span{font-size:15px;font-weight:400;margin-left:6px}
.rb-row{display:grid;grid-template-columns:200px 1fr 190px;align-items:center;column-gap:14px;min-height:28px;font-size:14px;border-radius:4px}
.rb-row:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.rb-row.em .rb-name,.rb-pct{font-weight:650}
.rb-group{font-weight:650;font-size:14px;padding:14px 0 2px}
.rb-group:first-child{padding-top:0}
.rb-plot{position:relative;height:28px;background-image:linear-gradient(to right,var(--line) 1px,transparent 1px);background-size:25% 100%;box-shadow:inset -1px 0 0 var(--line)}
.rb-bar{position:absolute;left:0;top:7px;height:14px;background:var(--viz-other);border-radius:0 4px 4px 0}
.rb-row.em .rb-bar{background:var(--viz-accent)}
.rb-row:hover .rb-bar{filter:brightness(1.1)}
.rb-ci{position:absolute;top:9px;height:10px;border:solid var(--fg);border-width:0 2px;background:linear-gradient(var(--fg),var(--fg)) center/100% 2px no-repeat;opacity:.62}
.rb-value{white-space:nowrap;font-variant-numeric:tabular-nums}
.rb-n,.rb-open{color:var(--muted);font-size:13px}
.rb-axis{min-height:20px}
.rb-ticks{position:relative;height:18px;font-size:12px;color:var(--muted);font-variant-numeric:tabular-nums}
.rb-ticks span{position:absolute;top:2px;transform:translateX(-50%)}
.key-ci{display:inline-block;width:22px;height:10px;border:solid var(--fg);border-width:0 2px;background:linear-gradient(var(--fg),var(--fg)) center/100% 2px no-repeat;opacity:.62;margin-right:6px;vertical-align:-1px}
.seg.accent{background:var(--viz-accent)}
.seg.other{background:var(--viz-other)}
.chart-note{font-size:13px;color:var(--muted);margin:10px 0 2px;max-width:760px}
.chart-lead{font-size:14px;margin:0 0 8px}
.flag{font-size:12px;font-weight:500;padding:1px 7px;border-radius:9px;background:color-mix(in srgb,var(--prog) 16%,transparent);color:var(--fg);white-space:nowrap}
details.round{border:1px solid var(--line);border-radius:8px;background:var(--card);margin:8px 0}
details.round>summary{cursor:pointer;padding:12px 14px;font-size:15px}
details.round>summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:8px}
details.round .round-body{padding:0 16px 16px}
section.lang>h2{margin-top:40px}
.latest{font-size:15px;margin:18px 0 6px;font-weight:600}
code.hash{color:var(--muted);font-size:12px;word-break:break-all}
.ok{color:var(--done);white-space:nowrap}
.bad{color:var(--wrong);font-weight:600;white-space:nowrap}
.small{font-size:13px}
table.data th,table.data td{padding:6px 10px 6px 0;text-align:left}
tr.em td{font-weight:650}
@media (max-width:720px){
.tiles{grid-template-columns:1fr}
.scorecard thead{display:none}
.scorecard tr,.scorecard td,.scorecard th{display:block;width:auto;padding:6px 0}
.scorecard td::before{content:attr(data-label);display:block;font-size:13px;margin-bottom:2px}
.viz{padding:14px 12px 10px}
.rb-row{grid-template-columns:1fr auto;row-gap:0;padding:4px 0}
.rb-plot,.rb-ticks{grid-column:1/-1;order:1}
.rb-axis>span:not(.rb-ticks){display:none}
.rb-ticks span:first-child{transform:none}.rb-ticks span:last-child{transform:translateX(-100%)}
.bars,.bars thead,.bars tbody{display:block}
.bars tr{display:grid;grid-template-columns:minmax(0,1fr) repeat(var(--numbers),52px);align-items:end;margin-bottom:8px}
.bars th,.bars td,.bars th[scope=row],.bars td.num{width:auto;padding:2px 0;font-size:13px;white-space:normal;overflow-wrap:anywhere}
.bars thead th{font-size:12px;line-height:1.25}
.bars thead .sw{display:block;margin:0 0 3px auto}
.bars thead .bar-cell{display:none}
.bars .bar-cell{grid-column:1/-1;order:1;min-width:0}
.bars .bar-group th{grid-column:1/-1;padding-top:10px}
}
"""


def _all_python_benches(status: dict) -> list[tuple[str, Path, dict | None]]:
    benches: list[tuple[str, Path, dict | None]] = [("Round 1", ROUND_1, None)]
    for rnd in _planned_rounds(status):
        label = rnd.get("label") or f"Round {rnd['number']}"
        benches.append((label, ROOT / "groundtruth" / rnd["name"], rnd))
    return benches


def _headline_benches(status: dict, *, security: bool = False) -> tuple[str, list[tuple[str, Path, dict | None]]]:
    """Select the latest Skylos version group that has scored results, never blending versions."""
    by_version: dict[str, list[tuple[str, Path, dict | None]]] = {}
    version_order: list[str] = []
    for label, bench, cfg in _all_python_benches(status):
        has_dead = (bench / "results" / "deadcode-score.json").exists()
        has_sec = (bench / "security" / "precision.json").exists()
        if not (has_sec if security else has_dead):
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
    newest, *older = reversed(_planned_rounds(status))
    for rnd in [newest, *(status.get("other_languages") or []), *older]:
        bench = ROOT / "groundtruth" / rnd["name"]
        plan = _load(bench / "plan.json")
        dead_names, sec_names = _round_tool_names(bench, rnd)
        result = _maybe(bench / "significance.json")
        by_id = {r["hypothesis"]: r for r in (result or {}).get("comparisons", []) if r.get("hypothesis")}
        label = rnd.get("label") or f"Python round {rnd['number']}"
        ver = _round_skylos_version(bench, rnd)
        for hypothesis in plan["hypotheses"]["primary"]:
            row = by_id.get(hypothesis["id"])
            if result is None:
                outcome, counts = f'<span class="verdict wait">Waiting</span> tested once {_e(label)} is fully scored', ""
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
        rows.append(f'<tr><td class="wrap"><span class="strong">Python round 1: every Skylos-versus-tool comparison '
                    f'({len(comparisons)})</span><div class="muted small">Exploratory (Skylos 5.11.0), chosen after the results'
                    f'{"; beyond chance: " + _e(named) if named else ""}</div></td><td class="wrap">{outcome}</td></tr>')
    return _table(["Claim", "Proven?"], rows)


def _round_state(rnd: dict) -> str:
    bench = ROOT / "groundtruth" / rnd["name"]
    steps = rnd.get("steps", [])
    current = next((step for step in steps if step["state"] != "done"), None)
    repos = _repo_count(bench)
    ver = _round_skylos_version(bench, rnd)
    where = f"in progress: {current['name'][0].lower()}{current['name'][1:]}" if current else "done"
    if _security_under_review(rnd):
        where += ", security under review"
    return f"{repos} repositories · Skylos {ver} · claims fixed in advance · {where}"


VERIFY = """<pre><code>{verify}</code></pre>
<p class="muted">Every round's releases verify the same way. Rules, data and code:
<a href="https://github.com/{repo}">github.com/{repo}</a>. How the draw, labeling and scoring work:
<a href="https://github.com/{repo}/blob/main/groundtruth/README.md">groundtruth/README.md</a>.</p>"""


RIVALS = {"typescript": "knip", "go": "go_deadcode", "rust": None}
TAB_IDS = {"ts": "typescript", "go": "go", "rs": "rust"}


def _tab_id(rnd: dict) -> str:
    return TAB_IDS.get(rnd["name"].split("-")[0], rnd["anchor"])


def _languages(status: dict, *, security: bool = False) -> tuple[str, list[overview.Language]]:
    """Every cohort scored with the latest Skylos version, for dead code or for security, so that totals never mix versions."""
    version, python = _headline_benches(status, security=security)
    scored = ("security", "precision.json") if security else ("results", "deadcode-score.json")
    names = _round_tool_names(*python[-1][1:])[0]
    out = [overview.Language("Python", "python", "vulture", [bench for _, bench, _ in python], names)]
    for rnd in status.get("other_languages") or []:
        bench = ROOT / "groundtruth" / rnd["name"]
        if bench.joinpath(*scored).exists() and _round_skylos_version(bench, rnd) == version:
            tab = _tab_id(rnd)
            label = rnd["label"].split(" / ")[0]
            out.append(overview.Language(label, tab, RIVALS.get(tab), [bench], _round_tool_names(bench, rnd)[0]))
    return version, out


def _language_tabs(status: dict) -> list[tuple[str, str, str]]:
    """One tab per language, with its rounds newest first when there are several."""
    by_tab: dict[str, list[dict]] = {}
    for rnd in status.get("other_languages") or []:
        by_tab.setdefault(_tab_id(rnd), []).append(rnd)
    tabs = []
    for tab, rounds in by_tab.items():
        title = _e(rounds[0]["label"].split(" / ")[0])
        if len(rounds) == 1:
            body = f'<div id="{_e(rounds[0]["anchor"])}">{_planned_round_body(rounds[0])}</div>'
        else:
            newest_first = list(enumerate(rounds, 1))[::-1]
            body = _tabs(f"{title} rounds", [(r["anchor"], f"Round {n}", _planned_round_body(r)) for n, r in newest_first], "sub")
        tabs.append((tab, title, body))
    return tabs


def _in_progress(status: dict) -> str:
    latest = (_planned_rounds(status) or [{}])[-1]
    current = next((step for step in latest.get("steps", []) if step["state"] != "done"), None)
    if current is None:
        return ""
    label = latest.get("label") or f"Round {latest['number']}"
    version = _round_skylos_version(ROOT / "groundtruth" / latest["name"], latest)
    return (f'<p class="notice">{_e(label)} (Skylos {_e(version)}) is in progress ({_e(current["name"][0].lower() + current["name"][1:])}); '
            "these numbers update once it is scored.</p>")


def _python_tab(status: dict) -> str:
    rounds = [(rnd["anchor"], _e(rnd.get("label") or f"Round {rnd['number']}"), _planned_round_body(rnd))
              for rnd in reversed(_planned_rounds(status))]
    return _tabs("Python rounds", [*rounds, ("round-1", "Round 1", _round_1(status))], "sub")


LANGS = (("python", "Python"), ("typescript", "TypeScript / JavaScript"), ("go", "Go"), ("rust", "Rust"))
DEAD_RIVAL = {"python": "vulture", "typescript": "knip", "go": "go_deadcode", "rust": None}
CODE_WORD = {"python": "Python", "typescript": "TS/JS", "go": "Go", "rust": "Rust"}
LABELS_PRIVATE_SINCE = "20 December 2026"
STEP_MEANING = {
    "plan": "Claims, tests and tool versions, fixed before the draw. This release's commit is the draw's random seed.",
    "committed": "The hash of the AI's dead-code labels.",
    "labels": "Every definition's dead-code label. Only their hashes are public.",
    "run": "Every tool's raw output, the security findings to label, and the hash of which tool made each.",
    "security-committed": "The hashes of the security findings and of which tool made each.",
    "security-labeled": "The hashes of the security labels.",
    "adjudicated": "A third AI's decisions on the claims the two labelers split on. Only their hashes are public.",
    "results": "The scores and the answer key. Only the labels' hashes are public.",
    "security": "The security scores and the answer key. Only the labels' hashes are public.",
    "stats": "The significance tests.",
    "corrections": "Corrections to results already published, with this round's files as corrected.",
}
STEP_ORDER = list(STEP_MEANING)


class RoundView:
    """One round of one language, in the order the page lists them."""

    def __init__(self, lang: str, number: int, name: str, anchor: str, cfg: dict | None) -> None:
        self.lang, self.number, self.name, self.anchor, self.cfg = lang, number, name, anchor, cfg
        self.bench = ROOT / "groundtruth" / name
        self.title = f"{dict(LANGS)[lang].split(' / ')[0]} round {number}"


def _round_views(status: dict) -> list[RoundView]:
    views = [RoundView("python", 1, ROUND_1.name, "round-1", None)]
    views += [RoundView("python", rnd["number"], rnd["name"], rnd["anchor"], rnd) for rnd in _planned_rounds(status)]
    seen: dict[str, int] = {}
    for rnd in status.get("other_languages") or []:
        tab = _tab_id(rnd)
        seen[tab] = seen.get(tab, 0) + 1
        views.append(RoundView(tab, seen[tab], rnd["name"], rnd["anchor"], rnd))
    return views


def _started(view: RoundView, status: dict) -> str:
    steps = (view.cfg or {}).get("steps") or status.get("steps") or [{}]
    return str(steps[0].get("time", ""))[:10]


def _releases() -> list[dict]:
    return _maybe(ROOT / "site" / "releases.json") or []


def _round_releases(view: RoundView) -> list[dict]:
    pattern = re.compile(re.escape(view.name) + "-(" + "|".join(map(re.escape, STEP_ORDER)) + ")$")
    own = [dict(r, step=m.group(1)) for r in _releases() if (m := pattern.match(r["tag"]))]
    fixes = [dict(r, step="corrections") for r in _releases()
             if not pattern.match(r["tag"]) and any(a["name"].startswith(view.name + "--") for a in r["assets"])]
    return sorted(own + fixes, key=lambda r: r["published"])


def _settled(view: RoundView) -> str:
    """How the security labels were settled, read from the published merge output."""
    security = overview.view_dir(view.bench / "security")
    final = security / "merged" / "final_labels.jsonl"
    if not final.exists():
        return ""
    how: dict[str, int] = {}
    for row in overview.read_jsonl(final):
        how[row["provenance"]] = how.get(row["provenance"], 0) + 1
    deciders = {row.get("adjudicator") for row in overview.read_jsonl(view.bench / "security" / "adjudications.jsonl")} \
        if (view.bench / "security" / "adjudications.jsonl").exists() else set()
    third = any(str(who).startswith("gemini") for who in deciders)
    parts = []
    if how.get("single_ai"):
        parts.append(f"one AI labeled {how['single_ai']}")
    if how.get("unanimous_ai"):
        parts.append(f"two AIs agreed on {how['unanimous_ai']}")
    if how.get("adjudicated"):
        parts.append(f"a third AI (Gemini) decided {how['adjudicated']} the two split on" if third
                     else f"the maintainer reviewed {how['adjudicated']} that the AI was unsure of")
    if how.get("pending_adjudication"):
        parts.append(f"{how['pending_adjudication']} are open: the two split and the maintainer has not decided, so they are not counted")
    text = "; ".join(parts)
    return text[:1].upper() + text[1:] + "." if text else ""


def _share(part: int, whole: int) -> str:
    return f'{_pct(part / whole)} <span class="muted">{part}/{whole}</span>' if whole else '<span class="muted">–</span>'


def _bar(part: int, whole: int, emphasis: bool) -> str:
    return (f'<span class="mini{" em" if emphasis else ""}" aria-hidden="true"><span style="width:{100 * part / whole if whole else 0:.1f}%"></span></span>')


def _vs(lines: list[tuple[str, str]]) -> str:
    return "".join(f'<div class="vsline"><span class="who">{_e(name)}</span> {value}</div>' for name, value in lines if value)


def _dead_cell(view: RoundView) -> str:
    dead = overview.dead_counts(_maybe(view.bench / "results" / "deadcode-score.json"))
    if _covers(view.bench) == ["security"]:
        return '<span class="muted">not measured</span>'
    names = _round_tool_names(view.bench, view.cfg)[0]
    lines = []
    for tool in ("skylos", DEAD_RIVAL[view.lang]):
        counts = dead.get((tool, "definition")) if tool else None
        if counts is not None:
            reported = counts["right"] + counts["wrong"]
            lines.append((names.get(tool, tool).split(" ")[0] if tool != "go_deadcode" else "go deadcode",
                          _bar(counts["right"], reported, tool == BASELINE) + _share(counts["right"], reported) if reported
                          else f'<span class="muted">no reports, {counts["missed"]} dead missed</span>'))
    return _vs(lines)


def _sec_cell(view: RoundView) -> str:
    if _covers(view.bench) == ["dead_code"]:
        return '<span class="muted">not measured</span>'
    counts = overview.round_tool_counts(view.bench)
    if not counts:
        return '<span class="muted">not scored yet</span>'
    lines = []
    for tool, name in (("skylos", "Skylos"), ("semgrep", "Semgrep")):
        c = counts.get(tool)
        if c is not None:
            opened = f' <span class="muted">+{c["open"]} open</span>' if c["open"] else ""
            settled = c["real"] + c["false"]
            lines.append((name, (_bar(c["real"], settled, tool == BASELINE) if settled else "") + _share(c["real"], settled) + opened))
    return _vs(lines)


def _locked_cell(view: RoundView) -> str:
    rel = _round_releases(view)
    if not rel:
        return '<span class="muted">–</span>'
    locked = sum(r["immutable"] for r in rel)
    mark = "✓" if locked == len(rel) else "!"
    return f'<a href="#proof-{_e(view.name)}">{mark} {locked} of {len(rel)}</a>'


def _round_flags(view: RoundView) -> str:
    flags = []
    if _security_under_review(view.cfg):
        flags.append('<span class="flag">security under review</span>')
    if view.number == 1 and view.lang == "python":
        flags.append('<span class="flag">exploratory</span>')
    return " ".join(flags)


def _rounds_table(views: list[RoundView], status: dict) -> str:
    rows = []
    for lang, title in LANGS:
        group = [v for v in views if v.lang == lang]
        if not group:
            continue
        repos = sum(_repo_count(v.bench) for v in group)
        rows.append(f'<tr class="group"><th colspan="7" scope="rowgroup"><a href="#{lang}">{_e(title)}</a> '
                    f'<span class="muted">{len(group)} round{"s" if len(group) > 1 else ""} · {repos} repositories</span></th></tr>')
        for v in reversed(group):
            rows.append(
                f'<tr><th scope="row"><a href="#{_e(v.anchor)}">Round {v.number}</a> {_round_flags(v)}</th>'
                f'<td>{_e(_started(v, status))}</td><td class="num">{_repo_count(v.bench)}</td>'
                f'<td>{_e(_round_skylos_version(v.bench, v.cfg))}</td>'
                f'<td>{_dead_cell(v)}</td><td>{_sec_cell(v)}</td><td>{_locked_cell(v)}</td></tr>')
    head = ("<tr><th>Round</th><th>Started</th><th>Repos</th><th>Skylos</th><th>“Unused” reports that are right</th>"
            "<th>Security findings that are real</th><th>Locked</th></tr>")
    return chart_block(
        "Every round",
        "One row per round, newest first. Each round drew fresh repositories and ran one Skylos version, so rounds are not added "
        "together. Click a round for everything it measured.",
        f'<div class="bar-scroll"><table class="rounds"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>')


def chart_block(title: str, subtitle: str, body: str) -> str:
    return overview.chart(title, subtitle, body)


def _round_fold(view: RoundView, status: dict) -> str:
    body = _round_1(status) if view.cfg is None else _planned_round_body(view.cfg)
    summary = (f'<strong>{_e(view.title)}</strong> <span class="muted">{_e(_started(view, status))} · {_repo_count(view.bench)} repos · '
               f'Skylos {_e(_round_skylos_version(view.bench, view.cfg))}</span> {_round_flags(view)}')
    return f'<details class="round" id="{_e(view.anchor)}"><summary>{summary}</summary><div class="round-body">{body}</div></details>'


def _round_sections(views: list[RoundView], status: dict) -> str:
    out = []
    for lang, title in LANGS:
        group = [v for v in views if v.lang == lang]
        if group:
            out.append(f'<section class="lang" id="{lang}"><h2>{_e(title)}</h2>'
                       + "".join(_round_fold(v, status) for v in reversed(group)) + "</section>")
    return "".join(out)


def _round_hashes(view: RoundView) -> list[tuple[Path, str, str]]:
    """(file, hash published for it, what it is) for every file a round committed to by hash before its scores."""
    out = []
    labeling = _maybe(view.bench / "labeling" / "commitment.json") or {}
    if labeling.get("manifest_sha256"):
        out.append((view.bench / "manifest.json", labeling["manifest_sha256"], "The drawn repositories and their commits"))
    if labeling.get("packet_sha256"):
        out.append((view.bench / "labeling" / "packet.jsonl", labeling["packet_sha256"], "Every definition to label for dead code"))
    sec = view.bench / "security"
    commit = _maybe(sec / "commitment.json") or {}
    for key, name, what in (("manifest_sha256", "../run-manifest.json", "The commits every tool ran on"),
                            ("packet_sha256", "packet.jsonl", "The security findings to label, with no tool names"),
                            ("key_sha256", "key.json", "Which tools flagged each finding"),
                            ("run_results_sha256", "run_results_security.json", "Every tool's security output")):
        if commit.get(key):
            out.append(((sec / name).resolve(), commit[key], what))
    withheld = (_maybe(sec / "WITHHELD.json") or {}).get("withheld_until_the_score") or {}
    for name, info in sorted(withheld.items()):
        if isinstance(info, dict) and info.get("sha256"):
            out.append((sec / name, info["sha256"], f"Security labels by {name.removeprefix('labels-').removesuffix('.jsonl').title()}"))
    return [(path, sha, what) for path, sha, what in out if path.exists()]


def _hash_list(view: RoundView) -> str:
    import hashlib
    rows = []
    for path, sha, what in _round_hashes(view):
        rel = path.relative_to(ROOT).as_posix()
        same = hashlib.sha256(path.read_bytes()).hexdigest() == sha
        state = '<span class="ok">✓ file matches</span>' if same else '<span class="bad">file differs</span>'
        name = f'<code>{_e(rel.removeprefix("groundtruth/" + view.name + "/"))}</code>'
        if _is_label(rel):
            what += ". Private, shared on request"
        else:
            name = f'<a href="https://github.com/{REPO}/blob/main/{_e(rel)}">{name}</a>'
        rows.append(f'<tr><td>{name}<div class="muted small">{_e(what)}</div></td><td><code class="hash">{_e(sha)}</code></td><td>{state}</td></tr>')
    return _table(["File", "Published SHA-256", "Today"], rows) if rows else ""


def _repo_security_table(view: RoundView) -> str:
    manifest = _maybe(view.bench / "manifest.json") or {}
    per_repo = overview.round_repo_counts(view.bench)
    rows = []
    for case in manifest.get("cases") or []:
        repo, commit = case["repo"], case.get("commit_sha", "")
        cells = []
        for tool in ("skylos", "semgrep"):
            c = per_repo.get(repo, {}).get(tool, overview.Counter())
            cells.append(f'<td class="num">{c["real"]}</td><td class="num">{c["false"]}</td><td class="num muted">{c["open"]}</td>')
        rows.append(f'<tr><td><a href="https://github.com/{_e(repo)}">{_e(repo)}</a></td>'
                    f'<td><a href="https://github.com/{_e(repo)}/tree/{_e(commit)}"><code>{_e(commit[:10])}</code></a></td>{"".join(cells)}</tr>')
    head = ('<tr><th rowspan="2">Repository</th><th rowspan="2">Commit scanned</th><th colspan="3">Skylos</th><th colspan="3">Semgrep</th></tr>'
            '<tr><th>Real</th><th>False</th><th>Open</th><th>Real</th><th>False</th><th>Open</th></tr>')
    return f'<div class="bar-scroll"><table class="data"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


def _tool_security_table(view: RoundView) -> str:
    counts = overview.round_tool_counts(view.bench)
    names = _round_tool_names(view.bench, view.cfg)[1]
    rows = []
    for tool, c in sorted(counts.items(), key=lambda kv: -(kv[1]["real"] / max(1, kv[1]["real"] + kv[1]["false"]))):
        name = names.get(tool, tool)
        em = ' class="em"' if tool == "skylos" else ""
        rows.append(f'<tr{em}><td>{_e(name)}</td><td class="num">{c["real"]}</td><td class="num">{c["false"]}</td>'
                    f'<td class="num muted">{c["open"]}</td><td class="num">{_share(c["real"], c["real"] + c["false"])}</td></tr>')
    return _table(["Tool", "Real", "False alarm", "Open", "Real share"], rows, {1, 2, 3, 4})


def _split_table(view: RoundView) -> str:
    split = overview.round_security_split(view.bench, overview.CODE_SUFFIXES.get(dict(LANGS)[view.lang].split(" / ")[0], ()))
    rows = []
    for tool, name in (("skylos", "Skylos"), ("semgrep", "Semgrep")):
        code, other = split.get((tool, "code"), overview.Counter()), split.get((tool, "other"), overview.Counter())
        if code.total() or other.total():
            rows.append(f"<tr><td>{name}</td><td>{_share(code['real'], code.total())}</td><td>{_share(other['real'], other.total())}</td></tr>")
    if not rows:
        return ""
    return _table(["Tool", f"In {CODE_WORD[view.lang]} code", "In scripts and config"], rows)


def _security_tab(views: list[RoundView], status: dict, latest: str) -> str:
    rows, folds = [], []
    for lang, title in LANGS:
        group = [v for v in views if v.lang == lang and overview.round_tool_counts(v.bench)]
        if not group:
            continue
        rows.append(f'<tr class="group"><th colspan="4" scope="rowgroup">{_e(title)}</th></tr>')
        for v in reversed(group):
            rows.append(f'<tr><th scope="row"><a href="#sec-{_e(v.name)}">Round {v.number}</a> {_round_flags(v)}</th>'
                        f'<td>{_e(_round_skylos_version(v.bench, v.cfg))}</td><td>{_sec_cell(v)}</td>'
                        f'<td class="wrap muted">{_e(_settled(v))}</td></tr>')
            caution = (v.cfg or {}).get("security_caution", "") if _security_under_review(v.cfg) else ""
            folds.append(
                f'<details class="round" id="sec-{_e(v.name)}"><summary><strong>{_e(v.title)}</strong> '
                f'<span class="muted">{_repo_count(v.bench)} repos · Skylos {_e(_round_skylos_version(v.bench, v.cfg))}</span> {_round_flags(v)}</summary>'
                f'<div class="round-body">'
                + (f'<p class="notice">{caution}</p>' if caution else "")
                + f'<p class="muted">{_e(_settled(v))}</p>'
                + "<h3>Every tool</h3>" + _tool_security_table(v) + _unlisted(v.bench, _round_tool_names(v.bench, v.cfg)[1])
                + "<h3>Where the findings are</h3>"
                + '<p class="muted">A repository holds more than its main language. This splits each tool\'s findings into the '
                  "language's own source files and everything else: shell scripts, CI workflows, Dockerfiles, Kubernetes files.</p>"
                + _split_table(v)
                + "<h3>Repositories and commits scanned</h3>" + _repo_security_table(v)
                + f'<p class="muted">The labels and files behind these numbers were hashed and locked before the scores: <a href="#proof-{_e(v.name)}">see the proof</a>.</p>'
                + f'<p class="muted"><a href="#{_e(v.anchor)}">Everything else this round measured</a>.</p></div></details>')
    head = "<tr><th>Round</th><th>Skylos</th><th>Security findings that are real</th><th>How the labels were settled</th></tr>"
    table = (f'<div class="bar-scroll"><table class="rounds"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>')
    intro = ("Only the places a tool flagged are labeled, so each number is the share of that tool's own findings that are real. "
             "What the tools missed is unknown. Open findings, where the two AI labelers disagree, are left out until the maintainer "
             "decides them.")
    return overview.chart("Security, every round", intro, table) + "".join(folds)


def _dead_tab(views: list[RoundView], status: dict) -> str:
    rows = []
    for lang, title in LANGS:
        group = [v for v in views if v.lang == lang and (v.bench / "results" / "deadcode-score.json").exists()]
        if not group:
            continue
        rows.append(f'<tr class="group"><th colspan="5" scope="rowgroup">{_e(title)}</th></tr>')
        for v in reversed(group):
            dead = overview.dead_counts(_maybe(v.bench / "results" / "deadcode-score.json"))
            cells = []
            for tool in ("skylos", DEAD_RIVAL[v.lang]):
                c = dead.get((tool, "definition")) if tool else None
                cells.append(f'<td class="num">{c["right"]} / {c["wrong"]} / {c["missed"]}</td>' if c is not None else '<td class="muted">–</td>')
            rival = _round_tool_names(v.bench, v.cfg)[0].get(DEAD_RIVAL[v.lang] or "", "–") if DEAD_RIVAL[v.lang] else "–"
            rows.append(f'<tr><th scope="row"><a href="#{_e(v.anchor)}">Round {v.number}</a></th>'
                        f'<td>{_e(_round_skylos_version(v.bench, v.cfg))}</td>{cells[0]}<td>{_e(rival)}</td>{cells[1]}</tr>')
    head = "<tr><th>Round</th><th>Skylos</th><th>Right / false alarm / missed</th><th>Usual tool</th><th>Right / false alarm / missed</th></tr>"
    intro = ("Every function, method and class in the drawn repositories was labeled before any tool ran, so here misses count too. "
             "Click a round for every tool and the imports.")
    return overview.chart("Dead code, every round", intro,
                          f'<div class="bar-scroll"><table class="rounds"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>')


def _deviations(view: RoundView) -> list[str]:
    path = view.bench / "DEVIATIONS.md"
    if not path.exists():
        return []
    return [line[3:].strip() for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]


def _deviation_list(view: RoundView) -> str:
    items = _deviations(view)
    if not items:
        return '<p class="muted">This round has no <code>DEVIATIONS.md</code>.</p>'
    link = f"https://github.com/{REPO}/blob/main/groundtruth/{view.name}/DEVIATIONS.md"
    lis = "".join(f"<li>{_e(re.sub(r'^[0-9]+[.] ', '', item)).replace('`', '')}</li>" for item in items)
    return (f'<p class="muted">Each is written up, with its date, in <a href="{link}"><code>DEVIATIONS.md</code></a>. '
            "Dates say whether the change came before or after the labels or scores were seen.</p>"
            f'<ol class="notes">{lis}</ol>')


def _proof_tab(views: list[RoundView]) -> str:
    intro = (
        "<p>Each step of a round is a GitHub release. The repository has immutable releases switched on: once published, a "
        "release's files and tag cannot be changed, and GitHub signs it. A release could still be deleted, but its tag can never be used again. The plan fixes the claims and seeds the "
        "random draw; the labels, or their hashes, are meant to be locked before any score. Where a round did not keep to that, "
        "its list of departures from the plan below says so.</p>"
        f"<p>Since {LABELS_PRIVATE_SINCE} the labels are private. The releases made before then are in a private repository now; "
        "their tags, dates and file hashes stay listed below. Newer releases carry only the labels' hashes. The maintainer shares "
        "the labels on request, and any copy can be checked against these hashes.</p>"
        f"<pre><code>gh release verify &lt;tag&gt; --repo {REPO}\ngh release download &lt;tag&gt; --repo {REPO} --dir out\n"
        "cd out &amp;&amp; shasum -a 256 *     # compare with the hashes below and in the release</code></pre>")
    blocks = []
    for lang, title in LANGS:
        for v in reversed([v for v in views if v.lang == lang]):
            rel = _round_releases(v)
            if not rel:
                continue
            rows = [f'<tr><td>{_e(r["step"])}</td><td>{_release_link(r["tag"])}</td><td>{_e(_time(r["published"]))}</td>'
                    f'<td>{"✓ locked" if r["immutable"] else "not locked"}</td><td class="wrap">{_e(STEP_MEANING[r["step"]])}</td></tr>'
                    for r in rel]
            blocks.append(f'<details class="round" id="proof-{_e(v.name)}"><summary><strong>{_e(v.title)}</strong> '
                          f'<span class="muted">{len(rel)} releases, {sum(r["immutable"] for r in rel)} locked · '
                          f'{len(_deviations(v))} departures from the plan</span></summary>'
                          f'<div class="round-body"><h3>Releases, in the order they were published</h3>'
                          f'{_table(["Step", "Release", "Published", "State", "What it fixed"], rows)}'
                          f'<h3>Files and the hashes published for them</h3>{_hash_list(v)}'
                          f'<h3>Departures from the plan</h3>{_deviation_list(v)}</div></details>')
    taken = {r["tag"] for v in views for r in _round_releases(v)}
    other = [r for r in _releases() if r["tag"] not in taken]
    extra = "".join(f'<p class="muted">Also: {_release_link(r["tag"])}, published {_e(_time(r["published"]))}'
                    f'{", locked" if r["immutable"] else ""}.</p>' for r in other)
    return overview.chart("Proof that nothing changed after the fact", "", intro) + "".join(blocks) + extra


def _all_rounds(views: list[RoundView]) -> str:
    """Every round of every language added up, whatever Skylos version it ran."""
    scored = [v for v in views if overview.round_tool_counts(v.bench)]
    label = lambda v: dict(LANGS)[v.lang].split(" / ")[0]
    rounds = [(label(v), _round_skylos_version(v.bench, v.cfg), v.bench) for v in scored]
    review = {v.bench for v in scored if _security_under_review(v.cfg)}
    dead = []
    for lang, _ in LANGS:
        group = [v for v in views if v.lang == lang and (v.bench / "results" / "deadcode-score.json").exists()]
        if group:
            dead.append(overview.Language(label(group[0]), lang, DEAD_RIVAL[lang], [v.bench for v in group], {}))
    versions = sorted({version for _, version, _ in rounds}, key=lambda text: [int(n) for n in text.split(".")])
    return (f'<h2 class="part" id="all-rounds">All {len(scored)} rounds together <span class="muted">Skylos {_e(versions[0])} to {_e(versions[-1])} on '
            f'{sum(_repo_count(v.bench) for v in scored)} repositories · <a href="#rounds">each round</a></span></h2>'
            + newest_round.all_rounds_security(rounds, {v.bench: _repo_count(v.bench) for v in scored}, review)
            + newest_round.dead_rates(dead, title="Dead code, all rounds"))


def _combined(claim: str) -> str:
    """The result of a claim over several rounds; `claim` is the published text, its result lies next to it."""
    path = ROOT / "groundtruth" / f"{claim}-result.json"
    if not path.exists():
        return ""
    result = _load(path)
    labels = dict(LANGS)
    code = {"py": "python", "ts": "typescript", "go": "go", "rs": "rust"}
    names = {part["round"]: labels[code[part["round"][:2]]].split(" / ")[0] for part in result["rounds"]}
    return newest_round.combined_claim(ROOT, result, names, f"https://github.com/{REPO}/blob/main/groundtruth/{claim}.md")


def _part(title: str, version: str, repos: int, tab: str) -> str:
    return (f'<h2 class="part">{title} <span class="muted">Skylos {_e(version)} on {repos} repositories · '
            f'<a href="#{tab}">more graphs</a></span></h2>')


def render() -> str:
    status = _load(ROOT / "site" / "status.json")
    version, languages = _languages(status)
    sec_version, secured = _languages(status, security=True)
    shown = {bench.resolve() for lang in secured for bench in lang.benches}
    caution = "".join(f'<p class="notice">{rnd["security_caution"]}</p>' for rnd in _planned_rounds(status)
                      if _security_under_review(rnd) and (ROOT / "groundtruth" / rnd["name"]).resolve() in shown)
    verify = (
        f"gh release verify <tag> --repo {REPO}\n"
        f"gh release download <tag> --repo {REPO} --dir out\n"
        "cd out && shasum -a 256 -c SHA256SUMS.txt"
    )
    proven = (
        "<h2>Every planned claim, every round</h2>"
        '<p class="muted">A gap counts as proven only if a claim fixed in advance wins finding by finding and repository by '
        'repository, after correcting for testing several claims at once. <a href="#grading-stats">How the tests work</a>.</p>'
        + _luck(status)
        + "<p class=\"muted small\">Round 4's security tests also count the GitHub Action tag findings that its headline leaves out, so their counts are "
          "higher than in the graphs.</p>"
        + _standing(status)
    )
    views = _round_views(status)
    note = status.get("totals_note") or ""
    takeaways = status.get("takeaways") or []
    points = f'<ul class="takeaways">{"".join(f"<li>{point}</li>" for point in takeaways)}</ul>' if takeaways else ""
    latest = f"Skylos {version}, the latest round of each language"
    sec_latest = f"Skylos {sec_version}, the latest round of each language"
    count = lambda group: sum(lang.repos for lang in group)
    combined = "".join(_combined(path) for path in status.get("combined_claims") or [])
    split = version != sec_version
    newest = (f"Latest: dead code with Skylos {_e(version)} on {count(languages)} random GitHub repositories, security with Skylos {_e(sec_version)} on "
              f"{count(secured)} others. " if split else f"Latest: Skylos {_e(version)} on {count(languages)} random GitHub repositories, ")
    tabs = [
        ("overview", "Overview", _in_progress(status)
         + f'<p class="latest">{newest}{"T" if split else "t"}he newest round of each language. <a href="#rounds">Every round</a>.</p>'
         + overview.headline(languages, secured, *((f" · Skylos {_e(version)}", f" · Skylos {_e(sec_version)}") if split else ()))
         + points
         + _part("Security", sec_version, count(secured), "security")
         + newest_round.security_by_tool(secured) + newest_round.security_by_language(secured, ("skylos", "semgrep"))
         + newest_round.security_counts(secured) + newest_round.proof_graph(secured, "security")
         + _part("Dead code", version, count(languages), "dead-code")
         + newest_round.dead_rates(languages) + overview.dead_totals(languages, note) + newest_round.proof_graph(languages, "dead_code") + combined
         + _all_rounds(views)),
        ("security", "Security", f'<p class="latest">{_e(sec_latest)}. <a href="#sec-rounds">Older rounds are below</a>.</p>'
         + newest_round.security_by_language(secured) + newest_round.security_by_place(secured)
         + overview.security(secured, caution, note) + overview.security_scorecard(secured, f" · Skylos {sec_version}")
         + f'<div id="sec-rounds">{_security_tab(views, status, sec_version)}</div>'),
        ("dead-code", "Dead code", f'<p class="latest">{_e(latest)}. <a href="#dead-rounds">Older rounds are below</a>.</p>'
         + newest_round.dead_rates(languages) + overview.dead_code(languages, note) + f'<div id="dead-rounds">{_dead_tab(views, status)}</div>'),
        ("statistics", "Statistics", '<p class="latest">Is a tool really better, or was it luck with these repositories?</p>'
         + newest_round.proof_graph(secured, "security") + newest_round.proof_graph(languages, "dead_code") + combined
         + newest_round.other_tests(secured, "security") + newest_round.other_tests(languages, "dead_code")
         + f'<div id="proven">{proven}</div>'),
        ("rounds", "Every round", _rounds_table(views, status) + _round_sections(views, status)),
        ("proof", "Proof", _proof_tab(views)),
        ("method", "How it works", METHOD + _more("The full rules and the statistics", GRADING, "grading")
         + _more("Check it yourself", VERIFY.format(verify=_e(verify), repo=REPO), "verify")),
    ]
    rounds_repos = sum(_repo_count(v.bench) for v in views)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Skylos ground-truth benchmark</title>
<meta name="description" content="Every definition in randomly drawn GitHub repositories labeled before any tool runs, then Skylos and other tools scored against the labels, with exact significance tests.">
<script>document.documentElement.classList.add("js")</script>
<style>{CSS}</style>
</head>
<body>
<main>
<h1>Skylos vs other static analysis tools</h1>
<p class="lede">How often is each tool right? {len(views)} rounds on {rounds_repos} random GitHub repositories in Python,
TypeScript, Go and Rust. Every step of every round is a locked GitHub release; <a href="#proof">Proof</a> lists them,
the hashes of their files and every departure from the plan. The labels are private; their hashes are public.
<a href="#method">How it works</a>.</p>
{_tabs("Results", tabs, "main")}
<footer>Maintained by the Skylos author. Last updated {_e(_time(status.get("updated_utc", "")))}.
<a href="https://github.com/{REPO}">Data and code</a>.</footer>
</main>
{PAGE_SCRIPT}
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
