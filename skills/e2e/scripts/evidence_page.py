#!/usr/bin/env python3
"""Build one self-contained HTML page of the final result: for each surface (round-N/<surface>/), every
image in the newest round that tested it, each with what to look for and numbered boxes over the parts
that matter. A final pass split across rounds (web in one, api in the next) keeps every surface's proof.
Older rounds of a surface and bug repros (before/) stay in the folder but off the page.

usage: evidence_page.py <evidence dir>   writes <dir>/index.html and prints its path.

An optional <dir>/briefing.json puts a briefing above the evidence: the overview a reader needs before
the proof. Keys, each optional except "summary":
  "summary": str, "status": [{"label", "value"}],
  "feedback": [{"date", "asked", "changed", "proof"}]   what the user asked for after the evidence page first existed,
                                           newest first; "proof" is the item headings of the images that show it,
  "pull_requests": [{"title", "url", "base", "code_lines", "test_lines", "acceptance": [str], "ci"}]
                                           a stacked delivery's PRs in merge order, shown under the links,
  "actions": [{"when", "title", "text"}]   steps only the user can take, in order,
  "changes": [{"title", "text"}]           what changed for the user,
  "diagrams": [{"title", "caption", "before", "after"}] inline SVG strings drawn side by side under
                                           "Before" and "After" labels, above how_it_works ("svg" alone: one full-width panel),
  "how_it_works": [str]                    the flow end to end, one plain step per entry,
  "schema_map": {"caption", "areas": [{"name", "tables": [str | {"name", "change"}]}]}
                                           every table in the database grouped by area, drawn above "schema"; a table
                                           with "change" new|changed|dropped is highlighted,
  "schema": [{"table", "change", "purpose", "columns": [{"name", "type", "null", "note", "change"}], "rules": [str]}]
                                           every table the change adds, alters or drops; "change" is new|changed|dropped on
                                           the table and new|changed|dropped on a column of a changed table,
  "for_developers": [{"title", "text", "files", "attention", "diagrams", "code"}]
                                           one card per thing an engineer must know. "text": one or two sentences;
                                           `backticks` color code and file names. "files": [path] shown as chips.
                                           "attention": the one thing to watch out for, shown as an amber strip.
                                           "diagrams": up to three of {"kind": "flow", "title", "nodes": [{"label", "sub",
                                           "mark": new|changed|old}]}, {"kind": "table", "title", "head": [str],
                                           "rows": [[str]], "highlight": [row index]} or {"kind": "svg", "svg"}.
                                           "code": {"lang": sql|ts, "title", "text"}, shown syntax-colored.
  "risks": [{"title", "text"}]             overlapping branches, platform limits, known rough edges,
  "decisions": [{"decision", "why"}],
  "verified": [str]                        what a person can now do or see, in their words, a few lines,
  "verified_how": str                      one sentence under the Verified heading on how those lines were proven,
  "also_checked": [str]                    checks with no screen (tests, logs, analytics, migrations, review), one
                                           short line each, shown small under Verified as "Behind the scenes",
  "not_verified": [str]                    what a person could still run into that nobody saw working,
  "followups": [{"title", "text", "ticket", "url"}]   "ticket" is the tracker id it is filed as; unfiled ones show "No ticket",
  "links": [{"label", "url"}].
Links (with every video from each surface's newest round) sit right under the status pills, and follow-ups right under the actions.

Reads every images.json under the dir: a JSON list of {"path", "look_for", "marks": [{"x", "y", "w", "h", "note"}]},
plus optional "item" (the Acceptance item, used as the heading), "result" (pass|fail|skipped), "context"
(a few plain sentences under the image: what the item means for the user and any caveat) and "feature" (the
user-facing feature or screen it shows, such as "Home Friends card"; name it the same on every surface).
Cards are grouped by feature, matched without case, in the order each feature first appears; inside a group they
keep file order and carry their surface folder (web, ios, ...) as a tag. An image with no feature is grouped under
its folder. An entry may add "before": {"path", "look_for", "marks"}, the same screen before the change (for example a
before/ repro); it is shown in a Before column left of the image, which becomes the After column. The page has two
columns: a sticky contents sidebar (briefing sections, then each feature and each image's item) and the content.
`path` is relative to that images.json's folder; mark boxes are in the image's own pixels. Images no
images.json describes are still shown, under "Not described"."""
import base64, html, json, os, struct, sys
from pathlib import Path

VIDEO = {".mp4", ".mov", ".webm"}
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


def figure(root: Path, rel: str, marks: list[dict]) -> str:
    path = (root / rel).resolve()
    mime = IMAGE[path.suffix.lower()]
    data = path.read_bytes()
    wh = size(data, mime)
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
    return f'<figure><img src="data:{mime};base64,{base64.b64encode(data).decode()}" alt="{html.escape(rel)}">{svg}</figure>'


def notes(marks: list[dict]) -> str:
    items = "".join(f"<li>{html.escape(m['note'])}</li>" for m in marks)
    return f"<ol>{items}</ol>" if marks else ""


def card(root: Path, entry: dict, anchor: str = "", surface: str = "") -> str:
    marks = entry.get("marks") or []
    look = html.escape(entry.get("look_for") or "No description was recorded for this image.")
    result = entry.get("result", "")
    head = html.escape(entry.get("item") or entry["path"]) + (f' <span class="{html.escape(result)}">{html.escape(result)}</span>' if result else "")
    head += f' <span class="surface">{html.escape(surface)}</span>' if surface else ""
    idattr = f' id="{anchor}"' if anchor else ""
    context = f'<p class="ctx">{html.escape(entry["context"])}</p>' if entry.get("context") else ""
    after = figure(root, entry["path"], marks) + f'<p class="look">{look}</p>' + notes(marks)
    before = entry.get("before")
    if before:
        bmarks = before.get("marks") or []
        blook = f'<p class="look">{html.escape(before["look_for"])}</p>' if before.get("look_for") else ""
        shot = (
            f'<div class="pair"><div class="panel"><p class="tag was">Before</p>{figure(root, before["path"], bmarks)}{blook}{notes(bmarks)}</div>'
            f'<div class="panel"><p class="tag now">After</p>{after}</div></div>'
        )
    else:
        shot = after
    return f'<article{idattr}><h3>{head}</h3>{shot}{context}<p class="file">{html.escape(entry["path"])}</p></article>'


def esc(value) -> str:
    return html.escape(str(value))


import re

CODE_WORDS = {
    "sql": "select from join on where order by desc asc limit and or as group having insert update delete null not in is",
    "ts": "const let function return if else export import from type interface async await null true false new throw",
}


def rich(text) -> str:
    def code(m):
        inner = m.group(1)
        cls = "f" if "/" in inner or re.search(r"\.(ts|tsx|md|cjs|json|py|prisma)$", inner) else "c"
        return f'<code class="{cls}">{inner}</code>'
    return re.sub(r"`([^`]+)`", code, esc(text))


def code_block(x: dict) -> str:
    words = set(CODE_WORDS.get(x.get("lang", ""), "").split())
    def paint(m):
        t = m.group(0)
        if t.startswith(("--", "//")):
            return f'<span class="cm">{esc(t)}</span>'
        if t[0] in "'\"":
            return f'<span class="s">{esc(t)}</span>'
        if t[0].isdigit():
            return f'<span class="n">{esc(t)}</span>'
        return f'<span class="k">{esc(t)}</span>' if t.lower() in words else esc(t)
    body = re.sub(r"(--|//)[^\n]*|'[^'\n]*'|\"[^\"\n]*\"|\b\d[\d.]*\b|[A-Za-z_][A-Za-z_0-9]*|[^\w\s]|\s+", paint, x["text"])
    cap = f'<p class="dcap">{rich(x["title"])}</p>' if x.get("title") else ""
    return f'<div class="dd">{cap}<pre class="code">{body}</pre></div>'


def dev_diagram(x: dict) -> str:
    cap = f'<p class="dcap">{rich(x["title"])}</p>' if x.get("title") else ""
    kind = x.get("kind", "svg")
    if kind == "flow":
        nodes = [
            f'<div class="node {esc(n.get("mark", ""))}"><b>{rich(n["label"])}</b>'
            + (f'<span>{rich(n["sub"])}</span>' if n.get("sub") else "")
            + (f'<i>{esc(n["mark"])}</i>' if n.get("mark") else "")
            + "</div>"
            for n in x["nodes"]
        ]
        body = f'<div class="flowd">{"<div class=\"arrow\">→</div>".join(nodes)}</div>'
    elif kind == "table":
        head = "".join(f"<th>{rich(h)}</th>" for h in x.get("head", []))
        rows = "".join(
            f'<tr class="{"hot" if i in x.get("highlight", []) else ""}">' + "".join(f"<td>{rich(c)}</td>" for c in r) + "</tr>"
            for i, r in enumerate(x["rows"])
        )
        body = f'<table class="dt">{f"<thead><tr>{head}</tr></thead>" if head else ""}<tbody>{rows}</tbody></table>'
    else:
        body = x["svg"]
    return f'<div class="dd">{cap}{body}</div>'


def dev_card(x: dict) -> str:
    files = "".join(f'<code class="f chip">{esc(f)}</code>' for f in x.get("files", []))
    attention = f'<p class="attn"><b>Watch out</b> {rich(x["attention"])}</p>' if x.get("attention") else ""
    diagrams = "".join(dev_diagram(d) for d in (x.get("diagrams") or [])[:3])
    code = code_block(x["code"]) if x.get("code") else ""
    return (
        f'<div class="dev"><h3>{esc(x["title"])}</h3><p class="lead">{rich(x.get("text", ""))}</p>'
        f'{f"<div class=\"files\">{files}</div>" if files else ""}{attention}{diagrams}{code}</div>'
    )


def diagram(x: dict) -> str:
    if x.get("before") or x.get("after"):
        body = (
            f'<div class="pair"><div class="panel"><p class="tag was">Before</p>{x.get("before", "")}</div>'
            f'<div class="panel"><p class="tag now">After</p>{x.get("after", "")}</div></div>'
        )
    else:
        body = x["svg"]
    return f'<div class="diagram"><h3>{esc(x.get("title", ""))}</h3>{body}<p class="cap">{esc(x.get("caption", ""))}</p></div>'


def schema_table(x: dict) -> str:
    def badge(change) -> str:
        return f'<span class="chg {esc(change)}">{esc(change)}</span>' if change else ""

    rows = "".join(
        f'<tr class="{esc(c.get("change", ""))}"><td><code>{esc(c["name"])}</code>{badge(c.get("change"))}</td><td><code>{esc(c.get("type", ""))}</code></td>'
        f'<td>{"yes" if c.get("null") else "no"}</td><td>{esc(c.get("note", ""))}</td></tr>'
        for c in x.get("columns") or []
    )
    rules = "".join(f"<li>{esc(r)}</li>" for r in x.get("rules") or [])
    return (
        f'<div class="diagram schema"><h3><code>{esc(x["table"])}</code>{badge(x.get("change"))}</h3><p>{esc(x.get("purpose", ""))}</p>'
        + (f"<table><tr><th>Column</th><th>Type</th><th>Null</th><th>What it holds</th></tr>{rows}</table>" if rows else "")
        + (f"<ul>{rules}</ul>" if rules else "")
        + "</div>"
    )


def schema_map(x: dict) -> str:
    def chip(t) -> str:
        t = {"name": t} if isinstance(t, str) else t
        return f'<code class="tbl {esc(t.get("change", ""))}">{esc(t["name"])}</code>'

    areas = "".join(
        f'<div class="area"><h3>{esc(a["name"])} <span class="n">{len(a["tables"])}</span></h3>{"".join(chip(t) for t in a["tables"])}</div>'
        for a in x.get("areas") or []
    )
    key = '<p class="cap"><code class="tbl new">new</code><code class="tbl changed">changed</code><code class="tbl dropped">dropped</code><code class="tbl">unchanged</code></p>'
    return f'<div class="diagram"><h3>All tables, by area</h3><div class="areas">{areas}</div>{key}<p class="cap">{esc(x.get("caption", ""))}</p></div>' if areas else ""


def followup(x: dict) -> str:
    ticket = x.get("ticket")
    if ticket and x.get("url"):
        chip = f'<a class="ticket" href="{esc(x["url"])}">{esc(ticket)}</a>'
    else:
        chip = f'<span class="ticket{"" if ticket else " none"}">{esc(ticket or "No ticket")}</span>'
    return f'<div class="row"><div>{chip}<h3>{esc(x["title"])}</h3><p>{esc(x.get("text", ""))}</p></div></div>'


def pull_request(x: dict) -> str:
    size = f'{esc(x.get("code_lines", "?"))} code lines, {esc(x.get("test_lines", "?"))} test lines'
    meta = " · ".join(v for v in (f'on {esc(x["base"])}' if x.get("base") else "", size, f'CI: {esc(x["ci"])}' if x.get("ci") else "") if v)
    title = f'<a href="{esc(x["url"])}">{esc(x["title"])}</a>' if x.get("url") else esc(x["title"])
    covers = "".join(f"<li>{esc(a)}</li>" for a in x.get("acceptance") or [])
    return f'<div class="row"><div><h3>{title}</h3><p>{meta}</p>{f"<ul>{covers}</ul>" if covers else ""}</div></div>'


def briefing(data: dict, videos: list[str]) -> tuple[str, list[tuple[str, str]]]:
    toc: list[tuple[str, str]] = []

    def items(key: str, render) -> str:
        return "".join(render(x) for x in data.get(key) or [])

    def section(title: str, inner: str, cls: str = "") -> str:
        if not inner:
            return ""
        anchor = "b-" + "-".join(title.lower().replace(",", "").split())
        toc.append((anchor, title))
        return f'<section class="brief {cls}" id="{anchor}"><h2>{title}</h2>{inner}</section>'

    status = items("status", lambda x: f'<span class="pill"><b>{esc(x["label"])}</b> {esc(x["value"])}</span>')
    out = f'<p class="summary">{esc(data["summary"])}</p>' + (f'<div class="pills">{status}</div>' if status else "")
    out += section("Walkthrough video", "".join(f'<video controls preload="metadata" src="{esc(v)}"></video>' for v in videos))
    def feedback_row(x: dict) -> str:
        seen = x.get("proof")
        seen = seen if isinstance(seen, str) else ", ".join(seen or [])
        proof = f'<p><b>See:</b> {esc(seen)}</p>' if seen else ""
        return f'<div class="row"><span class="when">{esc(x.get("date", ""))}</span><div><h3>{esc(x["asked"])}</h3><p>{esc(x["changed"])}</p>{proof}</div></div>'

    out += section("Changed after your feedback", items("feedback", feedback_row))
    links = items("links", lambda x: f'<a class="link" href="{esc(x["url"])}">{esc(x["label"])}</a>')
    out += section("Links", f'<div class="links">{links}</div>' if links else "")
    out += section("Pull requests, in merge order", items("pull_requests", pull_request))
    out += section("What you need to do", items("actions", lambda x: f'<div class="row"><span class="when">{esc(x.get("when", ""))}</span><div><h3>{esc(x["title"])}</h3><p>{esc(x.get("text", ""))}</p></div></div>'), "act")
    out += section("Follow-ups", items("followups", followup), "follow")
    out += section("What changed", items("changes", lambda x: f'<div class="tile"><h3>{esc(x["title"])}</h3><p>{esc(x.get("text", ""))}</p></div>'), "grid")
    pictures = items("diagrams", diagram)
    steps = items("how_it_works", lambda x: f"<li>{esc(x)}</li>")
    out += section("How it works", pictures + (f"<ol class='flow'>{steps}</ol>" if steps else ""))
    out += section("Database schema", schema_map(data.get("schema_map") or {}) + items("schema", schema_table))
    out += section("For developers", items("for_developers", dev_card))
    out += section("Risks to watch", items("risks", lambda x: f'<div class="row risk"><div><h3>{esc(x["title"])}</h3><p>{esc(x.get("text", ""))}</p></div></div>'))
    rows = items("decisions", lambda x: f'<tr><td>{esc(x["decision"])}</td><td>{esc(x.get("why", ""))}</td></tr>')
    out += section("Decisions", f"<table>{rows}</table>" if rows else "")
    ok = items("verified", lambda x: f"<li>{esc(x)}</li>")
    how = f'<p class="how">{esc(data["verified_how"])}</p>' if data.get("verified_how") else ""
    quiet = items("also_checked", lambda x: f"<li>{esc(x)}</li>")
    quiet = f'<h4 class="quiet">Behind the scenes</h4><ul class="quiet">{quiet}</ul>' if quiet else ""
    gap = items("not_verified", lambda x: f"<li>{esc(x)}</li>")
    out += section("Verified, and not", f'<div class="pair"><div class="panel"><h3 class="ok">Verified</h3>{how}<ul>{ok}</ul>{quiet}</div><div class="panel"><h3 class="gap">Not verified</h3><ul>{gap}</ul></div></div>' if ok or gap or quiet else "")
    return out + "<h2 class='evidence' id='evidence'>Evidence</h2>", toc


def build(root: Path, manifest: list[dict], brief: str = "", brief_toc: list[tuple[str, str]] | None = None, on_disk: list[str] | None = None) -> str:
    described = {e["path"]: e for e in manifest if (root / e["path"]).is_file()}
    shown_before = {str((root / e["before"]["path"]).resolve()) for e in described.values() if e.get("before")}
    if on_disk is None:
        on_disk = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.suffix.lower() in IMAGE)
    rest = [{"path": p} for p in on_disk if p not in described and str((root / p).resolve()) not in shown_before]
    # feature -> (heading, [entries]); keyed without case so "Search" and "search" on two surfaces share a group
    groups: dict[str, tuple[str, list[dict]]] = {}
    for e in described.values():  # testers' order: the order they appended to images.json
        folder = Path(e["path"]).parts[0] if len(Path(e["path"]).parts) > 1 else ""
        name = (e.get("feature") or "").strip() or folder or "Evidence"
        groups.setdefault(" ".join(name.lower().split()), (name, []))[1].append(e)
    if rest:
        groups["\0rest"] = ("Not described", rest)
    toc, sections = [], []
    for g, (name, entries) in enumerate(groups.values(), 1):
        links, cards = [], []
        for i, e in enumerate(entries, 1):
            anchor, parts = f"g{g}-{i}", Path(e["path"]).parts
            surface = parts[-2] if len(parts) > 1 else ""
            label = html.escape(e.get("item") or e["path"]) + (f' <span class="surface">{html.escape(surface)}</span>' if surface else "")
            links.append(f'<li><a href="#{anchor}">{label}</a></li>')
            cards.append(card(root, e, anchor, surface))
        toc.append(f'<li><a href="#g{g}">{html.escape(name)}</a> <span class="n">{len(entries)}</span><ol>{"".join(links)}</ol></li>')
        sections.append(f'<h2 id="g{g}">{html.escape(name)}</h2>' + "".join(cards))
    brief_links = "".join(f'<li><a href="#{a}">{html.escape(t)}</a></li>' for a, t in brief_toc or [])
    side = (f'<p class="toc-h">Briefing</p><ol class="plain">{brief_links}</ol>' if brief_links else "") + (
        f'<p class="toc-h"><a href="#evidence">Evidence</a></p><ol>{"".join(toc)}</ol>' if toc else "")
    contents = f'<nav class="toc">{side}</nav>'
    body = brief + ("" if brief else "<h2 class='evidence' id='evidence'>Evidence</h2>") + "".join(sections)
    # title: the feature slug from .context/ship/<slug>/evidence
    return PAGE.replace("{title}", html.escape(next((p.parent.name for p in [root, *root.parents] if p.name == "evidence"), root.parent.name))).replace("{count}", str(len(described) + len(rest))).replace("{nav}", contents).replace("{body}", body)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
:root{--bg:#fff;--fg:#1a1a1a;--muted:#5c5c5c;--card:#f4f4f2;--mark:#e5322d;--ok:#1f7a3a;--line:#ddd}
@media (prefers-color-scheme:dark){:root{--bg:#141414;--fg:#eee;--muted:#a8a8a8;--card:#1f1f1f;--mark:#ff5a52;--ok:#4cc27a;--line:#333}}
body{margin:0;padding:24px 16px 64px;background:var(--bg);color:var(--fg);font:15px/1.5 -apple-system,system-ui,sans-serif}
.layout{display:grid;grid-template-columns:250px minmax(0,1fr);gap:36px;max-width:1440px;margin:auto}main{min-width:0}h1{margin:0 0 4px}h2{margin:40px 0 12px;font-size:18px;border-bottom:1px solid var(--line);padding-bottom:6px}
.sub{color:var(--muted);margin:0}article{background:var(--card);border-radius:12px;padding:16px;margin:0 0 20px}
h3{margin:0 0 12px;font-size:17px}h3 span{font-size:12px;text-transform:uppercase;padding:2px 8px;border-radius:6px;margin-left:6px;background:var(--line)}h3 .pass{background:#1f7a3a;color:#fff}h3 .fail{background:var(--mark);color:#fff}\n.look{margin:12px 0 0;font-size:16px;font-weight:600}.ctx{margin:10px 0 0;color:var(--muted)}.file{margin:10px 0 0;font:12px ui-monospace,monospace;color:var(--muted)}
figure{position:relative;margin:0;display:block;width:fit-content;max-width:100%}figure img{display:block;max-width:100%;max-height:calc(100vh - 48px);width:auto;height:auto;border:1px solid var(--line);border-radius:8px}
figure svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
figure rect{fill:none;stroke:var(--mark);stroke-width:4;vector-effect:non-scaling-stroke}figure circle{fill:var(--mark)}
figure text{fill:#fff;font-weight:700;text-anchor:middle;dominant-baseline:central;font-family:system-ui,sans-serif}
.diagram{background:var(--card);border-radius:12px;padding:14px 16px;margin:0 0 12px}.diagram svg{display:block;width:100%;height:auto;color:var(--fg);font:13px system-ui,sans-serif}.diagram .cap{color:var(--muted);margin:8px 0 0}.risk{border-left:3px solid var(--mark)}
ol{margin:12px 0 0;padding-left:24px}li{margin:2px 0}li::marker{color:var(--mark);font-weight:700}
.dev{background:var(--card);border-radius:12px;padding:16px 18px;margin:0 0 12px}.dev h3{font-size:16px;margin:0 0 6px}.dev .lead{margin:0;max-width:78ch}
code.c,code.f{font:13px ui-monospace,monospace;padding:1px 5px;border-radius:5px;background:color-mix(in srgb,var(--fg) 9%,transparent)}code.c{color:#b4690e}code.f{color:#0b6bcb}
@media (prefers-color-scheme:dark){code.c{color:#f0b46a}code.f{color:#7cc4ff}.code .k{color:#c792ea}.code .s{color:#a5d6a7}.code .n{color:#f0b46a}}
.files{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 0}.chip{padding:3px 8px!important}
.attn{margin:12px 0 0!important;padding:8px 12px;border-left:3px solid #d9930d;background:color-mix(in srgb,#d9930d 14%,transparent);border-radius:0 8px 8px 0}.attn b{color:#d9930d;text-transform:uppercase;font-size:12px;margin-right:6px}
.dd{margin:14px 0 0;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:var(--bg)}.dcap code,.dt th code{text-transform:none}.dcap{margin:0 0 10px!important;font-size:12px;font-weight:700;text-transform:uppercase;color:var(--muted)}
.flowd{display:flex;align-items:stretch;gap:6px}.node{flex:1 1 0;min-width:0;overflow-wrap:anywhere;border:1px solid var(--line);border-radius:8px;padding:8px 10px;background:var(--card);display:flex;flex-direction:column;gap:3px;font-size:14px}.node span{color:var(--muted);font-size:13px}.node i{font:700 10px system-ui;text-transform:uppercase;font-style:normal;color:var(--ok)}.node.new,.node.changed{border:2px solid var(--ok)}.node.old i{color:var(--mark)}.node.old{border-style:dashed}
.arrow{align-self:center;color:var(--muted);font-size:18px}
.dt th{text-align:left;font-size:12px;text-transform:uppercase;color:var(--muted);padding:0 12px 6px 0}.dt td{padding:7px 12px 7px 0;font-weight:400!important;width:auto!important}.dt td:first-child{width:auto}.dt tr.hot td{background:color-mix(in srgb,var(--ok) 13%,transparent)}.dt tr.hot td:first-child{box-shadow:inset 3px 0 0 var(--ok);padding-left:10px}
pre.code{margin:0;font:13px/1.55 ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere}.code .k{color:#8a3fc7;font-weight:600}.code .s{color:#1f7a3a}.code .n{color:#b4690e}.code .cm{color:var(--muted)}
.summary{font-size:17px;margin:16px 0 12px}.pills{display:flex;flex-wrap:wrap;gap:8px}.pill{background:var(--card);border-radius:999px;padding:5px 12px;font-size:13px}
.brief h3{margin:0 0 4px;font-size:15px}.brief p{margin:0}.row{display:flex;gap:12px;background:var(--card);border-radius:12px;padding:14px 16px;margin:0 0 10px}
.when{flex-shrink:0;font-size:12px;font-weight:700;color:var(--mark);min-width:96px;padding-top:2px}
.grid{display:block}.grid h2+.tile,.tile{display:inline-block;vertical-align:top;width:calc(50% - 6px);box-sizing:border-box;background:var(--card);border-radius:12px;padding:14px 16px;margin:0 8px 10px 0}.tile:nth-of-type(2n){margin-right:0}
.flow li::marker{color:var(--fg)}table{width:100%;border-collapse:collapse}td{padding:8px 0;border-top:1px solid var(--line);vertical-align:top}td:first-child{width:38%;font-weight:600;padding-right:12px}tr:first-child td{border-top:none}
.toc{position:sticky;top:16px;align-self:start;max-height:calc(100vh - 32px);overflow:auto;font-size:13px;padding-right:4px}
.toc-h{margin:0 0 4px;font-weight:700;font-size:12px;text-transform:uppercase;color:var(--muted)}.toc-h+ol{margin:0 0 18px}.toc ol.plain{list-style:none;padding-left:0}
.toc ol{padding-left:18px}.toc>ol>li{margin:8px 0 0;font-weight:600}.toc ol ol{margin:4px 0 0;padding-left:16px;font-weight:400;color:var(--muted)}.toc li::marker{color:var(--muted)}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:start}.panel{min-width:0}.pair figure{margin:0}.pair figure img{border:1px solid var(--line);border-radius:8px}
.tag{margin:0 0 18px;font-size:12px;font-weight:700;text-transform:uppercase}.was{color:var(--mark)}.now{color:var(--ok)}.pair .panel>svg{display:block;width:100%;height:auto}
.toc a{text-decoration:none}.toc a:hover{text-decoration:underline}.n{font-size:12px;color:var(--muted);font-weight:400}
h3 .surface,.toc .surface{font-size:11px;text-transform:uppercase;padding:1px 6px;border-radius:6px;background:var(--line);color:var(--muted);margin-left:6px;font-weight:600}
article,h2{scroll-margin-top:16px}html{scroll-behavior:smooth}
video{width:100%;border:1px solid var(--line);border-radius:8px;margin-bottom:8px}.links{display:flex;flex-wrap:wrap;gap:8px}.link{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 12px;font-weight:600;text-decoration:none}.link:hover{border-color:var(--fg)}
.follow .row{border-left:3px solid var(--ok)}.ticket{display:inline-block;margin:0 0 6px;font:700 12px ui-monospace,monospace;padding:2px 8px;border-radius:6px;background:var(--ok);color:#fff;text-decoration:none}.ticket.none{background:var(--mark)}
.schema table{margin:10px 0 0;font-size:14px}.schema th{text-align:left;font-size:12px;text-transform:uppercase;color:var(--muted);padding:0 12px 6px 0}.schema td,.schema td:first-child{width:auto;font-weight:400;padding:6px 12px 6px 0}.schema td:last-child{width:50%}
.areas{columns:3 260px;column-gap:14px}.area{break-inside:avoid;border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:0 0 14px;background:var(--bg)}.area h3{font-size:13px;margin:0 0 6px}
.tbl{display:block;font:12px ui-monospace,monospace;padding:2px 6px;margin:2px 0;border-radius:5px;color:var(--muted)}.tbl.new{background:var(--ok);color:#fff;font-weight:700}.tbl.changed{border:2px solid var(--ok);color:var(--fg);font-weight:700}.tbl.dropped{background:var(--mark);color:#fff;text-decoration:line-through}
.cap .tbl{display:inline-block;margin-right:8px}
.schema code{font:13px ui-monospace,monospace}.chg{font:700 11px system-ui,sans-serif;text-transform:uppercase;padding:1px 6px;border-radius:6px;margin-left:8px;color:#fff;background:var(--muted)}.chg.new{background:var(--ok)}.chg.dropped{background:var(--mark)}.schema tr.dropped code{text-decoration:line-through}
.ok{color:var(--ok)}.gap{color:var(--mark)}.how{color:var(--muted);margin:0 0 6px}h4.quiet{margin:18px 0 0;font-size:12px;text-transform:uppercase;color:var(--muted)}ul.quiet{font-size:14px;color:var(--muted)}.brief ul{margin:6px 0 12px;padding-left:20px}a{color:inherit}h2.evidence{margin-top:56px}
@media (max-width:900px){.layout{display:block}.toc{position:static;max-height:none;margin:16px 0}.pair{grid-template-columns:1fr}.tile{width:100%;margin-right:0}}
</style></head><body><div class="layout">{nav}<main><h1>{title}</h1><p class="sub">Final result, {count} images. Red boxes mark what to check; the text under each image says what it proves. Videos are linked under Links and sit in the folder.</p>{body}</main></div></body></html>"""


def latest_evidence(out_dir: Path) -> tuple[list[dict], list[str], list[str]]:
    rounds = sorted((d for d in out_dir.glob("round-*") if d.is_dir() and d.name[6:].isdigit()), key=lambda d: int(d.name[6:]))
    newest = {sub.name: sub for rd in rounds for sub in rd.iterdir() if sub.is_dir()}
    folders = sorted(newest.values()) or [out_dir]

    def rebase(e: dict, folder: Path) -> dict:
        out = {**e, "path": str((folder / e["path"]).relative_to(out_dir))}
        if e.get("before"):
            out["before"] = {**e["before"], "path": os.path.relpath(folder / e["before"]["path"], out_dir)}
        return out

    files = [p for f in folders for p in sorted(f.rglob("*")) if p.is_file()]
    manifest = [rebase(e, m.parent) for m in files if m.name == "images.json" for e in json.loads(m.read_text())]
    images = [str(p.relative_to(out_dir)) for p in files if p.suffix.lower() in IMAGE and "before" not in p.relative_to(out_dir).parts[:1]]
    videos = [str(p.relative_to(out_dir)) for p in files if p.suffix.lower() in VIDEO]
    return manifest, images, videos


if __name__ == "__main__":
    out_dir = Path(sys.argv[1]).resolve()
    manifest, on_disk, videos = latest_evidence(out_dir)
    brief_file = out_dir / "briefing.json"
    brief, brief_toc = briefing(json.loads(brief_file.read_text()), videos) if brief_file.is_file() else ("", [])
    out = out_dir / "index.html"
    page = build(out_dir, manifest, brief, brief_toc, on_disk)
    assert not any(k in page for k in ("{title}", "{count}", "{nav}", "{body}")), "page template left unfilled"
    out.write_text(page)
    print(out)
