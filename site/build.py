#!/usr/bin/env python3
"""Render docs/index.html from site/status.json and the frozen benchmark files."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from groundtruth.score import TOOL_GROUPS
BENCH = ROOT / "groundtruth" / "py-2026-12"
REPO = "duriantaco/skylos-groundtruth"
STATE_TEXT = {"done": "Done", "in_progress": "In progress", "pending": "Not started"}


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def _time(value: str) -> str:
    return f"{value[:10]} {value[11:16]} UTC" if value else ""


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


def _next_round(status: dict) -> str:
    nxt = status.get("next_round")
    if not nxt:
        return ""
    return (
        f'<h2>Round 2: <code>{_e(nxt["name"])}</code></h2>'
        f'<p class="muted">{_e(nxt["summary"])} '
        f'<a href="https://github.com/{REPO}/blob/main/groundtruth/{_e(nxt["name"])}/PLAN.md">The plan</a>.</p>'
        + _steps(nxt["steps"])
    )


def _repos(manifest: dict, commitment: dict) -> str:
    kinds = {r["repo"]: r["by_kind"] for r in commitment["repos"]}
    rows = []
    for case in manifest["cases"]:
        by_kind = kinds[case["repo"]]
        total = sum(by_kind.values())
        commit = case["commit_sha"]
        rows.append(
            "<tr>"
            f'<td><a href="https://github.com/{_e(case["repo"])}">{_e(case["repo"])}</a></td>'
            f'<td><a href="https://github.com/{_e(case["repo"])}/tree/{_e(commit)}"><code>{_e(commit[:10])}</code></a></td>'
            f'<td class="num">{case["stars"]:,}</td>'
            + "".join(f'<td class="num">{by_kind.get(k, 0)}</td>' for k in ("function", "method", "class", "import"))
            + f'<td class="num strong">{total}</td></tr>'
        )
    head = (
        "<tr><th>Repository</th><th>Pinned commit</th><th class=num>Stars at draw</th><th class=num>Functions</th>"
        "<th class=num>Methods</th><th class=num>Classes</th><th class=num>Imports</th><th class=num>Total</th></tr>"
    )
    return f'<div class="scroll"><table><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


def _tools(frozen: dict) -> str:
    sky = frozen["skylos"]
    rows = [
        f'<tr><td>Skylos</td><td>{_e(sky["version"])}</td><td>wheel <code title="{_e(sky["scanned_wheel_sha256"])}">'
        f'sha256 {_e(sky["scanned_wheel_sha256"][:16])}…</code>, tag <code>{_e(sky["tag_commit"][:10])}</code></td></tr>'
    ]
    addendum_path = BENCH / "TOOLS-ADDENDUM.json"
    other = dict(frozen["other_tools"])
    if addendum_path.exists():
        other["codeql"] = _load(addendum_path)["codeql"]["version"] + " (fixed in py-2026-12-labels)"
    for name, version in other.items():
        rows.append(f"<tr><td>{_e(name.capitalize() if name != 'codeql' else 'CodeQL')}</td><td>{_e(version)}</td><td></td></tr>")
    return (
        '<div class="scroll"><table><thead><tr><th>Tool</th><th>Version</th><th>Pin</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>'
    )


TOOL_NAMES = {"skylos": "Skylos 5.11.0", "vulture": "Vulture 2.16", "ruff_dead": "Ruff 0.17.6 (F401)"}
GROUP_TITLES = {"definition": "Functions, methods and classes", "import": "Imports"}


def _rate_cell(rate: dict) -> str:
    if not rate["total"]:
        return '<td class="num muted">–</td>'
    low, high = rate["ci95"]
    return (
        f'<td class="num"><span class="strong">{rate["rate"]:.0%}</span> '
        f'<span class="muted">{rate["successes"]}/{rate["total"]} · {low:.0%}–{high:.0%}</span></td>'
    )


def _deadcode_table(scored: dict, group: str) -> str:
    rows = []
    for tool in scored["tools"]:
        cell = scored["results"].get(tool, {}).get(group, {}).get("all")
        if not cell or group not in TOOL_GROUPS.get(tool, ()):
            continue
        rows.append(
            f"<tr><td>{_e(TOOL_NAMES.get(tool, tool))}</td>{_rate_cell(cell['precision'])}{_rate_cell(cell['recall'])}</tr>"
        )
    head = "<tr><th>Tool</th><th class=num>Precision</th><th class=num>Recall</th></tr>"
    return (
        f"<h3>{_e(GROUP_TITLES[group])}</h3>"
        f'<div class="scroll"><table><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def _results(status: dict) -> str:
    score_path = BENCH / "results" / "deadcode-score.json"
    if not score_path.exists():
        return (
            '<p class="muted">No tool has run on these repositories yet. The labels are published first, so the '
            "results cannot shape them.</p>"
        )
    scored = _load(score_path)
    notes = "".join(f"<li>{note}</li>" for note in status.get("result_notes", []))
    return (
        '<p class="muted">Dead code. Precision: of the definitions a tool reports, the share labeled dead. Recall: '
        "of the definitions labeled dead, the share a tool reports. Each cell shows the count and a 95% interval; "
        "with counts this small the intervals are wide.</p>"
        + _deadcode_table(scored, "definition")
        + _deadcode_table(scored, "import")
        + (f'<ul class="notes">{notes}</ul>' if notes else "")
        + _security(status)
        + _significance()
    )


def _significance() -> str:
    path = BENCH / "significance.json"
    if not path.exists():
        return ""
    names = {**SECURITY_NAMES, **TOOL_NAMES}
    rows = []
    for row in _load(path)["comparisons"]:
        tool = _e(names.get(row["tool"], row["tool"]))
        if row["category"] == "dead_code":
            what = f"Dead {GROUP_TITLES[row['group']].lower()}: Skylos vs {tool}"
            counts = f"Skylos right, other wrong: {row['only_skylos_right']} · other right, Skylos wrong: {row['only_other_right']}"
        else:
            what = f"Security precision: Skylos vs {tool}"
            counts = f"{row['skylos'][0]}/{row['skylos'][1]} vs {row['other'][0]}/{row['other'][1]}"
        verdict = '<span class="strong">yes</span>' if row["significant"] else '<span class="muted">no</span>'
        across = '<span class="strong">yes</span>' if row.get("holds_across_repos") else '<span class="muted">no</span>'
        repo_p = row.get("p_repo_holm")
        rows.append(
            f"<tr><td>{what}</td><td>{_e(counts)}</td><td class=num>{row['p']:.4f}</td>"
            f"<td class=num>{row['p_holm']:.4f}</td><td>{verdict}</td>"
            f"<td class=num>{'–' if repo_p is None else f'{repo_p:.2f}'}</td><td>{across}</td></tr>"
        )
    head = ("<tr><th>Comparison</th><th>Counts</th><th class=num>p</th><th class=num>p, corrected</th>"
            "<th>Beyond chance</th><th class=num>Repo-level p</th><th>Across repos</th></tr>")
    return (
        "<h3>Is the difference more than chance?</h3>"
        '<p class="muted">Exploratory: these tests were chosen after the results were seen, so treat them as a guide, '
        "not proof. Dead code uses an exact McNemar test on the definitions where exactly one of the two tools is "
        "right; security uses Fisher's exact test, approximate because several tools can flag the same location. "
        "p-values are two-sided and Holm-corrected over all eight comparisons. The repo-level check asks whether "
        "Skylos wins repository by repository, not just in one: an exact sign-flip test on the per-repository "
        "differences, also Holm-corrected.</p>"
        f'<div class="scroll"><table><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'
        '<ul class="notes"><li>Only one difference holds after correction: Skylos is silent on 13 imports Ruff F401 '
        "wrongly reports, and Ruff is never right where Skylos is wrong. 9 of those 13 are in one repository "
        "(speridlabs/idol-sdk), and 11 are package <code>__init__.py</code> re-exports, so it is mostly one pattern.</li>"
        "<li>No difference holds across repositories, and none can: with three repositories the smallest possible "
        "repo-level p is 0.25. Every other gap, including dead functions against Vulture and security precision "
        "against Semgrep and CodeQL, could be chance.</li>"
        "<li>Ruff runs with its defaults (<code>--isolated</code>). Many projects turn F401 off for "
        "<code>__init__.py</code>; with that setting this difference would mostly disappear.</li>"
        "<li>The next rounds fix their claims, tests and sample size before the draw, so they can confirm or "
        "overturn these results.</li></ul>"
    )


SECURITY_NAMES = {
    "skylos": "Skylos 5.11.0",
    "codeql": "CodeQL 2.27.6",
    "semgrep": "Semgrep 1.188.0 (p/default)",
    "semgrep_audit": "Semgrep 1.188.0 (p/security-audit)",
    "bandit": "Bandit 1.9.4",
    "ruff": "Ruff 0.17.6 (S rules)",
}


def _security(status: dict) -> str:
    path = BENCH / "security" / "precision.json"
    if not path.exists():
        return f'<h3>Security</h3><p class="muted">{_e(status.get("security_status", ""))}</p>'
    strata = [s for s in _load(path)["strata"] if s["category"] == "security"]
    strata.sort(key=lambda s: -(s["views"]["with_adjudication"]["precision"] or 0))
    rows = []
    for stratum in strata:
        view = stratum["views"]["with_adjudication"]
        total = view["tp"] + view["fp"]
        excluded = sum(view["excluded"].values())
        rate = {"successes": view["tp"], "total": total, "rate": view["precision"],
                "ci95": [view["ci95_low"], view["ci95_high"]]}
        rows.append(
            f"<tr><td>{_e(SECURITY_NAMES.get(stratum['scanner'], stratum['scanner']))}</td>"
            f'<td class="num">{stratum["distinct_claims"]}</td>{_rate_cell(rate)}'
            f'<td class="num">{excluded}</td></tr>'
        )
    head = ("<tr><th>Tool</th><th class=num>Locations flagged</th><th class=num>Precision</th>"
            "<th class=num>Unsure, not counted</th></tr>")
    notes = "".join(f"<li>{note}</li>" for note in status.get("security_notes", []))
    return (
        "<h3>Security</h3>"
        '<p class="muted">Every location any tool flagged, labeled blind. Precision: the share labeled a real '
        "weakness. Recall cannot be measured: nobody labeled every line for vulnerabilities.</p>"
        f'<div class="scroll"><table><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'
        + (f'<ul class="notes">{notes}</ul>' if notes else "")
    )


CSS = """
:root{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6a66;--line:#e4e2dd;--card:#ffffff;--accent:#2f5d8a;--done:#2f7a4f;--prog:#a46a1f}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--fg:#ecebe7;--muted:#a3a19b;--line:#33322f;--card:#1e1e1c;--accent:#8db6e0;--done:#6fbf8d;--prog:#e0a85a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:880px;margin:0 auto;padding:48px 20px 80px}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}
h2{font-size:19px;margin:44px 0 12px}
h3{font-size:15px;margin:22px 0 8px}
.notes{padding-left:20px;font-size:15px;color:var(--muted)}
.notes li{margin:6px 0}
p{margin:8px 0}
a{color:var(--accent)}
code{font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace}
.lede{color:var(--muted);max-width:680px}
.muted{color:var(--muted)}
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
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:9px 12px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
th{font-weight:600;color:var(--muted);font-size:13px}
tbody tr:last-child td{border-bottom:none}
.num{text-align:right;font-variant-numeric:tabular-nums}
.strong{font-weight:600}
pre{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;overflow-x:auto;margin:8px 0}
footer{margin-top:56px;font-size:14px;color:var(--muted)}
"""


def render() -> str:
    status = _load(ROOT / "site" / "status.json")
    manifest = _load(BENCH / "manifest.json")
    commitment = _load(BENCH / "labeling" / "commitment.json")
    frozen = _load(BENCH / "FROZEN.json")
    verify = (
        f"gh release verify py-2026-12-committed --repo {REPO}\n"
        f"gh release download py-2026-12-committed --repo {REPO} --dir committed\n"
        "cd committed && shasum -a 256 -c SHA256SUMS.txt"
    )
    updated = _time(status.get("updated_utc", ""))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Skylos ground-truth benchmark · Python · py-2026-12</title>
<meta name="description" content="Every definition in three Python repositories labeled before any tool runs, then Skylos and other tools scored against the labels.">
<style>{CSS}</style>
</head>
<body>
<main>
<h1>Skylos ground-truth benchmark</h1>
<p class="lede">Python · <code>py-2026-12</code>. Every function, method, class and import in three Python
repositories is labeled dead or alive <strong>before any tool runs on them</strong>. Then Skylos 5.11.0, Vulture
and Ruff are scored against those labels, for precision and recall. Each step is an immutable GitHub release, so
nothing can be changed after it is published.</p>

{_next_round(status)}
<h2>Round 1 progress</h2>
{_steps(status["steps"])}

<h2>Results</h2>
{_results(status)}

<h2>Repositories</h2>
<p class="muted">Drawn at random from GitHub's 1,000 most-starred Python repositories created since June 2026,
skipping any used before in Skylos development or named in its source. Definitions per repository:</p>
{_repos(manifest, commitment)}

<h2>Frozen tools</h2>
{_tools(frozen)}

<h2>Check it yourself</h2>
<pre><code>{_e(verify)}</code></pre>
<p class="muted">Rules, data and code: <a href="https://github.com/{REPO}">github.com/{REPO}</a>.
How the draw, labeling and scoring work: <a href="https://github.com/{REPO}/blob/main/groundtruth/README.md">groundtruth/README.md</a>.</p>

<footer>Maintained by the Skylos author. Last updated {_e(updated)}.</footer>
</main>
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
