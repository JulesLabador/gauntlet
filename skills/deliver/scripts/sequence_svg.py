#!/usr/bin/env python3
"""Draw one panel of a briefing data-flow diagram: services as lanes, numbered arrows for what moves between them.

  echo '{"lanes": [...], "steps": [...], "rows": 13}' | python3 sequence_svg.py   -> one <svg> string on stdout

lanes: service names, left to right; "|" breaks a name over two lines ("Express|API").
steps: [{"from", "to", "label", "tone"}] in order. tone is "ok" (new or improved), "bad" (wrong or removed)
       or absent (unchanged). A step whose "from" equals "to" is a note on that lane ("not used").
rows:  optional; give both panels of one diagram the larger step count so their viewBoxes match.
"""
import json
import sys
from html import escape

WIDTH, TOP, ROW = 760, 92, 46
TONES = {"ok": "var(--ok)", "bad": "var(--mark)"}


def sequence_svg(lanes: list[str], steps: list[dict], rows: int | None = None) -> str:
    height = TOP + max(rows or 0, len(steps)) * ROW
    gap = WIDTH / len(lanes)
    x = {name: gap * (i + 0.5) for i, name in enumerate(lanes)}
    out = [f'<svg viewBox="0 0 {WIDTH} {height}" xmlns="http://www.w3.org/2000/svg" font-family="sans-serif">']
    for name in lanes:
        out.append(f'<rect x="{x[name] - gap / 2 + 5}" y="6" width="{gap - 10}" height="44" rx="8" fill="var(--card)" stroke="var(--line)" stroke-width="2"/>')
        parts = name.split("|")
        for i, part in enumerate(parts):
            y = 33 + (i - (len(parts) - 1) / 2) * 16
            out.append(f'<text x="{x[name]}" y="{y}" text-anchor="middle" font-size="14" font-weight="600" fill="currentColor">{escape(part)}</text>')
        out.append(f'<line x1="{x[name]}" y1="50" x2="{x[name]}" y2="{height - 6}" stroke="var(--line)" stroke-width="1.5" stroke-dasharray="4 5"/>')
    for i, step in enumerate(steps):
        y, a, b = TOP + i * ROW, x[step["from"]], x[step["to"]]
        color = TONES.get(step.get("tone"), "var(--line)")
        label = f'{i + 1}. {escape(step["label"])}'
        if a == b:
            anchor, tx = ("start", a + 12) if a < WIDTH / 2 else ("end", a - 12)
            out.append(f'<circle cx="{a}" cy="{y}" r="5" fill="{color}"/>')
            out.append(f'<text x="{tx}" y="{y + 5}" text-anchor="{anchor}" font-size="14" fill="currentColor">{label}</text>')
            continue
        tip = b - 9 if b > a else b + 9
        left, right = min(a, b), max(a, b)
        if right - left >= gap * 1.5:
            anchor, tx = "middle", (left + right) / 2
        else:
            anchor, tx = ("start", left + 4) if left < WIDTH / 2 else ("end", right - 4)
        out.append(f'<line x1="{a}" y1="{y}" x2="{tip}" y2="{y}" stroke="{color}" stroke-width="2.5"/>')
        out.append(f'<path d="M{tip} {y - 6} L{b} {y} L{tip} {y + 6} Z" fill="{color}"/>')
        out.append(f'<text x="{tx}" y="{y - 9}" text-anchor="{anchor}" font-size="14" fill="currentColor" paint-order="stroke" stroke="var(--card)" stroke-width="5">{label}</text>')
    out.append("</svg>")
    return "".join(out)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        svg = sequence_svg(["Browser", "S3"], [{"from": "Browser", "to": "S3", "label": "PUT <bytes>", "tone": "ok"}, {"from": "S3", "to": "S3", "label": "kept"}], rows=3)
        assert svg.startswith("<svg viewBox=\"0 0 760 230\"") and "1. PUT &lt;bytes&gt;" in svg and "var(--ok)" in svg and "<circle" in svg
        print("ok")
    else:
        spec = json.load(sys.stdin)
        print(sequence_svg(spec["lanes"], spec["steps"], spec.get("rows")))
