#!/usr/bin/env python3
"""Build one self-contained HTML page of the final result: every image in the evidence folder's last
round-N folder, each with what to look for and numbered boxes over the parts that matter. Earlier rounds
and bug repros (before/) stay in the folder but off the page.

usage: evidence_page.py <evidence dir>   writes <dir>/index.html and prints its path.

Reads every images.json under the dir: a JSON list of {"path", "look_for", "marks": [{"x", "y", "w", "h", "note"}]},
plus optional "item" (the Acceptance item, used as the heading), "result" (pass|fail|skipped) and "context"
(a few plain sentences under the image: what the item means for the user and any caveat). Cards keep file order.
`path` is relative to that images.json's folder; mark boxes are in the image's own pixels. Images no
images.json describes are still shown, under "Not described"."""
import base64, html, json, struct, sys
from pathlib import Path

IMAGE = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}


def size(data: bytes, mime: str) -> tuple[int, int] | None:
    if mime == "image/png" and data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if mime == "image/jpeg":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                return None
            marker, length = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + length
    return None  # shortcut: webp/gif boxes need a size; describe those without marks, or add a parser


def card(root: Path, entry: dict) -> str:
    path = root / entry["path"]
    mime = IMAGE[path.suffix.lower()]
    data = path.read_bytes()
    wh = size(data, mime)
    marks = entry.get("marks") or []
    svg = ""
    if wh and marks:
        w, h = wh
        r = max(w, h) / 70  # numbered tag sits on the box's top edge, clear of the text inside
        boxes = "".join(
            f'<rect x="{m["x"]}" y="{m["y"]}" width="{m["w"]}" height="{m["h"]}" rx="6"/>'
            f'<circle cx="{m["x"]}" cy="{m["y"] - r}" r="{r:.1f}"/>'
            f'<text x="{m["x"]}" y="{m["y"] - r}" font-size="{r:.1f}">{n}</text>'
            for n, m in enumerate(marks, 1)
        )
        svg = f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none">{boxes}</svg>'
    notes = "".join(f"<li>{html.escape(m['note'])}</li>" for m in marks)
    look = html.escape(entry.get("look_for") or "No description was recorded for this image.")
    result = entry.get("result", "")
    head = html.escape(entry.get("item") or entry["path"]) + (f' <span class="{html.escape(result)}">{html.escape(result)}</span>' if result else "")
    context = f'<p class="ctx">{html.escape(entry["context"])}</p>' if entry.get("context") else ""
    return (
        f'<article><h3>{head}</h3>'
        f'<figure><img src="data:{mime};base64,{base64.b64encode(data).decode()}" alt="{html.escape(entry["path"])}">{svg}</figure>'
        f'<p class="look">{look}</p>'
        + (f"<ol>{notes}</ol>" if notes else "")
        + context
        + f'<p class="file">{html.escape(entry["path"])}</p></article>'
    )


def build(root: Path, manifest: list[dict]) -> str:
    described = {e["path"]: e for e in manifest if (root / e["path"]).is_file()}
    on_disk = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.suffix.lower() in IMAGE)
    rest = [{"path": p} for p in on_disk if p not in described]
    groups: dict[str, list[str]] = {}
    for e in described.values():  # testers' order: the order they appended to images.json
        groups.setdefault(str(Path(e["path"]).parent), []).append(card(root, e))
    body = "".join((f"<h2>{html.escape(g)}</h2>" if g != "." else "") + "".join(cards) for g, cards in groups.items())
    if rest:
        body += "<h2>Not described</h2>" + "".join(card(root, e) for e in rest)
    # title: the feature slug from .context/ship/<slug>/evidence
    return PAGE.replace("{title}", html.escape(next((p.parent.name for p in [root, *root.parents] if p.name == "evidence"), root.parent.name))).replace("{count}", str(len(described) + len(rest))).replace("{body}", body)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Evidence: {title}</title><style>
:root{--bg:#fff;--fg:#1a1a1a;--muted:#5c5c5c;--card:#f4f4f2;--mark:#e5322d;--line:#ddd}
@media (prefers-color-scheme:dark){:root{--bg:#141414;--fg:#eee;--muted:#a8a8a8;--card:#1f1f1f;--mark:#ff5a52;--line:#333}}
body{margin:0;padding:24px 16px 64px;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,system-ui,sans-serif}
main{max-width:1100px;margin:auto}h1{margin:0 0 4px}h2{margin:40px 0 12px;font-size:18px;border-bottom:1px solid var(--line);padding-bottom:6px}
.sub{color:var(--muted);margin:0}article{background:var(--card);border-radius:12px;padding:16px;margin:0 0 20px}
h3{margin:0 0 12px;font-size:17px}h3 span{font-size:12px;text-transform:uppercase;padding:2px 8px;border-radius:6px;margin-left:6px;background:var(--line)}h3 .pass{background:#1f7a3a;color:#fff}h3 .fail{background:var(--mark);color:#fff}\n.look{margin:12px 0 0;font-size:16px;font-weight:600}.ctx{margin:10px 0 0;color:var(--muted)}.file{margin:10px 0 0;font:12px ui-monospace,monospace;color:var(--muted)}
figure{position:relative;margin:0;display:block;width:fit-content;max-width:min(100%,420px)}figure img{display:block;max-width:100%;height:auto;border:1px solid var(--line);border-radius:6px}
svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
rect{fill:none;stroke:var(--mark);stroke-width:4;vector-effect:non-scaling-stroke}circle{fill:var(--mark)}
text{fill:#fff;font-weight:700;text-anchor:middle;dominant-baseline:central;font-family:system-ui,sans-serif}
ol{margin:12px 0 0;padding-left:24px}li{margin:2px 0}li::marker{color:var(--mark);font-weight:700}
</style></head><body><main><h1>Evidence: {title}</h1><p class="sub">Final result, {count} images. Red boxes mark what to check; the text under each image says what it proves. Videos are in the folder.</p>{body}</main></body></html>"""


if __name__ == "__main__":
    out_dir = Path(sys.argv[1]).resolve()
    rounds = sorted((d for d in out_dir.glob("round-*") if d.is_dir() and d.name[6:].isdigit()), key=lambda d: int(d.name[6:]))
    root = rounds[-1] if rounds else out_dir
    manifest = [
        {**e, "path": str((m.parent / e["path"]).relative_to(root))}
        for m in sorted(root.rglob("images.json"))
        for e in json.loads(m.read_text())
    ]
    out = out_dir / "index.html"
    page = build(root, manifest)
    assert not any(k in page for k in ("{title}", "{count}", "{body}")), "page template left unfilled"
    out.write_text(page)
    print(out)
