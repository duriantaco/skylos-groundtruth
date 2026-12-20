"""Small HTML pieces shared by the page: escaping, tables, tooltips and bar charts."""
from __future__ import annotations

import html
import json
from pathlib import Path


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def maybe(path: Path):
    return load(path) if path.exists() else None


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def pct(value: float) -> str:
    return f"{value:.0%}"


def share(part: int, whole: int) -> str:
    return pct(part / whole) if whole else "–"


def table(head: list[str], rows: list[str], numeric: set[int] = frozenset()) -> str:
    cells = "".join(f"<th{' class=num' if i in numeric else ''}>{h}</th>" for i, h in enumerate(head))
    return f'<div class="scroll"><table><thead><tr>{cells}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def tip(lines: list[str], *, focus: bool = True) -> str:
    stop = 'tabindex="0" ' if focus else ""
    return f'{stop}data-tip="{esc(chr(10).join(lines))}" aria-label="{esc(". ".join(lines))}"'


def figure(caption: str, body: str, legend: str = "") -> str:
    return f'<figure class="viz"><figcaption>{caption}</figcaption>{legend}{body}</figure>'


def chart(title: str, subtitle: str, body: str) -> str:
    return figure(f'<span class="cap-title">{esc(title)}</span><span class="cap-sub">{subtitle}</span>', body)


def tiles(items: list[tuple[str, str, str]]) -> str:
    """Headline numbers: (label, value, detail). The detail may hold markup."""
    return '<div class="tiles">' + "".join(
        f'<div class="tile"><div class="tile-label">{esc(label)}</div><div class="tile-value">{esc(value)}</div>'
        f'<div class="tile-detail">{detail}</div></div>' for label, value, detail in items) + "</div>"


def more(summary: str, body: str, anchor: str = "") -> str:
    ident = f' id="{esc(anchor)}"' if anchor else ""
    return f'<details class="more"{ident}><summary>{summary}</summary><div class="more-body">{body}</div></details>' if body else ""


Row = tuple[str, dict[str, int], bool]


def stacked_bars(
    segments: list[tuple[str, str, str]],
    groups: list[tuple[str, list[Row]]],
    *,
    first: str,
    percent_of: str | None = None,
    each_row_full: bool = False,
) -> str:
    """Horizontal stacked bars with every count printed beside its bar.

    segments: (key, label, css class). groups: (heading, rows), a row being (name, counts, emphasised).
    percent_of adds a column with that segment's share of the first two segments' sum.
    """
    def total(row: Row) -> int:
        return sum(row[1].get(key, 0) for key, _, _ in segments)

    scale = max([1, *(total(row) for _, rows in groups for row in rows)])
    head = "".join(f'<th class="num"><span class="sw {css}"></span>{esc(label)}</th>' for _, label, css in segments)
    percent_head = f'<th class="num">{esc(percent_of)}</th>' if percent_of else ""
    body = []
    for heading, rows in groups:
        if heading:
            span = 2 + len(segments) + bool(percent_of)
            body.append(f'<tr class="bar-group"><th colspan="{span}" scope="rowgroup">{esc(heading)}</th></tr>')
        for row in rows:
            name, counts, emphasis = row
            whole = total(row)
            width = 100.0 if each_row_full and whole else 100.0 * whole / scale
            fills = "".join(
                f'<span class="seg {css}" style="flex:{counts[key]}" '
                f'{tip([f"{counts[key]} {label.lower()}", name, f"{share(counts[key], whole)} of {whole}"], focus=False)}></span>'
                for key, label, css in segments if counts.get(key))
            numbers = "".join(f'<td class="num">{counts.get(key, 0)}</td>' for key, _, _ in segments)
            rate = ""
            if percent_of:
                reported = sum(counts.get(key, 0) for key, _, _ in segments[:2])
                rate = f'<td class="num strong">{share(counts.get(segments[0][0], 0), reported)}</td>'
            body.append(
                f'<tr{" class=em" if emphasis else ""}><th scope="row">{esc(name)}</th>'
                f'<td class="bar-cell"><span class="stack" style="width:{width:.2f}%">{fills}</span></td>{numbers}{rate}</tr>')
    numbers = len(segments) + bool(percent_of)
    return (f'<div class="bar-scroll"><table class="bars" style="--numbers:{numbers}"><thead><tr><th>{esc(first)}</th><th class="bar-cell"></th>{head}{percent_head}'
            f'</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


Rate = tuple[str, int, int, int, bool]


def rate_bars(groups: list[tuple[str, list[Rate]]], interval, *, what: str, nothing: str = "nothing settled") -> str:
    """Horizontal bars of a share, each with its 95% interval drawn on top and its counts beside it.

    groups: (heading, rows), a row being (name, part, whole, open, emphasised). interval(part, whole) gives (low, high).
    Every row of one chart shares one axis, which ends at the first tenth above the longest interval.
    """
    tops = [interval(part, whole)[1] for _, rows in groups for _, part, whole, _, _ in rows if whole]
    top = min(1.0, next(step for step in (0.2, 0.4, 0.6, 0.8, 1.0) if step >= max(tops, default=1.0) - 1e-9))
    at = lambda value: 100 * value / top
    out = []
    for heading, rows in groups:
        if heading:
            out.append(f'<div class="rb-group">{esc(heading)}</div>')
        for name, part, whole, opened, emphasis in rows:
            extra = f' <span class="rb-open">+{opened} open</span>' if opened else ""
            cls = "rb-row em" if emphasis else "rb-row"
            if not whole:
                out.append(f'<div class="{cls}"><span class="rb-name">{esc(name)}</span><span class="rb-plot"></span>'
                           f'<span class="rb-value"><span class="rb-n">{esc(nothing)}</span>{extra}</span></div>')
                continue
            low, high = interval(part, whole)
            rate = "under 1%" if 0 < part / whole < 0.005 else pct(part / whole)
            note = tip([f"{rate} {what}", name, f"{part} of {whole}" + (f", {opened} more not settled" if opened else ""),
                        f"95% interval: {pct(low)} to {pct(high)}"])
            out.append(
                f'<div class="{cls}" {note}><span class="rb-name">{esc(name)}</span><span class="rb-plot">'
                f'<span class="rb-bar" style="width:{at(part / whole):.2f}%"></span>'
                f'<span class="rb-ci" style="left:{at(low):.2f}%;width:{at(high - low):.2f}%"></span></span>'
                f'<span class="rb-value"><span class="rb-pct">{rate}</span> <span class="rb-n">{part} of {whole}</span>{extra}</span></div>')
    ticks = "".join(f'<span style="left:{100 * i / 4:.0f}%">{pct(top * i / 4)}</span>' for i in range(5))
    out.append(f'<div class="rb-row rb-axis" aria-hidden="true"><span></span><span class="rb-ticks">{ticks}</span><span></span></div>')
    return f'<div class="rate-bars">{"".join(out)}</div>'


def versus(pairs: list[tuple[str, int, int, bool]]) -> str:
    """Skylos against one other tool in a single cell: (name, part, whole, is Skylos)."""
    out = []
    for name, part, whole, emphasis in pairs:
        rate = part / whole if whole else 0.0
        value = f'{pct(rate)} <span class="vs-n">{part}/{whole}</span>' if whole else '<span class="vs-n">no reports</span>'
        out.append(f'<div class="vs{" em" if emphasis else ""}"><span class="vs-name">{esc(name)}</span>'
                   f'<span class="vs-track"><span class="vs-fill" style="width:{rate * 100:.1f}%"></span></span>'
                   f'<span class="vs-value">{value}</span></div>')
    return "".join(out)


def tabs(label: str, items: list[tuple[str, str, str]], css: str) -> str:
    """A tab bar and its panels: (id, title, body). Without JavaScript every panel is shown."""
    bar = "".join(f'<a role="tab" id="tab-{esc(i)}" aria-controls="{esc(i)}" href="#{esc(i)}">{title}</a>' for i, title, _ in items)
    panels = "".join(f'<section role="tabpanel" class="tabpanel" id="{esc(i)}" aria-labelledby="tab-{esc(i)}">{body}</section>'
                     for i, _, body in items)
    return f'<nav class="tabs {css}"><div role="tablist" aria-label="{esc(label)}">{bar}</div></nav><div class="tabpanels">{panels}</div>'
